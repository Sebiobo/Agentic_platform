"""Generate -> build -> repair loop for a queued ``Build`` row.

The public entry point is ``run_build``. It is meant to run as a FastAPI
background task: it claims the build in its own session, writes a fixed
Vite scaffold plus LLM-supplied files under a per-build staging directory,
runs ``npm run build`` there, and feeds compiler errors back to
the LLM for a bounded number of repair rounds. Generated files only ever
land under ``src/`` or ``index.html`` inside that workspace, and the LLM
has no say over ``package.json`` or the build commands themselves.
"""

import asyncio
import logging
import os
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import lazyload

from builder.llm import (
    MAX_GENERATED_FILES,
    BuilderLLMError,
    GeneratedFile,
    edit_app_files,
    generate_app_files,
    repair_app_files,
)
from config import settings
from db.session import async_session
from models.build import Build
from models.project import Project
from schemas.project import ProjectPlan

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent.parent

MAX_FILE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_ERROR_MESSAGE_CHARS = 4_000

# Fixed Vite + React + TypeScript scaffold (versions mirror frontend/).
SCAFFOLD_FILES: dict[str, str] = {
    "package.json": """{
  "name": "generated-app",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^19.3.1",
    "react-dom": "^19.3.1",
    "tailwindcss": "^4.3.5"
  },
  "devDependencies": {
    "@tailwindcss/vite": "^4.3.5",
    "@types/node": "^24.19.2",
    "@types/react": "^19.3.0",
    "@types/react-dom": "^19.3.0",
    "@vitejs/plugin-react": "^6.1.2",
    "typescript": "~6.0.3",
    "vite": "^8.3.4"
  }
}
""",
    "vite.config.ts": """import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
});
""",
    "tsconfig.json": """{
  "files": [],
  "references": [
    { "path": "./tsconfig.app.json" },
    { "path": "./tsconfig.node.json" }
  ]
}
""",
    "tsconfig.app.json": """{
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.app.tsbuildinfo",
    "target": "es2023",
    "lib": ["ES2023", "DOM"],
    "module": "esnext",
    "types": ["vite/client"],
    "allowArbitraryExtensions": true,
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "erasableSyntaxOnly": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
""",
    "tsconfig.node.json": """{
  "compilerOptions": {
    "tsBuildInfoFile": "./node_modules/.tmp/tsconfig.node.tsbuildinfo",
    "target": "es2023",
    "lib": ["ES2023"],
    "types": ["node"],
    "skipLibCheck": true,
    "module": "nodenext",
    "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true,
    "moduleDetection": "force",
    "noEmit": true
  },
  "include": ["vite.config.ts"]
}
""",
    "index.html": """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Generated App</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
""",
    "src/main.tsx": """import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
""",
    "src/App.tsx": """export default function App() {
  return (
    <main>
      <h1>Generated App</h1>
      <p>Application code is being generated.</p>
    </main>
  );
}
""",
    "src/index.css": """@import "tailwindcss";
:root {
  font-family: system-ui, sans-serif;
  color: #1a1a1a;
  background: #ffffff;
}

* {
  margin: 0;
  box-sizing: border-box;
}

body {
  min-height: 100vh;
}
""",
    "src/vite-env.d.ts": '/// <reference types="vite/client" />\n',
    ".gitignore": "node_modules\ndist\n",
}


