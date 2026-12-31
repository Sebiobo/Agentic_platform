import logging
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from api.deps import CurrentUser, DbSession
from config import settings
from core.rate_limit import preview_limiter, preview_status_limiter
from schemas.preview import PreviewRead
from services.preview import (
    DockerNotAvailableError,
    PreviewImageBuildError,
    PreviewNoSucceededBuildError,
    PreviewNotReadyError,
    PreviewProjectNotFoundError,
    PreviewStartError,
    PreviewState,
    SandboxError,
    read_preview_state,
    start_project_preview,
    stop_project_preview,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["preview"])


def to_preview_read(project_id: UUID, state: PreviewState) -> PreviewRead:
    url = state.url
    if url is not None:
        port = str(urlsplit(url).port)
        url = settings.PREVIEW_PUBLIC_URL.replace("{port}", port)
    return PreviewRead(
        project_id=project_id,
        state=state.state,
        url=url,
        container_name=state.container_name,
        image_tag=state.image_tag,
    )


@router.post(
    "/{project_id}/preview/start",
    response_model=PreviewRead,
    status_code=status.HTTP_200_OK,
)
async def start_project_preview_route(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    preview_limiter.check(str(current_user.id))
    try:
        state = await start_project_preview(db, current_user.id, project_id)
    except PreviewProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except PreviewNoSucceededBuildError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Preview is available after a successful build",
        ) from None
    except PreviewNotReadyError as exc:
        logger.warning("preview not ready for project %s: %s", project_id, exc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Preview is not ready",
        ) from None
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except (PreviewImageBuildError, PreviewStartError) as exc:
        logger.warning("preview start failed for project %s: %s", project_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Preview could not be started",
        ) from None
    except SandboxError as exc:
        logger.warning("preview failed for project %s: %s", project_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Preview operation failed",
        ) from None
    return to_preview_read(project_id, state)


@router.get("/{project_id}/preview", response_model=PreviewRead)
async def read_project_preview(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    preview_status_limiter.check(str(current_user.id))
    try:
        state = await read_preview_state(db, current_user.id, project_id)
    except PreviewProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except SandboxError as exc:
        logger.warning("preview read failed for project %s: %s", project_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Preview operation failed",
        ) from None
    return to_preview_read(project_id, state)


@router.post(
    "/{project_id}/preview/stop",
    response_model=PreviewRead,
    status_code=status.HTTP_200_OK,
)
async def stop_project_preview_route(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> PreviewRead:
    preview_status_limiter.check(str(current_user.id))
    try:
        state = await stop_project_preview(db, current_user.id, project_id)
    except PreviewProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except DockerNotAvailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Docker daemon is not running",
        ) from None
    except SandboxError as exc:
        logger.warning("preview stop failed for project %s: %s", project_id, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Preview operation failed",
        ) from None
    return to_preview_read(project_id, state)
