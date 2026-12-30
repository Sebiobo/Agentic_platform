"""Docker driver for building generated apps and previewing the latest good one.

``build_app`` compiles a workspace into an image, one per project/attempt.
Generated code only ever runs in Docker, never on the host.
``start_preview``, ``stop_preview`` and ``get_preview_state`` run that image
in a throwaway container published on loopback only.
"""

import asyncio
import json
import logging
import os
import shutil
import signal
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import UUID

from config import settings

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent.parent
SANDBOX_DIR = Path(__file__).resolve().parent

IMAGE_PREFIX = "buildai-preview"
CONTAINER_PORT = 8080
MEMORY = "256m"
CPUS = "0.5"
PIDS_LIMIT = 64
PREVIEW_SECONDS = 30 * 60
MAX_ERROR_CHARS = 4_000

# Docker prints this when the app itself does not compile. Any other failure
# (npm registry, disk, daemon) is not something the LLM can repair.
_COMPILE_FAILED_MARKER = 'npm run build" did not complete successfully'

_DOCKER_UNAVAILABLE_MARKERS = (
    "cannot connect to the docker daemon",
    "failed to connect to the docker api",
)


class SandboxError(Exception):
    """Base class for preview sandbox failures."""


class DockerNotAvailableError(SandboxError):
    """Docker is missing or its daemon/API cannot be reached."""


class PreviewNotReadyError(SandboxError):
    """The project workspace is missing or has no ``package.json``."""


class PreviewImageBuildError(SandboxError):
    """Building the preview image failed."""


class PreviewStartError(SandboxError):
    """Starting the preview container failed or it never became ready."""


@dataclass
class PreviewState:
    state: Literal["running", "stopped"]
    url: str | None
    container_name: str
    image_tag: str | None


def _workspace_root() -> Path:
    root = Path(settings.BUILD_WORKSPACE_DIR)
    resolved = root if root.is_absolute() else BACKEND_DIR / root
    return resolved.resolve()


def _workspace_for(project_id: UUID, build_id: UUID | None = None) -> Path:
    # Promoted builds live under the project id; fall back to the build id
    # (the DB latest-succeeded build) for folders placed by build id.
    root = _workspace_root()
    candidates = [project_id] + ([build_id] if build_id is not None else [])
    for candidate in candidates:
        workspace = (root / str(candidate)).resolve()
        if workspace.parent != root:
            raise PreviewNotReadyError("Preview workspace is outside the builds root")
        if workspace.is_dir() and (workspace / "package.json").is_file():
            return workspace
    raise PreviewNotReadyError(
        f"No previewable build found for project {project_id}"
        + (f" or build {build_id}" if build_id is not None else "")
        + f" in {root}"
    )


def _safe_destination(workspace: Path, relative: str) -> Path | None:
    root = workspace.resolve()
    destination = (workspace / relative).resolve()
    if root not in destination.parents:
        return None
    return destination


# Fixed files copied into every workspace before a build: source -> destination.
_CONTEXT_FILES = {
    ".dockerignore": ".dockerignore",
    "nginx.conf": ".preview/nginx.conf",
    "package.json": "package.json",
    "package-lock.json": "package-lock.json",
}


def _prepare_build_context(workspace: Path) -> None:
    for source, relative in _CONTEXT_FILES.items():
        destination = _safe_destination(workspace, relative)
        if destination is None:
            raise SandboxError("Preview build context escaped the workspace")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SANDBOX_DIR / source, destination)


def _image_tag(project_id: UUID, attempt: int) -> str:
    return f"{IMAGE_PREFIX}-{project_id}:{attempt}"


def _container_name(project_id: UUID) -> str:
    return f"{IMAGE_PREFIX}-{project_id}"


def _truncate(text: str) -> str:
    return text.strip()[-MAX_ERROR_CHARS:]


def _is_docker_unavailable(output: str) -> bool:
    lowered = output.lower()
    return any(marker in lowered for marker in _DOCKER_UNAVAILABLE_MARKERS)


def _kill_tree(process: subprocess.Popen[str]) -> None:
    """Kill a process and its children (docker starts buildx as a child).

    Killing only the parent leaves children holding the output pipes, which
    blocks the caller until they exit on their own.
    """
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
            capture_output=True,
            check=False,
        )
    else:
        os.killpg(process.pid, signal.SIGKILL)


