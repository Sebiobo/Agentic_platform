from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models.build import Build
from models.project import Project
from services.project import get_project

# There is no scaffold template yet; bump when the generated scaffold changes.
BUILD_TEMPLATE_VERSION = "v2"

# Builds in these statuses are still in flight and must not be duplicated.
ACTIVE_BUILD_STATUSES = {"queued", "running"}

# "failed" means the previous build attempt failed and the locked plan can be retried.
BUILDABLE_PROJECT_STATUSES = {"approved", "failed"}


class BuildError(Exception):
    """Base class for build failures."""


class BuildProjectNotFoundError(BuildError):
    """The project does not exist or is not owned by the current user."""


class MissingBuildPlanError(BuildError):
    """The project has no saved plan to build from."""


class ProjectNotBuildableError(BuildError):
    """The project status does not allow starting a build."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow builds")


class ProjectNotEditableError(BuildError):
    """The project has no succeeded build to edit, or its status forbids edits."""

    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(f"Project status '{status}' does not allow edits")


class ActiveBuildExistsError(BuildError):
    """A queued or running build already exists for the project."""


class BuildNotFoundError(BuildError):
    """No build matches the requested project and build identifiers."""


async def _lock_owned_project(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> Project:
    project_result = await db.scalars(
        select(Project)
        .where(Project.id == project_id, Project.user_id == user_id)
        .with_for_update()
    )
    project = project_result.first()
    if project is None:
        raise BuildProjectNotFoundError("Project not found")
    return project


async def _insert_queued_build(
    db: AsyncSession,
    project: Project,
    *,
    kind: str,
    edit_instruction: str | None = None,
    parent_build_id: UUID | None = None,
) -> Build:
    # Caller holds the project row lock, so this serializes per project.
    active_result = await db.scalars(
        select(Build).where(
            Build.project_id == project.id,
            Build.status.in_(ACTIVE_BUILD_STATUSES),
        )
    )
    if active_result.first() is not None:
        raise ActiveBuildExistsError("An active build already exists")

    max_attempt = await db.scalar(
        select(func.max(Build.attempt)).where(Build.project_id == project.id)
    )
    build = Build(
        project_id=project.id,
        attempt=(max_attempt or 0) + 1,
        kind=kind,
        edit_instruction=edit_instruction,
        parent_build_id=parent_build_id,
        status="queued",
        plan_snapshot=dict(project.plan or {}),
        template_version=BUILD_TEMPLATE_VERSION,
    )
    db.add(build)
    try:
        await db.commit()
    except IntegrityError:
        # The row lock above normally serializes builds per project. The
        # (project_id, attempt) unique constraint is the final guard when the
        # database does not honor FOR UPDATE.
        await db.rollback()
        raise ActiveBuildExistsError("An active build already exists") from None

    await db.refresh(build)
    return build


async def create_build(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Build:
    project = await _lock_owned_project(db, user_id, project_id)

    if project.plan is None:
        raise MissingBuildPlanError("Project has no plan to build")

    if project.status not in BUILDABLE_PROJECT_STATUSES:
        raise ProjectNotBuildableError(project.status)

    return await _insert_queued_build(db, project, kind="build")


async def _latest_succeeded(
    db: AsyncSession, project_id: UUID
) -> Build | None:
    result = await db.scalars(
        select(Build)
        .where(Build.project_id == project_id, Build.status == "succeeded")
        .order_by(Build.attempt.desc())
        .limit(1)
    )
    return result.first()


async def create_edit_build(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
    instruction: str,
) -> Build:
    """Queue an edit build applying ``instruction`` to the last good build."""
    project = await _lock_owned_project(db, user_id, project_id)

    if project.status != "preview_ready":
        raise ProjectNotEditableError(project.status)

    parent = await _latest_succeeded(db, project_id)
    if parent is None:
        raise ProjectNotEditableError(project.status)

    return await _insert_queued_build(
        db,
        project,
        kind="edit",
        edit_instruction=instruction,
        parent_build_id=parent.id,
    )


async def get_latest_build(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Build:
    project = await get_project(db, user_id, project_id)
    if project is None:
        raise BuildProjectNotFoundError("Project not found")

    result = await db.scalars(
        select(Build)
        .where(Build.project_id == project_id)
        .order_by(Build.attempt.desc())
        .limit(1)
    )
    build = result.first()
    if build is None:
        raise BuildNotFoundError("Build not found")
    return build


async def get_latest_succeeded_build(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
) -> Build:
    """Latest succeeded build; stays valid after a later failed edit."""
    project = await get_project(db, user_id, project_id)
    if project is None:
        raise BuildProjectNotFoundError("Project not found")

    build = await _latest_succeeded(db, project_id)
    if build is None:
        raise BuildNotFoundError("Build not found")
    return build


async def get_build(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
    build_id: UUID,
) -> Build:
    project = await get_project(db, user_id, project_id)
    if project is None:
        raise BuildProjectNotFoundError("Project not found")

    result = await db.scalars(
        select(Build).where(
            Build.id == build_id,
            Build.project_id == project_id,
        )
    )
    build = result.first()
    if build is None:
        raise BuildNotFoundError("Build not found")
    return build
