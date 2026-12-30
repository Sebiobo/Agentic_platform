from pathlib import Path

import pytest

from builder.llm import MAX_GENERATED_FILES
from builder.runner import _validate_generated_path, _write_scaffold


def test_edit_keeps_every_file_of_a_large_app(tmp_path: Path) -> None:
    current = {f"src/c{i}.ts": str(i) for i in range(MAX_GENERATED_FILES + 20)}
    written = _write_scaffold(tmp_path, current)

    assert current.items() <= written.items()
    assert all((tmp_path / path).read_text() == text for path, text in current.items())


@pytest.mark.parametrize(
    "path",
    [
        "",
        "package.json",
        "vite.config.ts",
        "/etc/passwd",
        "C:/Windows/x.ts",
        "../src/App.tsx",
        "src/../package.json",
        "src\\App.tsx",
        "src/.env",
        "src/node_modules/x.js",
        " src/App.tsx",
        "src/a\x00.ts",
    ],
)
def test_unsafe_generated_paths_are_rejected(path: str) -> None:
    assert _validate_generated_path(path) is None


@pytest.mark.parametrize("path", ["index.html", "src/App.tsx", "src/pages/Home.tsx"])
def test_app_sources_are_accepted(path: str) -> None:
    assert _validate_generated_path(path) == path
