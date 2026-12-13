from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.project import Project
from schemas.project import ProjectCreate, ProjectPlan


class PlanApprovalError(Exception):
    """Base class for project plan approval failures."""


class MissingProjectPlanError(PlanApprovalError):
    """The project has no saved plan to approve."""


class ProjectNotApprovableError(PlanApprovalError):
    """The project status does not allow granting plan approval."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow approval")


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


async def list_projects(db: AsyncSession, user_id: UUID) -> list[Project]:
    result = await db.scalars(
        select(Project)
        .where(Project.user_id == user_id)
        .order_by(Project.updated_at.desc())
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
) -> Project | None:
    project = await get_project(db, user_id, project_id)
    if project is None:
        return None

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
    project = await get_project(db, user_id, project_id)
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
