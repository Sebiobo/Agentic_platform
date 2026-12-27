"""Provider boundary for builder file generation.

Talks to Groq (OpenAI-compatible) when configured, falling back to the
same Gemini provider as the planner (see ``services.llm``) but asking
for concrete application files instead of a plan, using its own
``MODEL`` below. The planner module is untouched; only its endpoint
constant is reused.
"""

import asyncio
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError

from config import settings
from schemas.project import ProjectPlan
from services.llm import ENDPOINT

# Antigravity-supported balanced model; builder-only (planner keeps its own model).
MODEL = "gemini-3.8-flash"

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
# Free-tier Groq model; change here if needed.
GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_MAX_COMPLETION_TOKENS = 16384

REQUEST_TIMEOUT = httpx.Timeout(180.0, connect=10.0)

MAX_GENERATED_FILES = 50
MAX_FILE_CONTENT_CHARS = 262_144
MAX_ERROR_CHARS = 12_000
MAX_PROVIDER_ATTEMPTS = 3
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
RETRY_BASE_DELAY_SECONDS = 2.0
MAX_RETRY_AFTER_SECONDS = 30.0
MAX_PROVIDER_ERROR_CHARS = 200
MAX_PROVIDER_DETAIL_CHARS = 500
MAX_REPAIR_FILES_CHARS = 20_000

SYSTEM_INSTRUCTION = (
    "You are a senior React + Vite + TypeScript engineer. Implement the "
    "planned application and answer with JSON matching the provided schema. "
    "Every file content must be the complete file, not a diff or snippet. "
    "Paths must be relative and may only be under src/ or exactly "
    "index.html. src/main.tsx must default-import App from ./App and import "
    "./index.css if you provide it. Use only react and react-dom as runtime "
    "dependencies; never import packages that are not installed. Tailwind "
    "CSS v4 is installed build-time only through the Vite plugin: Tailwind "
    "utility classes in JSX are expected and available, and src/index.css "
    "must begin with @import \"tailwindcss\"; (custom CSS may follow it). "
    "The delete array lists existing files removed by this request (empty "
    "unless an edit removes files); never list a file also in files, and "
    "never delete index.html or src/main.tsx. The project compiles with "
    "strict TypeScript (noUnusedLocals), so leave no unused imports or "
    "variables."
)

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "files": {
            "type": "ARRAY",
            "description": "Complete file contents to write under src/ or index.html.",
            "maxItems": MAX_GENERATED_FILES,
            "items": {
                "type": "OBJECT",
                "properties": {
                    "path": {
                        "type": "STRING",
                        "description": "Relative path such as src/App.tsx.",
                    },
                    "content": {
                        "type": "STRING",
                        "description": "Complete file content.",
                    },
                },
                "required": ["path", "content"],
            },
        },
        "delete": {
            "type": "ARRAY",
            "description": (
                "Paths of existing files this edit removes; empty when "
                "nothing is deleted."
            ),
            "maxItems": MAX_GENERATED_FILES,
            "items": {"type": "STRING"},
        },
    },
    "required": ["files"],
}

# Groq strict structured-output schema (standard JSON Schema dialect,
# lowercase types); mirrors GeneratedFiles below. Omit maxItems etc.:
# Pydantic validation still enforces the caps.
GROQ_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
        "delete": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["files", "delete"],
    "additionalProperties": False,
}


class GeneratedFile(BaseModel):
    path: str = Field(min_length=1, max_length=300)
    content: str = Field(max_length=MAX_FILE_CONTENT_CHARS)


class GeneratedFiles(BaseModel):
    files: list[GeneratedFile] = Field(
        default_factory=list, max_length=MAX_GENERATED_FILES
    )
    delete: list[str] = Field(
        default_factory=list, max_length=MAX_GENERATED_FILES
    )


class BuilderLLMError(Exception):
    """Base class for builder provider failures."""

    code = "llm_error"


class BuilderLLMNotConfigured(BuilderLLMError):
    code = "llm_not_configured"


class BuilderLLMTimeout(BuilderLLMError):
    code = "llm_timeout"


class BuilderLLMUnavailable(BuilderLLMError):
    code = "llm_unavailable"


