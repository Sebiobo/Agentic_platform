import asyncio
import os
import uuid

import pytest

import models  # noqa: F401
from db.base import Base
from db.session import async_session, engine
from models.project import Project
from models.user import User
from schemas.project import ProjectPlan
from services.project import (
    ProjectPlanConflictError,
    approve_project_plan,
    get_project,
    save_project_plan,
)

PLAN = ProjectPlan.model_validate(
    {
        "summary": "s",
        "target_users": "u",
        "features": [{"name": "f", "description": "d", "priority": "must_have"}],
        "pages": [{"name": "p", "purpose": "p"}],
        "design_direction": "d",
        "acceptance_criteria": ["a"],
    }
)


async def _scenario() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_session() as planner, async_session() as other:
        user = User(email=f"{uuid.uuid4().hex}@example.com")
        planner.add(user)
        await planner.flush()
        project = Project(user_id=user.id, title="t", status="planning")
        planner.add(project)
        await planner.commit()
        await save_project_plan(planner, user.id, project.id, PLAN)

        # The planner has the project loaded when the user approves it elsewhere.
        await get_project(planner, user.id, project.id)
        await approve_project_plan(other, user.id, project.id)
        with pytest.raises(ProjectPlanConflictError):
            await save_project_plan(planner, user.id, project.id, PLAN)
    await engine.dispose()


@pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set"
)
def test_plan_approved_meanwhile_is_not_overwritten() -> None:
    asyncio.run(_scenario())
