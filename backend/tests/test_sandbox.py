import sys
import time
from pathlib import Path

from sandbox.runner import _run_limited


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