class BuilderLLMInvalidOutput(BuilderLLMError):
    code = "llm_invalid_output"


def _extract_text(body: dict[str, Any]) -> str | None:
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return None

    first = candidates[0]
    if not isinstance(first, dict):
        return None

    content = first.get("content")
    if not isinstance(content, dict):
        return None

    parts = content.get("parts")
    if not isinstance(parts, list):
        return None

    chunks = [
        part["text"]
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ]
    if not chunks:
        return None
    return "".join(chunks)


def _finish_reason(body: dict[str, Any]) -> str | None:
    candidates = body.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return None

    first = candidates[0]
    if not isinstance(first, dict):
        return None

    reason = first.get("finishReason")
    if not isinstance(reason, str) or not reason.strip():
        return None
    return reason.strip()


def _extract_groq_text(body: dict[str, Any]) -> str | None:
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    first = choices[0]
    if not isinstance(first, dict):
        return None

    message = first.get("message")
    if not isinstance(message, dict):
        return None

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        return None
    return content


def _groq_finish_reason(body: dict[str, Any]) -> str | None:
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    first = choices[0]
    if not isinstance(first, dict):
        return None

    reason = first.get("finish_reason")
    if not isinstance(reason, str) or not reason.strip():
        return None
    return reason.strip()


def _provider_error_message(response: httpx.Response) -> str | None:
    try:
        body = response.json()
    except ValueError:
        return None

    if not isinstance(body, dict):
        return None

    error = body.get("error")
    if not isinstance(error, dict):
        return None

    message = error.get("message")
    if not isinstance(message, str) or not message.strip():
        return None
    detail = message.strip()[:MAX_PROVIDER_ERROR_CHARS]
    code = error.get("code")
    if isinstance(code, str) and code.strip():
        detail = f"{detail} code={code.strip()}"
    failed_generation = error.get("failed_generation")
    if isinstance(failed_generation, str) and failed_generation.strip():
        collapsed = " ".join(failed_generation.split())
        detail = f"{detail} failed_generation: {collapsed[-240:]}"
    return detail[:MAX_PROVIDER_DETAIL_CHARS]


def _retry_delay(response: httpx.Response | None, attempt: int) -> float:
    if response is not None and response.status_code in {429, 503}:
        raw = response.headers.get("retry-after")
        if raw is not None:
            try:
                seconds = float(raw)
            except ValueError:
                seconds = -1.0
            if seconds >= 0:
                return min(seconds, MAX_RETRY_AFTER_SECONDS)
    return RETRY_BASE_DELAY_SECONDS * (2**attempt)


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if not cleaned.startswith("```"):
        return cleaned

    cleaned = cleaned[3:]
    if cleaned[:4].lower() == "json":
        cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    cleaned = cleaned.removesuffix("```")
    return cleaned.strip()


async def _request_files_gemini(user_text: str) -> GeneratedFiles:
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise BuilderLLMNotConfigured("GEMINI_API_KEY is not configured")

    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
        },
    }

    # Retry only transient provider failures (429/5xx, transport); bounded.
    for attempt in range(MAX_PROVIDER_ATTEMPTS):
        is_last_attempt = attempt == MAX_PROVIDER_ATTEMPTS - 1
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(
                    f"{ENDPOINT}/{MODEL}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            if is_last_attempt:
                raise BuilderLLMTimeout("The builder provider timed out") from exc
            await asyncio.sleep(_retry_delay(None, attempt))
            continue
        except httpx.HTTPError as exc:
            if is_last_attempt:
                raise BuilderLLMUnavailable(
                    "The builder provider request failed"
                ) from exc
            await asyncio.sleep(_retry_delay(None, attempt))
            continue

        if not response.is_success:
            detail = _provider_error_message(response)
            message = (
                f"The builder provider returned status "
                f"{response.status_code}: {detail}"
                if detail
                else f"The builder provider returned status {response.status_code}"
            )
            if response.status_code not in RETRYABLE_STATUS_CODES or is_last_attempt:
                raise BuilderLLMUnavailable(message)
            await asyncio.sleep(_retry_delay(response, attempt))
            continue

        try:
            body = response.json()
        except ValueError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder provider returned non-JSON output"
            ) from exc

        if not isinstance(body, dict):
            raise BuilderLLMUnavailable(
                "The builder provider returned no usable response"
            )

        text = _extract_text(body)
        if text is None:
            finish_reason = _finish_reason(body)
            raise BuilderLLMUnavailable(
                f"The builder provider returned no content "
                f"(finishReason: {finish_reason})"
                if finish_reason
                else "The builder provider returned no content"
            )

        try:
            return GeneratedFiles.model_validate_json(_strip_code_fences(text))
        except ValidationError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder produced invalid file output"
            ) from exc
        except ValueError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder produced unparseable output"
            ) from exc

    raise BuilderLLMUnavailable("The builder provider request failed")