class BuildFailure(Exception):
    """A builder failure that should be persisted on the build row."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _workspace_root() -> Path:
    root = Path(settings.BUILD_WORKSPACE_DIR)
    resolved = root if root.is_absolute() else BACKEND_DIR / root
    return resolved.resolve()


def _attempts_root() -> Path:
    return _workspace_root() / ".attempts"


def _workspace_for(build_id: UUID) -> Path:
    # Staging only: failed builds are discarded, good ones promoted (see below).
    return _attempts_root() / str(build_id)


def _prepare_workspace(workspace: Path) -> None:
    root = _attempts_root().resolve()
    resolved = workspace.resolve()
    if resolved.parent != root:
        raise BuildFailure(
            "invalid_workspace", "Build workspace is outside the builds root"
        )
    if resolved.exists():
        shutil.rmtree(resolved)
    resolved.mkdir(parents=True)


def _discard_workspace(workspace: Path) -> None:
    shutil.rmtree(workspace, ignore_errors=True)


def _remove_legacy_workspace(promoted: Path, parent_build_id: UUID) -> None:
    """Drop the old build-id folder once a project-id folder supersedes it."""
    root = _workspace_root()
    legacy = (root / str(parent_build_id)).resolve()
    if legacy.parent != root or legacy == promoted.resolve() or not legacy.is_dir():
        return
    shutil.rmtree(legacy, ignore_errors=True)
    logger.info("removed legacy workspace %s", legacy)


def _promote_workspace(workspace: Path, project_id: UUID, build_id: UUID) -> Path:
    """Promote a successful staging dir to the project's latest-good folder.

    The previous good build is moved aside first and only deleted after the
    new one lands, so a failed promotion leaves it untouched.
    """
    root = _workspace_root()
    staging = workspace.resolve()
    if staging.parent != _attempts_root():
        raise BuildFailure(
            "invalid_workspace", "Build workspace is outside the staging root"
        )
    final = (root / str(project_id)).resolve()
    if final.parent != root:
        raise BuildFailure(
            "invalid_workspace", "Project workspace is outside the builds root"
        )
    backup = root / f".previous-{project_id}-{build_id}"

    moved_aside = False
    try:
        if final.exists():
            if backup.exists():
                shutil.rmtree(backup)
            final.rename(backup)
            moved_aside = True
        staging.rename(final)
    except OSError as exc:
        if moved_aside:
            try:
                backup.rename(final)
            except OSError:
                logger.exception("failed to restore previous good build %s", project_id)
        raise BuildFailure(
            "promote_failed", f"Failed to save good build for project {project_id}"
        ) from exc

    if moved_aside:
        shutil.rmtree(backup, ignore_errors=True)
    # Saved good build = sources/config only; reinstall/rebuild on demand.
    shutil.rmtree(final / "node_modules", ignore_errors=True)
    shutil.rmtree(final / "dist", ignore_errors=True)
    return final


def _safe_destination(workspace: Path, relative: str) -> Path | None:
    root = workspace.resolve()
    destination = (workspace / relative).resolve()
    if root not in destination.parents:
        return None
    return destination


def _validate_generated_path(raw_path: str) -> str | None:
    """Return the normalized relative path, or ``None`` when not allowed."""
    if not raw_path or "\\" in raw_path or "\x00" in raw_path:
        return None
    if raw_path != raw_path.strip():
        return None
    if len(raw_path) > 300:
        return None

    parsed = PurePosixPath(raw_path)
    if parsed.is_absolute() or raw_path[1:2] == ":":
        return None

    parts = parsed.parts
    if not parts or ".." in parts or "." in parts:
        return None
    if any(part in {"node_modules", ".git"} for part in parts):
        return None
    if any(part.startswith(".env") for part in parts):
        return None

    normalized = "/".join(parts)
    if normalized != "index.html" and not normalized.startswith("src/"):
        return None
    return normalized


def _write_scaffold(workspace: Path) -> dict[str, str]:
    for relative, content in SCAFFOLD_FILES.items():
        destination = _safe_destination(workspace, relative)
        if destination is None:
            raise BuildFailure(
                "invalid_workspace", f"Scaffold path escaped workspace: {relative}"
            )
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
    return dict(SCAFFOLD_FILES)


def _read_current_files(
    project_id: UUID, parent_build_id: UUID | None = None
) -> dict[str, str]:
    """Read the promoted good build's sources (index.html + src/** only).

    Falls back to the parent build-id folder for workspaces promoted
    before promotion switched to project-id folders (mirrors the
    sandbox preview's workspace lookup).
    """
    root = _workspace_root()
    candidates = [project_id] + (
        [parent_build_id] if parent_build_id is not None else []
    )
    workspace: Path | None = None
    for candidate in candidates:
        resolved = (root / str(candidate)).resolve()
        if resolved.parent != root:
            return {}
        if resolved.is_dir() and (resolved / "package.json").is_file():
            workspace = resolved
            break
    if workspace is None:
        return {}

    candidates: list[Path] = []
    index_html = workspace / "index.html"
    if index_html.is_file():
        candidates.append(index_html)
    src = workspace / "src"
    if src.is_dir():
        candidates.extend(path for path in src.rglob("*") if path.is_file())

    files: dict[str, str] = {}
    for path in sorted(candidates):
        resolved = path.resolve()
        if workspace not in resolved.parents:
            continue
        relative = resolved.relative_to(workspace).as_posix()
        if _validate_generated_path(relative) is None:
            continue
        try:
            content = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            continue
        files[relative] = content
    return files


def _seed_from_current(
    workspace: Path, current: dict[str, str]
) -> dict[str, str]:
    """Scaffold (fixed config) overlaid with the current app's sources."""
    written = _write_scaffold(workspace)
    seeded = _write_generated_files(
        workspace,
        [GeneratedFile(path=path, content=content) for path, content in current.items()],
    )
    written.update(seeded)
    return written


TAILWIND_IMPORT = '@import "tailwindcss";'


def _ensure_tailwind_import(workspace: Path) -> None:
    """Guarantee src/index.css activates Tailwind utilities.

    LLM-written and legacy index.css files may omit the import (an
    incremental edit might not return index.css at all); the build
    would still succeed but every utility class would silently no-op.
    """
    destination = _safe_destination(workspace, "src/index.css")
    if destination is None:
        return
    if not destination.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(TAILWIND_IMPORT + "\n", encoding="utf-8")
        return
    content = destination.read_text(encoding="utf-8")
    if content.lstrip().startswith(TAILWIND_IMPORT):
        return
    destination.write_text(TAILWIND_IMPORT + "\n" + content, encoding="utf-8")


def _write_generated_files(
    workspace: Path, files: list[GeneratedFile]
) -> dict[str, str]:
    """Write validated LLM files; skip (and log) anything unsafe/oversized."""
    written: dict[str, str] = {}
    total_bytes = 0
    for index, generated in enumerate(files):
        if index >= MAX_GENERATED_FILES:
            logger.warning("ignoring generated files beyond the count cap")
            break
        normalized = _validate_generated_path(generated.path)
        if normalized is None:
            logger.warning("skipping invalid generated path %r", generated.path)
            continue
        size = len(generated.content.encode("utf-8"))
        if size > MAX_FILE_BYTES or total_bytes + size > MAX_TOTAL_BYTES:
            logger.warning("skipping oversized generated file %r", normalized)
            continue
        destination = _safe_destination(workspace, normalized)
        if destination is None:
            logger.warning("skipping generated path escaping workspace %r", normalized)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(generated.content, encoding="utf-8")
        written[normalized] = generated.content
        total_bytes += size
    return written


def _apply_deletions(workspace: Path, paths: list[str]) -> list[str]:
    """Delete validated files an edit removes; return the paths deleted."""
    deleted: list[str] = []
    for raw_path in paths:
        normalized = _validate_generated_path(raw_path)
        if normalized is None:
            logger.warning("skipping invalid delete path %r", raw_path)
            continue
        if normalized in {"index.html", "src/main.tsx"}:
            # Deleting either breaks the app entry point; never honor it.
            logger.warning("refusing to delete protected file %r", normalized)
            continue
        destination = _safe_destination(workspace, normalized)
        if destination is None:
            logger.warning("skipping delete path escaping workspace %r", normalized)
            continue
        try:
            destination.unlink(missing_ok=True)
        except OSError:
            logger.warning("failed to delete %r", normalized, exc_info=True)
            continue
        logger.info("deleted %s", normalized)
        deleted.append(normalized)
    return deleted


# Sync subprocess in a thread: Windows' Selector loop rejects asyncio subprocess transports.
def _run_command_sync(
    workspace: Path, args: list[str], timeout: int
) -> tuple[bool, str]:
    executable = shutil.which(args[0]) or args[0]
    command = [executable, *args[1:]]
    if executable.lower().endswith((".cmd", ".bat")):
        command = [os.environ.get("COMSPEC", "cmd.exe"), "/c", *command]
    try:
        result = subprocess.run(
            command,
            cwd=workspace,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        message = f"Command timed out after {timeout}s: {' '.join(args)}"
        partial = "\n".join(
            part.decode("utf-8", errors="replace")
            if isinstance(part, bytes)
            else part
            for part in (exc.stdout, exc.stderr)
            if part
        )
        return False, f"{message}\n{partial}" if partial else message
    except FileNotFoundError as exc:
        raise BuildFailure(
            "npm_not_found", "npm executable was not found on PATH"
        ) from exc
    except OSError as exc:
        raise BuildFailure(
            "command_failed", f"Failed to start command: {exc}"
        ) from exc
    output = "\n".join(part for part in (result.stdout, result.stderr) if part)
    return result.returncode == 0, output


async def _run_command(workspace: Path, args: list[str]) -> tuple[bool, str]:
    timeout = settings.BUILD_COMMAND_TIMEOUT_SECONDS
    return await asyncio.to_thread(_run_command_sync, workspace, args, timeout)


async def _run_npm_build(workspace: Path) -> tuple[bool, str]:
    npm = shutil.which("npm") or shutil.which("npm.cmd") or "npm"
    if not (workspace / "node_modules").is_dir():
        succeeded, output = await _run_command(
            workspace, [npm, "install", "--no-audit", "--no-fund"]
        )
        if not succeeded:
            return False, output
    return await _run_command(workspace, [npm, "run", "build"])


async def _claim_build(
    build_id: UUID,
) -> tuple[UUID, object, str, str | None, UUID | None] | None:
    """Atomically-ish move a queued build to running and capture its plan."""
    async with async_session() as db:
        result = await db.scalars(
            select(Build)
            .where(Build.id == build_id, Build.status == "queued")
            .options(lazyload(Build.project))
            .with_for_update()
        )
        build = result.first()
        if build is None:
            return None

        build.status = "running"
        build.phase = "generating"
        build.error_code = None
        build.error_message = None

        project = await db.get(Project, build.project_id)
        if project is not None:
            project.status = "generating"

        project_id = build.project_id
        plan_snapshot = build.plan_snapshot
        kind = build.kind
        edit_instruction = build.edit_instruction
        parent_build_id = build.parent_build_id
        await db.commit()
        return project_id, plan_snapshot, kind, edit_instruction, parent_build_id


async def _set_phase(build_id: UUID, phase: str) -> None:
    try:
        async with async_session() as db:
            build = await db.get(Build, build_id)
            if build is None or build.status != "running":
                return
            build.phase = phase
            await db.commit()
    except Exception:
        logger.exception("failed to set phase %s for build %s", phase, build_id)


async def _finish(
    build_id: UUID,
    *,
    status: str,
    error_code: str | None,
    error_message: str | None,
) -> None:
    try:
        async with async_session() as db:
            build = await db.get(Build, build_id)
            if build is None:
                return
            build.status = status
            build.phase = None
            build.error_code = error_code[:100] if error_code else None
            build.error_message = (
                error_message[:MAX_ERROR_MESSAGE_CHARS] if error_message else None
            )
            # A failed edit must not strand the project in "failed" (that
            # invites a full regeneration): restore preview_ready so the
            # last good build stays previewable and re-editable.
            project_status = "preview_ready" if status == "succeeded" else "failed"
            if status == "failed" and build.kind == "edit":
                good = await db.scalar(
                    select(Build.id).where(
                        Build.project_id == build.project_id,
                        Build.status == "succeeded",
                    )
                )
                if good is not None:
                    project_status = "preview_ready"
            project = await db.get(Project, build.project_id)
            if project is not None:
                project.status = project_status
            await db.commit()
    except Exception:
        logger.exception("failed to persist terminal state for build %s", build_id)


async def run_build(build_id: UUID) -> None:
    """Run the builder loop for one queued build; never raises."""
    try:
        claimed = await _claim_build(build_id)
    except Exception:
        logger.exception("builder failed to claim build %s", build_id)
        await _finish(
            build_id,
            status="failed",
            error_code="internal_error",
            error_message="Builder failed to claim the build",
        )
        return

    if claimed is None:
        logger.info("build %s is not queued; nothing to run", build_id)
        return

    project_id, plan_snapshot, kind, edit_instruction, parent_build_id = claimed
    workspace = _workspace_for(build_id)
    try:
        if not settings.GROQ_API_KEY and not settings.GEMINI_API_KEY:
            raise BuildFailure(
                "llm_not_configured",
                "No builder provider API key is configured "
                "(set GROQ_API_KEY and/or GEMINI_API_KEY)",
            )
        try:
            plan = ProjectPlan.model_validate(plan_snapshot)
        except ValidationError as exc:
            raise BuildFailure(
                "invalid_plan", f"Build plan snapshot is invalid: {exc}"
            ) from exc

        logger.info("building project %s (build %s) in %s", project_id, build_id, workspace)
        _prepare_workspace(workspace)

        if kind == "edit":
            if not edit_instruction:
                raise BuildFailure(
                    "missing_edit_instruction", "Edit build has no instruction"
                )
            current = _read_current_files(project_id, parent_build_id)
            if not current:
                raise BuildFailure(
                    "no_current_app", "No current generated app to edit"
                )
            written = _seed_from_current(workspace, current)
            edited = await edit_app_files(plan, current, edit_instruction)
            deleted = _apply_deletions(workspace, edited.delete)
            for path in deleted:
                written.pop(path, None)
            new_files = _write_generated_files(workspace, edited.files)
            if not new_files and not deleted:
                raise BuildFailure(
                    "edit_returned_no_files", "LLM returned no valid edit files"
                )
            written.update(new_files)
        else:
            written = _write_scaffold(workspace)

            generated = await generate_app_files(plan)
            new_files = _write_generated_files(workspace, generated)
            if not new_files:
                raise BuildFailure(
                    "invalid_generated_files", "LLM returned no valid files"
                )
            written.update(new_files)

        max_rounds = max(settings.BUILD_MAX_REPAIR_ROUNDS, 0)
        for attempt in range(max_rounds + 1):
            await _set_phase(build_id, "building")
            _ensure_tailwind_import(workspace)
            succeeded, output = await _run_npm_build(workspace)
            if succeeded:
                promoted = _promote_workspace(workspace, project_id, build_id)
                if kind == "edit" and parent_build_id is not None:
                    _remove_legacy_workspace(promoted, parent_build_id)
                await _finish(
                    build_id, status="succeeded", error_code=None, error_message=None
                )
                return
            if attempt >= max_rounds:
                raise BuildFailure(
                    "build_failed", output or "Generated app build failed"
                )

            await _set_phase(build_id, "reviewing")
            logger.warning(
                "build %s attempt %d failed; asking LLM to repair", build_id, attempt
            )
            repairable = {
                path: content
                for path, content in written.items()
                if path == "index.html" or path.startswith("src/")
            }
            repaired = await repair_app_files(plan, repairable, output)
            repaired_files = _write_generated_files(workspace, repaired)
            if not repaired_files:
                raise BuildFailure(
                    "repair_failed", "LLM returned no valid repair files"
                )
            written.update(repaired_files)
    except BuildFailure as exc:
        _discard_workspace(workspace)
        await _finish(
            build_id, status="failed", error_code=exc.code, error_message=exc.message
        )
    except BuilderLLMError as exc:
        _discard_workspace(workspace)
        await _finish(
            build_id,
            status="failed",
            error_code=exc.code,
            error_message=str(exc) or exc.code,
        )
    except Exception as exc:
        logger.exception("builder failed for build %s", build_id)
        _discard_workspace(workspace)
        await _finish(
            build_id,
            status="failed",
            error_code="internal_error",
            error_message=f"Unexpected builder error: {exc}",
        )
