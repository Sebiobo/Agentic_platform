"""Service facade between preview routes and the sandbox Docker driver.

Routes call this module instead of importing ``sandbox`` internals. Each
operation extracts plain values from the database and closes the session
before any Docker work, so no pool connection is held across external calls.
"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from sandbox import (
    DockerNotAvailableError,
    PreviewImageBuildError,
    PreviewNotReadyError,
    PreviewStartError,
    PreviewState,
    SandboxError,
    get_preview_state,
    start_preview,
    stop_preview,
)
from services.build import (
    BuildNotFoundError,
    BuildProjectNotFoundError,
    get_latest_succeeded_build,
)
from services.project import get_project

__all__ = [
    "DockerNotAvailableError",
    "PreviewImageBuildError",
    "PreviewNoSucceededBuildError",
    "PreviewNotReadyError",
    "PreviewProjectNotFoundError",
    "PreviewStartError",
    "PreviewState",
    "SandboxError",
    "read_preview_state",
    "start_project_preview",
    "stop_project_preview",
]


class PreviewProjectNotFoundError(Exception):
    """The project does not exist or is not owned by the current user."""


class PreviewNoSucceededBuildError(Exception):
    """The project has no succeeded build to preview yet."""


async def _require_project(db: AsyncSession, user_id: UUID, project_id: UUID) -> None:
    project = await get_project(db, user_id, project_id)
    if project is None:
        raise PreviewProjectNotFoundError("Project not found")


async def start_project_preview(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> PreviewState:
    await _require_project(db, user_id, project_id)
    try:
        build = await get_latest_succeeded_build(db, user_id, project_id)
    except BuildProjectNotFoundError:
        raise PreviewProjectNotFoundError("Project not found") from None
    except BuildNotFoundError:
        raise PreviewNoSucceededBuildError("No succeeded build to preview") from None

    attempt, build_id = build.attempt, build.id
    await db.close()
    return await start_preview(project_id, attempt, build_id)


async def read_preview_state(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> PreviewState:
    await _require_project(db, user_id, project_id)
    attempt: int | None = None
    try:
        build = await get_latest_succeeded_build(db, user_id, project_id)
        attempt = build.attempt
    except BuildProjectNotFoundError:
        raise PreviewProjectNotFoundError("Project not found") from None
    except BuildNotFoundError:
        attempt = None

    await db.close()
    return await get_preview_state(project_id, attempt)


async def stop_project_preview(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> PreviewState:
    await _require_project(db, user_id, project_id)
    await db.close()
    return await stop_preview(project_id)