def _run_limited(args: list[str], cwd: Path, timeout: float) -> tuple[int | None, str]:
    """Run a command; the exit code is ``None`` when it hit the time limit."""
    process = subprocess.Popen(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=os.name != "nt",
    )
    exit_code: int | None
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        exit_code = process.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(process)
        stdout, stderr = process.communicate()
        exit_code = None
    return exit_code, "\n".join(part for part in (stdout, stderr) if part)


# Sync subprocess in a thread: Windows' Selector loop rejects asyncio subprocess transports.
def _run_docker_sync(
    args: list[str], cwd: Path | None = None, timeout: int = 30
) -> tuple[bool, str]:
    docker = shutil.which("docker")
    if docker is None:
        raise DockerNotAvailableError("Docker executable was not found on PATH")
    try:
        exit_code, output = _run_limited([docker, *args], cwd or BACKEND_DIR, timeout)
    except FileNotFoundError as exc:
        raise DockerNotAvailableError(
            "Docker executable was not found on PATH"
        ) from exc
    if exit_code is None:
        message = f"Docker command timed out after {timeout}s: docker {' '.join(args)}"
        detail = _truncate(output)
        raise SandboxError(f"{message}\n{detail}" if detail else message)
    if _is_docker_unavailable(output):
        raise DockerNotAvailableError("Docker daemon is not running")
    return exit_code == 0, output


async def _run_docker(
    args: list[str], cwd: Path | None = None, timeout: int = 30
) -> tuple[bool, str]:
    return await asyncio.to_thread(_run_docker_sync, args, cwd, timeout)


async def _inspect_container(container_name: str) -> dict | None:
    ok, output = await _run_docker(["inspect", container_name])
    if not ok:
        return None
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError:
        return None
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
        return parsed[0]
    return None


def _preview_url(info: dict) -> str | None:
    ports = info.get("NetworkSettings", {}).get("Ports", {}).get("8080/tcp") or []
    if not ports or not isinstance(ports[0], dict):
        return None
    host_port = ports[0].get("HostPort")
    if not host_port:
        return None
    return f"http://127.0.0.1:{host_port}"


async def get_preview_state(
    project_id: UUID, attempt: int | None = None
) -> PreviewState:
    container_name = _container_name(project_id)
    image_tag = _image_tag(project_id, attempt) if attempt is not None else None
    info = await _inspect_container(container_name)
    if info is None or not info.get("State", {}).get("Running"):
        return PreviewState(
            state="stopped",
            url=None,
            container_name=container_name,
            image_tag=image_tag,
        )
    return PreviewState(
        state="running",
        url=_preview_url(info),
        container_name=container_name,
        image_tag=image_tag,
    )


async def _container_logs_tail(container_name: str) -> str:
    try:
        _ok, output = await _run_docker(
            ["logs", "--tail", "50", container_name], timeout=10
        )
    except SandboxError:
        return ""
    return _truncate(output)


