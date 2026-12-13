"""Orchestration for generating a project plan from the stored conversation."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from models.messages import Message
from models.project import Project
from schemas.project import ProjectPlan
from services import llm
from services.conversation import get_project_conversation, list_messages
from services.project import get_project, save_project_plan

# Planning may (re)run while the project is still being shaped, and may be
# retried after a failure. "approved", "generating", and "preview_ready" mean
# planning is already finished and must not be overwritten.
ALLOWED_PLAN_STATUSES = {
    "planning",
    "needs_clarification",
    "ready_for_approval",
    "failed",
}

# Keep prompts bounded; older messages are dropped first.
MAX_TRANSCRIPT_CHARS = 12000


class PlannerError(Exception):
    """Base class for project planning failures."""


class ProjectNotFoundError(PlannerError):
    """The project does not exist or is not owned by the current user."""


class ProjectNotPlannableError(PlannerError):
    """The project status does not allow (re)generating a plan."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow planning")


class MissingProjectContextError(PlannerError):
    """The project has no conversation messages to build a plan from."""


def _build_transcript(title: str, messages: Sequence[Message]) -> str:
    """Render the project title and messages newest-last, capped by length."""
    lines: list[str] = []
    for message in messages:
        speaker = "Assistant" if message.role == "assistant" else "User"
        lines.append(f"{speaker}: {message.content.strip()}")

    transcript = "\n".join(lines)
    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        # Keep the most recent context and trim to a line boundary when possible.
        transcript = transcript[-MAX_TRANSCRIPT_CHARS:]
        boundary = transcript.find("\n")
        if boundary != -1:
            transcript = transcript[boundary + 1 :]

    return f"Project title: {title}\n\nConversation transcript:\n{transcript}"


async def generate_project_plan(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Project:
    project = await get_project(db, user_id, project_id)
    if project is None:
        raise ProjectNotFoundError("Project not found")

    if project.status not in ALLOWED_PLAN_STATUSES:
        raise ProjectNotPlannableError(project.status)

    conversation = await get_project_conversation(db, project_id)
    if conversation is None:
        raise MissingProjectContextError("Project has no conversation")

    messages = await list_messages(db, conversation.id)
    if not messages or not any(message.role == "user" for message in messages):
        raise MissingProjectContextError("Project has no conversation messages")

    transcript = _build_transcript(project.title, messages)
    plan: ProjectPlan = await llm.generate_project_plan(transcript)

    saved = await save_project_plan(db, user_id, project_id, plan)
    if saved is None:
        raise ProjectNotFoundError("Project not found")
    return saved
