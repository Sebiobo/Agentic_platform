from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.project import Project
from schemas.project import ProjectCreate, ProjectPlan

# Planning may (re)run while the project is still being shaped, and may be
# retried after a failure. "approved", "generating", and "preview_ready" mean
# planning is already finished and must not be overwritten.
ALLOWED_PLAN_STATUSES = {
    "planning",
    "needs_clarification",
    "ready_for_approval",
    "failed",
}

_UNSET: Any = object()


class PlanApprovalError(Exception):
    """Base class for project plan approval failures."""


class MissingProjectPlanError(PlanApprovalError):
    """The project has no saved plan to approve."""


class ProjectNotApprovableError(PlanApprovalError):
    """The project status does not allow granting plan approval."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow approval")


class ProjectPlanConflictError(PlanApprovalError):
    """The project status (or a concurrent plan change) forbids saving a plan."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow plan updates")


async def create_project(
    db: AsyncSession,
    user_id: UUID,
    project_create: ProjectCreate,
) -> Project:
    title = " ".join(project_create.initial_prompt.split())
    if len(title) > 200:
        title = f"{title[:197]}..."
    project = Project(
        user_id=user_id,
        title=title or "Untitled project",
        status="planning",
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return project


async def list_projects(
    db: AsyncSession, user_id: UUID, *, limit: int = 50, offset: int = 0
) -> list[Project]:
    result = await db.scalars(
        select(Project)
        .where(Project.user_id == user_id)
        .order_by(Project.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.all())


async def get_project(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Project | None:
    result = await db.scalars(
        select(Project).where(
            Project.id == project_id,
            Project.user_id == user_id,
        )
    )
    return result.first()


async def save_project_plan(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
    plan: ProjectPlan,
    *,
    expected_plan: Any = _UNSET,
) -> Project | None:
    """Save a plan under a row lock, guarded by the planning state machine.

    Raises ``ProjectPlanConflictError`` when the current status does not allow
    planning, or when ``expected_plan`` was given and the stored plan changed
    concurrently (planner passes the snapshot taken before its LLM call).
    """
    result = await db.scalars(
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .with_for_update()
        # The planner already loaded this row; check what the lock returned.
        .execution_options(populate_existing=True)
    )
    project = result.first()
    if project is None:
        return None

    if project.status not in ALLOWED_PLAN_STATUSES:
        raise ProjectPlanConflictError(project.status)
    if expected_plan is not _UNSET and project.plan != expected_plan:
        raise ProjectPlanConflictError(project.status)

    project.plan = plan.model_dump(mode="json")
    project.status = (
        "needs_clarification" if plan.open_questions else "ready_for_approval"
    )
    await db.commit()
    await db.refresh(project)
    return project


async def approve_project_plan(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Project | None:
    # Locked like save_project_plan, so the plan cannot change mid-approval.
    result = await db.scalars(
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .with_for_update()
    )
    project = result.first()
    if project is None:
        return None

    if project.plan is None:
        raise MissingProjectPlanError("Project has no plan to approve")

    if project.status == "approved":
        return project

    if project.status != "ready_for_approval":
        raise ProjectNotApprovableError(project.status)

    project.status = "approved"
    await db.commit()
    await db.refresh(project)
    return project