def _probe_sync(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.getcode() == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


async def _wait_until_ready(
    project_id: UUID, attempt: int, state: PreviewState
) -> PreviewState:
    container_name = state.container_name
    url = state.url
    if url is None:
        logs = await _container_logs_tail(container_name)
        detail = f"Preview container {container_name} has no published port"
        raise PreviewStartError(f"{detail}\n{logs}".strip() if logs else detail)

    loop = asyncio.get_running_loop()
    deadline = loop.time() + settings.SANDBOX_START_TIMEOUT_SECONDS
    current = state
    while True:
        if await asyncio.to_thread(_probe_sync, url):
            return current
        if loop.time() >= deadline:
            break
        await asyncio.sleep(0.5)
        current = await get_preview_state(project_id, attempt)
        if current.state != "running" or current.url is None:
            logs = await _container_logs_tail(container_name)
            detail = f"Preview container {container_name} exited before becoming ready"
            raise PreviewStartError(f"{detail}\n{logs}".strip() if logs else detail)
        url = current.url

    try:
        await stop_preview(project_id)
    except SandboxError:
        pass
    logs = await _container_logs_tail(container_name)
    detail = (
        f"Preview did not become ready within {settings.SANDBOX_START_TIMEOUT_SECONDS}s"
    )
    raise PreviewStartError(f"{detail}\n{logs}".strip() if logs else detail)


async def build_app(
    project_id: UUID, attempt: int, workspace: Path
) -> tuple[bool, str]:
    """Build the workspace into this attempt's image; return (ok, output).

    Not ok means the app does not compile; other failures raise SandboxError.
    """
    await asyncio.to_thread(_prepare_build_context, workspace)
    ok, output = await _run_docker(
        [
            "build",
            "--progress=plain",
            "-f",
            str(SANDBOX_DIR / "Dockerfile"),
            "-t",
            _image_tag(project_id, attempt),
            str(workspace),
        ],
        cwd=BACKEND_DIR,
        timeout=settings.SANDBOX_BUILD_TIMEOUT_SECONDS,
    )
    if not ok and _COMPILE_FAILED_MARKER not in output:
        logger.error("docker build failed: %s", _truncate(output))
        raise SandboxError("The build server had a problem. Try again later.")
    return ok, output


async def remove_old_images(project_id: UUID, keep_attempt: int) -> None:
    """Delete the project's other images; cleanup failures are only logged."""
    keep = _image_tag(project_id, keep_attempt)
    repository = keep.rpartition(":")[0]
    try:
        _ok, output = await _run_docker(
            ["image", "ls", "--format", "{{.Repository}}:{{.Tag}}", repository]
        )
        old = [
            tag
            for tag in output.split()
            if tag.startswith(f"{repository}:") and tag != keep
        ]
        if old:
            # An image a preview still runs is refused; the next build retries.
            await _run_docker(["image", "rm", *old])
    except SandboxError:
        logger.warning("could not remove old images of %s", project_id, exc_info=True)


async def _ensure_image(project_id: UUID, attempt: int, workspace: Path) -> str:
    # Normally built by the builder; missing only if the image was removed.
    image_tag = _image_tag(project_id, attempt)
    ok, _output = await _run_docker(["image", "inspect", image_tag])
    if ok:
        return image_tag
    ok, output = await build_app(project_id, attempt, workspace)
    if not ok:
        detail = _truncate(output) or "Docker image build failed"
        raise PreviewImageBuildError(detail)
    return image_tag


def _running_image_matches(info: dict | None, image_tag: str) -> bool:
    if info is None or not info.get("State", {}).get("Running"):
        return False
    return (info.get("Config") or {}).get("Image") == image_tag


async def start_preview(
    project_id: UUID, attempt: int, build_id: UUID | None = None
) -> PreviewState:
    container_name = _container_name(project_id)
    image_tag = _image_tag(project_id, attempt)
    # Idempotent only when the running container already serves this
    # attempt; a stale (previous-attempt) container falls through and is
    # replaced below, so an edited app actually goes live.
    if _running_image_matches(await _inspect_container(container_name), image_tag):
        return await get_preview_state(project_id, attempt)

    workspace = await asyncio.to_thread(_workspace_for, project_id, build_id)
    image_tag = await _ensure_image(project_id, attempt, workspace)

    if await _inspect_container(container_name) is not None:
        await _run_docker(["rm", "-f", container_name])

    logger.info("starting preview for project %s (%s)", project_id, image_tag)
    ok, output = await _run_docker(
        [
            "run",
            "-d",
            "--rm",
            "--name",
            container_name,
            "--label",
            f"buildai.project={project_id}",
            "-p",
            f"127.0.0.1::{CONTAINER_PORT}",
            "--memory",
            MEMORY,
            "--cpus",
            CPUS,
            "--pids-limit",
            str(PIDS_LIMIT),
            # shortcut: --read-only + tmpfs /tmp not enabled; nginx-unprivileged
            # temp paths unverified without a Docker run. Enable after a
            # preview smoke test.
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            image_tag,
            # Ends the container by itself, even if the backend is restarted.
            "timeout",
            str(PREVIEW_SECONDS),
            "nginx",
            "-g",
            "daemon off;",
        ]
    )
    if not ok:
        if "already in use" in output.lower() and _running_image_matches(
            await _inspect_container(container_name), image_tag
        ):
            return await get_preview_state(project_id, attempt)
        logs = await _container_logs_tail(container_name)
        detail = _truncate(output) or "Failed to start preview container"
        raise PreviewStartError(f"{detail}\n{logs}".strip() if logs else detail)

    state = await get_preview_state(project_id, attempt)
    if state.state != "running" or state.url is None:
        logs = await _container_logs_tail(container_name)
        detail = _truncate(output) or "Preview container exited before becoming ready"
        raise PreviewStartError(f"{detail}\n{logs}".strip() if logs else detail)
    return await _wait_until_ready(project_id, attempt, state)


async def stop_preview(project_id: UUID) -> PreviewState:
    container_name = _container_name(project_id)
    # Missing container is fine: --rm removes it on stop anyway.
    await _run_docker(["stop", "-t", "5", container_name], timeout=15)
    return PreviewState(
        state="stopped",
        url=None,
        container_name=container_name,
        image_tag=None,
    )
