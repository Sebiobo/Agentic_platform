import pytest

from builder.llm import (
    MAX_PROMPT_FILES_CHARS,
    AppTooLargeError,
    GeneratedFile,
    GeneratedFiles,
    _drop_unseen_changes,
    _format_current_files,
)

TOO_LARGE = "x" * MAX_PROMPT_FILES_CHARS


def test_large_files_are_named_and_never_cut() -> None:
    files = {"src/App.tsx": "app", "src/big.ts": TOO_LARGE, "src/z.ts": "small"}
    text, omitted = _format_current_files(files, ["src/App.tsx"])

    assert omitted == ["src/big.ts"]
    assert "--- src/z.ts ---\nsmall" in text
    assert "src/big.ts" in text
    assert "xxx" not in text


def test_too_large_main_file_is_an_error() -> None:
    with pytest.raises(AppTooLargeError):
        _format_current_files({"src/App.tsx": TOO_LARGE}, ["src/App.tsx"])


def test_changes_to_unseen_files_are_ignored() -> None:
    result = GeneratedFiles(
        files=[
            GeneratedFile(path="src/App.tsx", content="new"),
            GeneratedFile(path="src//Big.ts", content="guess"),
        ],
        delete=["src/big.ts", "src/old.ts"],
    )
    kept = _drop_unseen_changes(result, ["src/big.ts"])

    assert [file.path for file in kept.files] == ["src/App.tsx"]
    assert kept.delete == ["src/old.ts"]
