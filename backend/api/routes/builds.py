from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from api.deps import CurrentUser, DbSession
from core.rate_limit import build_limiter
from schemas.build import BuildEditCreate, BuildRead
from services.build import (
    ActiveBuildExistsError,
    BuildNotFoundError,
    BuildProjectNotFoundError,
    MissingBuildPlanError,
    ProjectNotBuildableError,
    ProjectNotEditableError,
    UserBuildLimitError,
    create_build,
    create_edit_build,
    get_build,
    get_latest_build,
    get_latest_succeeded_build,
    schedule_build_run,
)

router = APIRouter(prefix="/api/projects", tags=["builds"])


@router.post(
    "/{project_id}/builds",
    response_model=BuildRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_project_build(
    project_id: UUID,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
) -> BuildRead:
    build_limiter.check(str(current_user.id))
    try:
        build = await create_build(db, current_user.id, project_id)
        background_tasks.add_task(schedule_build_run, build.id)
        return build
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except MissingBuildPlanError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project has no plan to build",
        ) from None
    except ProjectNotBuildableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project status '{exc.status}' does not allow builds",
        ) from None
    except ActiveBuildExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active build already exists for this project",
        ) from None
    except UserBuildLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from None


@router.post(
    "/{project_id}/edits",
    response_model=BuildRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_project_edit(
    project_id: UUID,
    payload: BuildEditCreate,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
) -> BuildRead:
    build_limiter.check(str(current_user.id))
    try:
        build = await create_edit_build(
            db, current_user.id, project_id, payload.instruction
        )
        background_tasks.add_task(schedule_build_run, build.id)
        return build
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except ProjectNotEditableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project status '{exc.status}' does not allow edits",
        ) from None
    except ActiveBuildExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active build already exists for this project",
        ) from None
    except UserBuildLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from None


@router.get("/{project_id}/builds/latest-succeeded", response_model=BuildRead)
async def read_latest_succeeded_build(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> BuildRead:
    try:
        return await get_latest_succeeded_build(db, current_user.id, project_id)
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except BuildNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Build not found",
        ) from None


@router.get("/{project_id}/builds/latest", response_model=BuildRead)
async def read_latest_build(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> BuildRead:
    try:
        return await get_latest_build(db, current_user.id, project_id)
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except BuildNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Build not found",
        ) from None


@router.get("/{project_id}/builds/{build_id}", response_model=BuildRead)
async def read_build(
    project_id: UUID,
    build_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> BuildRead:
    try:
        return await get_build(db, current_user.id, project_id, build_id)
    except BuildProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except BuildNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Build not found",
        ) from None
