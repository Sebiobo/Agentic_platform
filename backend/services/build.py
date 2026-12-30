import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from db.session import async_session
from models.build import Build
from models.project import Project
from models.user import User
from services.project import get_project

logger = logging.getLogger(__name__)

# There is no scaffold template yet; bump when the generated scaffold changes.
BUILD_TEMPLATE_VERSION = "v3"

MAX_ERROR_MESSAGE_CHARS = 4_000

# Builds in these statuses are still in flight and must not be duplicated.
ACTIVE_BUILD_STATUSES = {"queued", "running"}

# "failed" means the previous build attempt failed and the locked plan can be retried.
BUILDABLE_PROJECT_STATUSES = {"approved", "failed"}

# Worst-case builder duration (see builder/llm.py + builder/runner.py): each
# LLM request may try 180s timeouts x3 attempts on Groq plus the Gemini
# fallback, and there is one generation plus up to BUILD_MAX_REPAIR_ROUNDS
# repairs; each round runs one Docker build at the sandbox build timeout.
_PROVIDER_CALL_SECONDS = 180 * 3 * 2 + 120  # + provider retry delays


def _stale_build_threshold() -> timedelta:
    rounds = settings.BUILD_MAX_REPAIR_ROUNDS + 1
    seconds = rounds * settings.SANDBOX_BUILD_TIMEOUT_SECONDS
    seconds += rounds * _PROVIDER_CALL_SECONDS
    return timedelta(seconds=seconds + 600)


STALE_BUILD_AFTER = _stale_build_threshold()
# Projects stuck in "generating" with no active build are orphaned (claim and
# finish update project and build in one transaction). The planner LLM
# timeout is 60s, so this is a wide margin.
STALE_GENERATING_AFTER = timedelta(seconds=600)


MAX_CONCURRENT_BUILDS = 2
# Per user. Failed builds count too: they also cost LLM calls.
MAX_ACTIVE_BUILDS_PER_USER = 1
MAX_BUILDS_PER_USER_PER_DAY = 20
_build_slots = asyncio.Semaphore(MAX_CONCURRENT_BUILDS)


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


class UserBuildLimitError(BuildError):
    """The user has too many active builds or used up the daily builds."""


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


async def _has_succeeded_build(db: AsyncSession, project_id: UUID) -> bool:
    good = await db.scalar(
        select(Build.id)
        .where(Build.project_id == project_id, Build.status == "succeeded")
        .limit(1)
    )
    return good is not None


async def _status_after_failed_build(db: AsyncSession, build: Build) -> str:
    # A failed edit must not strand the project in "failed" (that invites a
    # full regeneration): restore preview_ready so the last good build stays
    # previewable and re-editable.
    if build.kind == "edit" and await _has_succeeded_build(db, build.project_id):
        return "preview_ready"
    return "failed"


async def reconcile_stale_builds(
    db: AsyncSession,
    project_id: UUID | None = None,
    *,
    ignore_age: bool = False,
) -> int:
    """Fail queued/running builds older than any legitimate build duration.

    Builds run as in-process background tasks, so a restart orphans them in
    ``queued``/``running`` and blocks new builds. Stale ``generating``
    projects (with no active build) are reset likewise. ``ignore_age`` fails
    every active build, however recent. Returns the number of builds
    reconciled.
    """
    now = datetime.now(UTC)
    stale_stmt = select(Build).where(Build.status.in_(ACTIVE_BUILD_STATUSES))
    if not ignore_age:
        stale_stmt = stale_stmt.where(Build.updated_at < now - STALE_BUILD_AFTER)
    if project_id is not None:
        stale_stmt = stale_stmt.where(Build.project_id == project_id)
    stale = list((await db.scalars(stale_stmt)).all())

    for build in stale:
        build.status = "failed"
        build.phase = None
        build.error_code = "stale_build"
        build.error_message = "Build was interrupted and has been marked as failed"
        project = await db.get(Project, build.project_id)
        if project is not None and project.status == "generating":
            project.status = await _status_after_failed_build(db, build)
    if stale:
        await db.commit()

    generating_stmt = select(Project).where(
        Project.status == "generating",
        Project.id.not_in(
            select(Build.project_id).where(Build.status.in_(ACTIVE_BUILD_STATUSES))
        ),
    )
    if not ignore_age:
        generating_stmt = generating_stmt.where(
            Project.updated_at < now - STALE_GENERATING_AFTER
        )
    if project_id is not None:
        generating_stmt = generating_stmt.where(Project.id == project_id)
    stuck = list((await db.scalars(generating_stmt)).all())
    for project in stuck:
        project.status = (
            "preview_ready" if await _has_succeeded_build(db, project.id) else "failed"
        )
    if stuck:
        await db.commit()
    return len(stale)


