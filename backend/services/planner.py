"""Orchestration for generating a project plan from the stored conversation."""

import copy
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from models.messages import Message
from models.project import Project
from schemas.project import ProjectPlan
from services import llm
from services.conversation import get_project_conversation, list_recent_messages
from services.project import (
    ALLOWED_PLAN_STATUSES,
    ProjectPlanConflictError,
    get_project,
    save_project_plan,
)

__all__ = [
    "ALLOWED_PLAN_STATUSES",
    "MissingProjectContextError",
    "ProjectNotFoundError",
    "ProjectNotPlannableError",
    "ProjectPlanChangedError",
    "generate_project_plan",
]

# Keep prompts bounded; SQL loads only the latest messages, then the char cap
# below trims older context first.
MAX_TRANSCRIPT_MESSAGES = 100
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


class ProjectPlanChangedError(PlannerError):
    """The project plan/status changed while the LLM was generating."""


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

    conversation = await get_project_conversation(db, user_id, project_id)
    if conversation is None:
        raise MissingProjectContextError("Project has no conversation")

    messages = await list_recent_messages(
        db, user_id, conversation.id, limit=MAX_TRANSCRIPT_MESSAGES
    )
    if not messages or not any(message.role == "user" for message in messages):
        raise MissingProjectContextError("Project has no conversation messages")

    # Extract plain values and end the transaction before the long LLM call,
    # so no pool connection is held across it.
    title = project.title
    plan_snapshot = copy.deepcopy(project.plan)
    transcript = _build_transcript(title, messages)
    await db.commit()

    plan: ProjectPlan = await llm.generate_project_plan(transcript)

    # Re-read fresh state (identity map may hold the pre-LLM snapshot) and
    # refuse to overwrite a plan/status that changed concurrently.
    db.expire_all()
    current = await get_project(db, user_id, project_id)
    if current is None:
        raise ProjectNotFoundError("Project not found")
    if current.status not in ALLOWED_PLAN_STATUSES:
        raise ProjectNotPlannableError(current.status)
    if current.plan != plan_snapshot:
        raise ProjectPlanChangedError("Project plan changed during generation")

    try:
        saved = await save_project_plan(
            db, user_id, project_id, plan, expected_plan=plan_snapshot
        )
    except ProjectPlanConflictError as exc:
        raise ProjectPlanChangedError("Project plan changed during generation") from exc
    if saved is None:
        raise ProjectNotFoundError("Project not found")
    return saved