async def _request_files_groq(user_text: str) -> GeneratedFiles:
    api_key = settings.GROQ_API_KEY
    if not api_key:
        raise BuilderLLMNotConfigured("GROQ_API_KEY is not configured")

    payload: dict[str, Any] = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    SYSTEM_INSTRUCTION
                    + " Reply with exactly one JSON object of shape "
                    '{"files":[{"path":"src/...","content":"..."}],'
                    '"delete":[]}'
                    " and no prose or markdown."
                ),
            },
            {"role": "user", "content": user_text},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "generated_files",
                "strict": True,
                "schema": GROQ_RESPONSE_SCHEMA,
            },
        },
        # gpt-oss default budget is far too small for whole-app JSON;
        # low reasoning leaves budget for file contents.
        "max_completion_tokens": GROQ_MAX_COMPLETION_TOKENS,
        "reasoning_effort": "low",
    }

    # Retry only transient provider failures (429/5xx, transport); bounded.
    for attempt in range(MAX_PROVIDER_ATTEMPTS):
        is_last_attempt = attempt == MAX_PROVIDER_ATTEMPTS - 1
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(
                    GROQ_ENDPOINT,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            if is_last_attempt:
                raise BuilderLLMTimeout("The builder provider timed out") from exc
            await asyncio.sleep(_retry_delay(None, attempt))
            continue
        except httpx.HTTPError as exc:
            if is_last_attempt:
                raise BuilderLLMUnavailable(
                    "The builder provider request failed"
                ) from exc
            await asyncio.sleep(_retry_delay(None, attempt))
            continue

        if not response.is_success:
            detail = _provider_error_message(response)
            message = (
                f"The builder provider returned status "
                f"{response.status_code}: {detail}"
                if detail
                else f"The builder provider returned status {response.status_code}"
            )
            if response.status_code not in RETRYABLE_STATUS_CODES or is_last_attempt:
                raise BuilderLLMUnavailable(message)
            await asyncio.sleep(_retry_delay(response, attempt))
            continue

        try:
            body = response.json()
        except ValueError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder provider returned non-JSON output"
            ) from exc

        if not isinstance(body, dict):
            raise BuilderLLMUnavailable(
                "The builder provider returned no usable response"
            )

        text = _extract_groq_text(body)
        if text is None:
            finish_reason = _groq_finish_reason(body)
            raise BuilderLLMUnavailable(
                f"The builder provider returned no content "
                f"(finish_reason: {finish_reason})"
                if finish_reason
                else "The builder provider returned no content"
            )

        try:
            return GeneratedFiles.model_validate_json(_strip_code_fences(text))
        except ValidationError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder produced invalid file output"
            ) from exc
        except ValueError as exc:
            raise BuilderLLMInvalidOutput(
                "The builder produced unparseable output"
            ) from exc

    raise BuilderLLMUnavailable("The builder provider request failed")


async def _request_files(user_text: str) -> GeneratedFiles:
    # Groq primary when configured (Gemini free quota is tiny); Gemini fallback retained.
    if not settings.GROQ_API_KEY:
        return await _request_files_gemini(user_text)
    try:
        return await _request_files_groq(user_text)
    except (BuilderLLMUnavailable, BuilderLLMTimeout) as groq_exc:
        if not settings.GEMINI_API_KEY:
            raise BuilderLLMUnavailable(
                f"Groq provider failed: {groq_exc}; Gemini provider not configured"
            ) from groq_exc
        try:
            return await _request_files_gemini(user_text)
        except BuilderLLMError as gemini_exc:
            raise type(gemini_exc)(
                f"Groq provider failed: {groq_exc}; "
                f"Gemini provider failed: {gemini_exc}"
            ) from gemini_exc


