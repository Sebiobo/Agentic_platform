from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from api.deps import CurrentUser, DbSession
from schemas.project import ProjectCreate, ProjectRead
from services.project import create_project, get_project, list_projects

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
    return await create_project(db, current_user.id, payload)


@router.get("", response_model=list[ProjectRead])
async def read_projects(
    db: DbSession,
    current_user: CurrentUser,
) -> list[ProjectRead]:
    return await list_projects(db, current_user.id)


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