async def recover_after_restart(db: AsyncSession) -> None:
    """Fail every build the previous process left behind and drop its files.

    shortcut: assumes one server process. With several workers, a starting
    worker would fail builds that are still running in another one.
    """
    from builder.runner import discard_attempts

    await reconcile_stale_builds(db, ignore_age=True)
    await asyncio.to_thread(discard_attempts)


async def _check_user_build_limits(db: AsyncSession, user_id: UUID) -> None:
    # The lock makes parallel requests for different projects count in turn.
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())
    user_builds = (
        select(func.count())
        .select_from(Build)
        .join(Project, Project.id == Build.project_id)
        .where(Project.user_id == user_id)
    )
    active = await db.scalar(user_builds.where(Build.status.in_(ACTIVE_BUILD_STATUSES)))
    if active >= MAX_ACTIVE_BUILDS_PER_USER:
        raise UserBuildLimitError(
            "Another of your projects is building. Wait for it to finish."
        )
    today = await db.scalar(
        user_builds.where(Build.created_at > datetime.now(UTC) - timedelta(days=1))
    )
    if today >= MAX_BUILDS_PER_USER_PER_DAY:
        raise UserBuildLimitError(
            f"You reached the limit of {MAX_BUILDS_PER_USER_PER_DAY} builds in 24 hours"
        )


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
    await _check_user_build_limits(db, project.user_id)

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
    # Orphaned builds block their project and count toward the user's limit.
    await reconcile_stale_builds(db)
    project = await _lock_owned_project(db, user_id, project_id)

    if project.plan is None:
        raise MissingBuildPlanError("Project has no plan to build")

    if project.status not in BUILDABLE_PROJECT_STATUSES:
        raise ProjectNotBuildableError(project.status)

    return await _insert_queued_build(db, project, kind="build")


async def _latest_succeeded(db: AsyncSession, project_id: UUID) -> Build | None:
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
    await reconcile_stale_builds(db)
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


async def claim_build(
    build_id: UUID,
) -> tuple[UUID, int, dict[str, Any], str, str | None, UUID | None] | None:
    """Atomically-ish move a queued build to running and capture its plan."""
    async with async_session() as db:
        result = await db.scalars(
            select(Build)
            .where(Build.id == build_id, Build.status == "queued")
            .with_for_update()
        )
        build = result.first()
        if build is None:
            return None

        build.status = "running"
        build.phase = "generating"
        build.error_code = None
        build.error_message = None

        project = await db.get(Project, build.project_id)
        if project is not None:
            project.status = "generating"

        project_id = build.project_id
        attempt = build.attempt
        plan_snapshot = build.plan_snapshot
        kind = build.kind
        edit_instruction = build.edit_instruction
        parent_build_id = build.parent_build_id
        await db.commit()
        return (
            project_id,
            attempt,
            plan_snapshot,
            kind,
            edit_instruction,
            parent_build_id,
        )


async def set_build_phase(build_id: UUID, phase: str) -> None:
    try:
        async with async_session() as db:
            build = await db.get(Build, build_id)
            if build is None or build.status != "running":
                return
            build.phase = phase
            await db.commit()
    except Exception:
        logger.exception("failed to set phase %s for build %s", phase, build_id)


async def finish_build(
    build_id: UUID,
    *,
    status: str,
    error_code: str | None,
    error_message: str | None,
) -> None:
    """Persist a build's terminal state, retrying once on failure."""
    for attempt in range(2):
        try:
            async with async_session() as db:
                build = await db.get(Build, build_id)
                # Already reconciled as stale: a newer build may be running.
                if build is None or build.status not in ACTIVE_BUILD_STATUSES:
                    return
                build.status = status
                build.phase = None
                build.error_code = error_code[:100] if error_code else None
                # PostgreSQL rejects NUL; the build would stay "running" forever.
                build.error_message = (
                    error_message.replace("\x00", "")[:MAX_ERROR_MESSAGE_CHARS]
                    if error_message
                    else None
                )
                project = await db.get(Project, build.project_id)
                if project is not None:
                    if status == "succeeded":
                        project.status = "preview_ready"
                    else:
                        project.status = await _status_after_failed_build(db, build)
                await db.commit()
                return
        except Exception:
            logger.exception(
                "failed to persist terminal state for build %s (attempt %d)",
                build_id,
                attempt + 1,
            )


async def schedule_build_run(build_id: UUID) -> None:
    """Background-task facade so routes never import builder internals."""
    from builder.runner import run_build

    # Builds over the limit wait here and stay "queued" in the database.
    async with _build_slots:
        await run_build(build_id)
