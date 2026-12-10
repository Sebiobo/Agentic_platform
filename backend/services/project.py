from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.project import Project
from schemas.project import ProjectCreate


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
