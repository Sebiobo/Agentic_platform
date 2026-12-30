from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient

from api.deps import CurrentUser, DbSession, get_current_user
from db.session import get_db


def test_session_closes_before_background_tasks() -> None:
    events: list[str] = []

    async def fake_db():
        events.append("open")
        yield object()
        events.append("closed")

    async def fake_user(db: DbSession) -> object:
        return db

    app = FastAPI()
    app.dependency_overrides[get_db] = fake_db
    app.dependency_overrides[get_current_user] = fake_user

    @app.post("/")
    async def route(tasks: BackgroundTasks, db: DbSession, user: CurrentUser) -> bool:
        tasks.add_task(events.append, "background")
        return db is user

    # The user lookup and the route must share one session (logout relies on it).
    assert TestClient(app).post("/").json() is True
    assert events == ["open", "closed", "background"]
