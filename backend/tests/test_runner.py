import pytest

from builder.runner import _validate_generated_path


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