async def generate_app_files(plan: ProjectPlan) -> list[GeneratedFile]:
    """Ask the provider for the complete source files for ``plan``."""
    user_text = (
        "Build the application described by this plan. Return complete "
        "contents for every source file the app needs (at minimum "
        "src/App.tsx, plus src/main.tsx and any styles/components/pages "
        "you use). Keep the single response compact: prefer the core "
        "files (src/App.tsx, src/main.tsx, src/index.css) plus only a "
        "small number of additional files, and implement the planned "
        "pages/features within App or a few components rather than "
        "many files.\n\nPlan:\n"
        f"{plan.model_dump_json(indent=2)}"
    )
    return (await _request_files(user_text)).files


def _format_current_files(
    current_files: dict[str, str], priority_paths: list[str]
) -> str:
    """Render current files for a prompt, priority paths first, capped."""
    priority = [path for path in priority_paths if path in current_files]
    ordered_paths = [
        *priority,
        *sorted(path for path in current_files if path not in priority),
    ]
    files_text = ""
    omitted_count = 0
    for index, path in enumerate(ordered_paths):
        block = f"--- {path} ---\n{current_files[path]}"
        candidate = f"{files_text}\n\n{block}" if files_text else block
        if len(candidate) <= MAX_REPAIR_FILES_CHARS:
            files_text = candidate
            continue
        if not files_text:
            files_text = block[:MAX_REPAIR_FILES_CHARS]
            omitted_count = len(ordered_paths) - index - 1
        else:
            omitted_count = len(ordered_paths) - index
        break
    if omitted_count:
        note = f"[{omitted_count} additional file(s) omitted for brevity]"
        files_text = f"{files_text}\n\n{note}" if files_text else note
    return files_text


async def repair_app_files(
    plan: ProjectPlan,
    current_files: dict[str, str],
    error_output: str,
) -> list[GeneratedFile]:
    """Ask the provider for full-file replacements that fix a failed build."""
    files_text = _format_current_files(
        current_files,
        sorted(path for path in current_files if path in error_output),
    )
    user_text = (
        "The generated application failed to build. Fix it and return "
        "complete replacement contents ONLY for the files that change "
        "(you may also add new files under src/). Do not return unchanged "
        "files.\n\nPlan:\n"
        f"{plan.model_dump_json(indent=2)}\n\n"
        f"Build output (tail):\n{error_output[-MAX_ERROR_CHARS:]}\n\n"
        f"Current files:\n{files_text}"
    )
    return (await _request_files(user_text)).files


_EDIT_PRIORITY_PATHS = ["src/App.tsx", "src/index.css", "index.html", "src/main.tsx"]


async def edit_app_files(
    plan: ProjectPlan,
    current_files: dict[str, str],
    instruction: str,
) -> GeneratedFiles:
    """Ask the provider for full-file replacements applying ``instruction``."""
    files_text = _format_current_files(current_files, _EDIT_PRIORITY_PATHS)
    user_text = (
        "Apply the user's edit instruction to the existing application. "
        "Return in `files` the complete contents ONLY of new/changed "
        "files (never unchanged files; you may add new files under src/). "
        "Return in `delete` the paths of existing files this edit removes "
        "(do not also return them in `files`); use [] when nothing is "
        "deleted. Preserve the existing app's structure, imports "
        "and behavior except where the instruction requires a change; "
        "the instruction overrides the plan where they conflict. You "
        "cannot install new dependencies — use only react and react-dom "
        "at runtime (Tailwind CSS v4 utility classes are available).\n\n"
        f"Edit instruction:\n{instruction}\n\n"
        f"Plan:\n{plan.model_dump_json(indent=2)}\n\n"
        f"Current files:\n{files_text}"
    )
    return await _request_files(user_text)
