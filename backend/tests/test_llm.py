import asyncio
import json
from collections.abc import Callable

import httpx
import pytest

from builder import llm
from builder.llm import (
    MAX_PROMPT_FILES_CHARS,
    AppTooLargeError,
    BuilderLLMInvalidOutput,
    BuilderLLMUnavailable,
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


FILES_JSON = json.dumps({"files": [{"path": "src/App.tsx", "content": "ok"}]})
GROQ_OK = {"choices": [{"message": {"content": FILES_JSON}}]}
GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": FILES_JSON}]}}]}


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Callable[..., list[str]]:
    """Answer provider calls with the given responses; returns the hosts called."""
    real_client = httpx.AsyncClient

    def install(*responses: httpx.Response) -> list[str]:
        queue, hosts = list(responses), []

        def handle(request: httpx.Request) -> httpx.Response:
            hosts.append(request.url.host)
            return queue.pop(0)

        transport = httpx.MockTransport(handle)
        monkeypatch.setattr(
            llm.httpx, "AsyncClient", lambda **kw: real_client(transport=transport)
        )
        monkeypatch.setattr(llm, "_retry_delay", lambda response, attempt: 0)
        monkeypatch.setattr(llm.settings, "GROQ_API_KEY", "groq")
        monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "gemini")
        return hosts

    return install


def _request() -> list[str]:
    return [file.path for file in asyncio.run(llm._request_files("x")).files]


def test_busy_provider_is_retried(provider: Callable[..., list[str]]) -> None:
    hosts = provider(httpx.Response(429), httpx.Response(200, json=GROQ_OK))
    assert _request() == ["src/App.tsx"]
    assert hosts == ["api.groq.com"] * 2


GROQ_BAD = {"choices": [{"message": {"content": "not json"}}]}
GEMINI_BAD = {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}


@pytest.mark.parametrize(
    "groq_response", [httpx.Response(413), httpx.Response(200, json=GROQ_BAD)]
)
def test_failed_groq_falls_back_to_gemini(
    provider: Callable[..., list[str]], groq_response: httpx.Response
) -> None:
    hosts = provider(groq_response, httpx.Response(200, json=GEMINI_OK))
    assert _request() == ["src/App.tsx"]
    assert hosts == ["api.groq.com", "generativelanguage.googleapis.com"]


def test_provider_details_are_not_in_the_error(
    provider: Callable[..., list[str]],
) -> None:
    secret = {"error": {"message": "limit reached in organization org_123"}}
    provider(httpx.Response(400, json=secret), httpx.Response(400, json=secret))
    with pytest.raises(BuilderLLMUnavailable) as error:
        _request()
    assert "status 400" in str(error.value)
    assert "org_123" not in str(error.value)


def test_invalid_files_are_an_error(provider: Callable[..., list[str]]) -> None:
    provider(httpx.Response(200, json=GROQ_BAD), httpx.Response(200, json=GEMINI_BAD))
    with pytest.raises(BuilderLLMInvalidOutput):
        _request()
