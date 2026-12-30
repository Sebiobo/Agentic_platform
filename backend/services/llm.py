"""Provider boundary for LLM-backed project planning.

This module is the only place that talks to a specific LLM provider. It exposes a
single narrow entry point, ``generate_project_plan``, so the provider can be
swapped later without touching the planner orchestration or the HTTP layer.
"""

import logging
from typing import Any

import httpx
from pydantic import ValidationError

from config import settings
from schemas.project import ProjectPlan

logger = logging.getLogger(__name__)

MODEL = "gemini-3.5-flash"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models"
REQUEST_TIMEOUT = httpx.Timeout(60.0, connect=10.0)

SYSTEM_INSTRUCTION = (
    "You are a senior software architect. Turn the user conversation into a "
    "concrete plan for a React + Vite + TypeScript web application. "
    "Only answer with JSON that matches the provided schema. "
    "Base every decision on the conversation; ask clarifying questions in "
    "open_questions when the conversation leaves real ambiguity."
)

# Hand-written Gemini-compatible schema mirroring ``schemas.project.ProjectPlan``.
# Gemini's structured output does not support JSON Schema ``$ref``/``$defs``,
# which Pydantic's ``model_json_schema()`` emits, so the schema is spelled out.
RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "summary": {
            "type": "STRING",
            "description": "Short summary of the application being planned.",
        },
        "target_users": {
            "type": "STRING",
            "description": "Primary users of the application.",
        },
        "stack": {
            "type": "STRING",
            "enum": ["react_vite_typescript"],
            "description": "Target technology stack.",
        },
        "features": {
            "type": "ARRAY",
            "description": "Feature list for the application.",
            "minItems": 1,
            "maxItems": 15,
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {
                        "type": "STRING",
                        "description": "Short feature name.",
                    },
                    "description": {
                        "type": "STRING",
                        "description": "What the feature does.",
                    },
                    "priority": {
                        "type": "STRING",
                        "enum": ["must_have", "nice_to_have"],
                        "description": "Delivery priority of the feature.",
                    },
                },
                "required": ["name", "description", "priority"],
            },
        },
        "pages": {
            "type": "ARRAY",
            "description": "Pages of the application.",
            "minItems": 1,
            "maxItems": 10,
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {
                        "type": "STRING",
                        "description": "Short page name.",
                    },
                    "purpose": {
                        "type": "STRING",
                        "description": "What the page is for.",
                    },
                    "features": {
                        "type": "ARRAY",
                        "description": "Feature names shown on this page.",
                        "items": {"type": "STRING"},
                        "maxItems": 10,
                    },
                },
                "required": ["name", "purpose", "features"],
            },
        },
        "design_direction": {
            "type": "STRING",
            "description": "Visual and interaction direction for the app.",
        },
        "assumptions": {
            "type": "ARRAY",
            "description": "Assumptions made while planning, 500 characters each at most.",
            "items": {"type": "STRING"},
            "maxItems": 10,
        },
        "open_questions": {
            "type": "ARRAY",
            "description": (
                "Questions that need clarification before building, "
                "500 characters each at most."
            ),
            "items": {"type": "STRING"},
            "maxItems": 10,
        },
        "acceptance_criteria": {
            "type": "ARRAY",
            "description": (
                "Criteria that define a successful build, 500 characters each at most."
            ),
            "items": {"type": "STRING"},
            "minItems": 1,
            "maxItems": 20,
        },
    },
    "required": [
        "summary",
        "target_users",
        "features",
        "pages",
        "design_direction",
        "acceptance_criteria",
    ],
}


class LLMError(Exception):
    """Base class for planner provider failures."""


class LLMNotConfigured(LLMError):
    """The provider API key is missing or empty."""


class LLMTimeout(LLMError):
    """The provider did not answer in time."""


class LLMUnavailable(LLMError):
    """The provider failed or returned no usable content."""


class LLMInvalidOutput(LLMError):
    """The provider response could not be turned into a ``ProjectPlan``."""


def extract_text(body: dict[str, Any]) -> str | None:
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


def strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if not cleaned.startswith("```"):
        return cleaned

    cleaned = cleaned[3:]
    if cleaned[:4].lower() == "json":
        cleaned = cleaned[4:]
    cleaned = cleaned.strip()
    cleaned = cleaned.removesuffix("```")
    return cleaned.strip()


async def generate_project_plan(transcript: str) -> ProjectPlan:
    """Ask the provider for a validated plan based on the conversation transcript."""
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise LLMNotConfigured("GEMINI_API_KEY is not configured")

    payload: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": transcript}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": RESPONSE_SCHEMA,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{ENDPOINT}/{MODEL}:generateContent",
                headers={"x-goog-api-key": api_key},
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise LLMTimeout("The planner provider timed out") from exc
    except httpx.HTTPError as exc:
        raise LLMUnavailable("The planner provider request failed") from exc

    if not response.is_success:
        # Details may name our account; keep them in the log.
        logger.warning(
            "planner provider returned status %d: %s",
            response.status_code,
            response.text[:500],
        )
        raise LLMUnavailable("The planner provider returned an error response")

    try:
        body = response.json()
    except ValueError as exc:
        raise LLMInvalidOutput("The planner provider returned non-JSON output") from exc

    if not isinstance(body, dict):
        raise LLMUnavailable("The planner provider returned no usable response")

    text = extract_text(body)
    if text is None:
        raise LLMUnavailable("The planner provider returned no content")

    try:
        return ProjectPlan.model_validate_json(strip_code_fences(text))
    except ValidationError as exc:
        raise LLMInvalidOutput("The planner produced an invalid plan") from exc
    except ValueError as exc:
        raise LLMInvalidOutput("The planner produced unparseable output") from exc
