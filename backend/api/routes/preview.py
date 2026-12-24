from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from api.deps import CurrentUser, DbSession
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
from schemas.preview import PreviewRead
from services.build import (
    BuildNotFoundError,
    BuildProjectNotFoundError,
    get_latest_build,
)
from services.project import get_project

router = APIRouter(prefix="/api/projects", tags=["preview"])


def to_preview_read(project_id: UUID, state: PreviewState) -> PreviewRead:
    return PreviewRead(
        project_id=project_id,
        state=state.state,
        url=state.url,
        container_name=state.container_name,
        image_tag=state.image_tag,
    )


@router.post(
    "/{project_id}/preview/start",
    response_model=PreviewRead,
    status_code=status.HTTP_200_OK,
)
async def start_project_preview(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    project = await get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    try:
        build = await get_latest_build(db, current_user.id, project_id)
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except BuildNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Preview is available after a successful build",
        ) from None
    if build.status != "succeeded":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Preview is available after a successful build",
        )

    try:
        state = await start_preview(project_id, build.attempt, build.id)
    except PreviewNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except (PreviewImageBuildError, PreviewStartError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc)[:4_000],
        ) from None
    except SandboxError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc)[:4_000],
        ) from None
    return to_preview_read(project_id, state)


@router.get("/{project_id}/preview", response_model=PreviewRead)
async def read_project_preview(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    project = await get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    attempt: int | None = None
    try:
        build = await get_latest_build(db, current_user.id, project_id)
        attempt = build.attempt
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except BuildNotFoundError:
        attempt = None

    try:
        state = await get_preview_state(project_id, attempt)
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except SandboxError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc)[:4_000],
        ) from None
    return to_preview_read(project_id, state)


@router.post(
    "/{project_id}/preview/stop",
    response_model=PreviewRead,
    status_code=status.HTTP_200_OK,
)
async def stop_project_preview(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    project = await get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    try:
        state = await stop_preview(project_id)
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except SandboxError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc)[:4_000],
        ) from None
    return to_preview_read(project_id, state)
