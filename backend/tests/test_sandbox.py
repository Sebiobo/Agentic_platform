import asyncio
import sys
import time
import uuid
from pathlib import Path

import pytest

from sandbox.runner import SandboxError, _run_limited, build_app


def test_time_limit_also_stops_child_processes(tmp_path: Path) -> None:
    child = "import time; time.sleep(20)"
    parent = (
        "import subprocess, sys; print('started', flush=True); "
        f"subprocess.run([sys.executable, '-c', {child!r}])"
    )
    started = time.monotonic()
    exit_code, output = _run_limited([sys.executable, "-c", parent], tmp_path, 2)

    assert exit_code is None
    assert "started" in output
    assert time.monotonic() - started < 10


@pytest.mark.parametrize(
    ("output", "compile_error"),
    [
        ('process "/bin/sh -c npm run build" did not complete successfully: 2', True),
        ('process "/bin/sh -c npm ci" did not complete successfully: 1', False),
        ("no space left on device", False),
    ],
)
def test_only_compile_errors_are_returned_for_repair(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, output: str, compile_error: bool
) -> None:
    async def fake_docker(*args: object, **kwargs: object) -> tuple[bool, str]:
        return False, output

    monkeypatch.setattr("sandbox.runner._run_docker", fake_docker)
    build = build_app(uuid.uuid4(), 1, tmp_path)
    if compile_error:
        assert asyncio.run(build) == (False, output)
    else:
        with pytest.raises(SandboxError):
            asyncio.run(build)
