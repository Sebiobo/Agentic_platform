from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from api.deps import CurrentUser, DbSession
from core.rate_limit import (
    planner_daily_limiter,
    planner_limiter,
    project_daily_limiter,
)
from schemas.project import ProjectCreate, ProjectPlan, ProjectRead
from services.llm import (
    LLMInvalidOutput,
    LLMNotConfigured,
    LLMTimeout,
    LLMUnavailable,
)
from services.planner import (
    MissingProjectContextError,
    ProjectNotFoundError,
    ProjectNotPlannableError,
    ProjectPlanChangedError,
    generate_project_plan,
)
from services.project import (
    MissingProjectPlanError,
    ProjectNotApprovableError,
    ProjectPlanConflictError,
    approve_project_plan,
    create_project,
    get_project,
    list_projects,
    save_project_plan,
)

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post(
    "",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_new_project(
    payload: ProjectCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> ProjectRead:
    project_daily_limiter.check(str(current_user.id))
    return await create_project(db, current_user.id, payload)


@router.get("", response_model=list[ProjectRead])
async def read_projects(
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ProjectRead]:
    return await list_projects(db, current_user.id, limit=limit, offset=offset)


@router.get("/{project_id}", response_model=ProjectRead)
async def read_project(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> ProjectRead:
    project = await get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return project


@router.put(
    "/{project_id}/plan",
    response_model=ProjectRead,
    status_code=status.HTTP_200_OK,
)
async def update_project_plan(
    project_id: UUID,
    payload: ProjectPlan,
    db: DbSession,
    current_user: CurrentUser,
) -> ProjectRead:
    try:
        project = await save_project_plan(
            db,
            current_user.id,
            project_id,
            payload,
        )
    except ProjectPlanConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project status '{exc.status}' does not allow plan updates",
        ) from None
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return project


@router.post(
    "/{project_id}/plan/generate",
    response_model=ProjectRead,
    status_code=status.HTTP_200_OK,
)
async def generate_project_plan_for_project(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> ProjectRead:
    planner_limiter.check(str(current_user.id))
    planner_daily_limiter.check(str(current_user.id))
    try:
        project = await generate_project_plan(db, current_user.id, project_id)
    except ProjectNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        ) from None
    except ProjectNotPlannableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project status '{exc.status}' does not allow planning",
        ) from None
    except ProjectPlanChangedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project was modified while the plan was being generated",
        ) from None
    except MissingProjectContextError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project has no conversation messages to plan from",
        ) from None
    except LLMNotConfigured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Planner is not configured",
        ) from None
    except LLMTimeout:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Planner provider timed out",
        ) from None
    except LLMUnavailable:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Planner provider request failed",
        ) from None
    except LLMInvalidOutput:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Planner returned an invalid plan",
        ) from None
    return project


@router.post(
    "/{project_id}/plan/approve",
    response_model=ProjectRead,
    status_code=status.HTTP_200_OK,
)
async def approve_project_plan_for_project(
    project_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> ProjectRead:
    try:
        project = await approve_project_plan(
            db,
            current_user.id,
            project_id,
        )
    except ProjectNotApprovableError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project status '{exc.status}' does not allow approval",
        ) from None
    except MissingProjectPlanError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project has no plan to approve",
        ) from None
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return project
