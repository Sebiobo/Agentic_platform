import asyncio
import os
import uuid

import pytest
from sqlalchemy import select

import models  # noqa: F401
from db.base import Base
from db.session import async_session, engine
from models.build import Build
from models.project import Project
from models.user import User
from services.build import (
    MAX_BUILDS_PER_USER_PER_DAY,
    MAX_CONCURRENT_BUILDS,
    UserBuildLimitError,
    create_build,
    finish_build,
    reconcile_stale_builds,
    schedule_build_run,
)

needs_database = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set"
)


async def _restart_scenario() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        user = User(email=f"{uuid.uuid4().hex}@example.com")
        db.add(user)
        await db.flush()
        project = Project(user_id=user.id, title="t", status="generating")
        db.add(project)
        await db.flush()
        build = Build(
            project_id=project.id,
            attempt=1,
            status="running",
            plan_snapshot={},
            template_version="t",
        )
        db.add(build)
        await db.commit()

        await reconcile_stale_builds(db, project_id=project.id)
        await db.refresh(build)
        assert build.status == "running"  # recent: may still be working

        await reconcile_stale_builds(db, project_id=project.id, ignore_age=True)
        await db.refresh(build)
        await db.refresh(project)
        assert (build.status, project.status) == ("failed", "failed")

        # A late result must not overwrite the reconciled state.
        await finish_build(
            build.id, status="succeeded", error_code=None, error_message=None
        )
        await db.refresh(build)
        await db.refresh(project)
        assert (build.status, project.status) == ("failed", "failed")
    await engine.dispose()


@needs_database
def test_restart_fails_active_builds() -> None:
    asyncio.run(_restart_scenario())


def test_concurrent_builds_are_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    running = peak = finished = 0

    async def fake_run_build(build_id: uuid.UUID) -> None:
        nonlocal running, peak, finished
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        finished += 1

    async def scenario() -> None:
        await asyncio.gather(*(schedule_build_run(uuid.uuid4()) for _ in range(6)))

    monkeypatch.setattr("builder.runner.run_build", fake_run_build)
    asyncio.run(scenario())
    assert (peak, finished) == (MAX_CONCURRENT_BUILDS, 6)


async def _limits_scenario() -> None:
    plan = {"summary": "s"}
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        user = User(email=f"{uuid.uuid4().hex}@example.com")
        db.add(user)
        await db.flush()
        projects = [
            Project(user_id=user.id, title="t", status="approved", plan=plan)
            for _ in range(3)
        ]
        db.add_all(projects)
        await db.commit()
        user_id, project_ids = user.id, [project.id for project in projects]

    async def start(project_id: uuid.UUID) -> uuid.UUID:
        async with async_session() as db:
            return (await create_build(db, user_id, project_id)).id

    # Parallel requests for different projects: exactly one may start.
    results = await asyncio.gather(*map(start, project_ids), return_exceptions=True)
    started = [result for result in results if isinstance(result, uuid.UUID)]
    assert len(started) == 1
    assert sum(isinstance(r, UserBuildLimitError) for r in results) == 2

    async with async_session() as db:
        for build in await db.scalars(select(Build).where(Build.id.in_(started))):
            build.status = "failed"
        db.add_all(
            Build(
                project_id=project_ids[0],
                attempt=attempt,
                status="failed",
                plan_snapshot=plan,
                template_version="t",
            )
            for attempt in range(100, 100 + MAX_BUILDS_PER_USER_PER_DAY - 1)
        )
        await db.commit()
    with pytest.raises(UserBuildLimitError, match="24 hours"):
        await start(project_ids[1])
    await engine.dispose()


@needs_database
def test_builds_are_limited_per_user() -> None:
    asyncio.run(_limits_scenario())
