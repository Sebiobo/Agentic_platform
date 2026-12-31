import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.deps import get_current_user
from core.rate_limit import DAY_SECONDS, RateLimiter
from db.session import get_db
from main import app

ID = uuid.uuid4()


@pytest.mark.parametrize(
    ("limiter", "method", "path", "body"),
    [
        ("projects.project_daily_limiter", "POST", "projects", {"initial_prompt": "x"}),
        ("projects.planner_daily_limiter", "POST", f"projects/{ID}/plan/generate", {}),
        (
            "conversations.message_daily_limiter",
            "POST",
            f"conversations/{ID}/messages",
            {"content": "x"},
        ),
        ("preview.preview_status_limiter", "GET", f"projects/{ID}/preview", None),
        ("preview.preview_status_limiter", "POST", f"projects/{ID}/preview/stop", {}),
    ],
)
def test_costly_routes_are_limited_per_user(
    monkeypatch: pytest.MonkeyPatch,
    limiter: str,
    method: str,
    path: str,
    body: dict[str, str] | None,
) -> None:
    async def no_db():
        yield None  # a request that gets past the limiter would fail

    user = SimpleNamespace(id=uuid.uuid4())
    monkeypatch.setitem(app.dependency_overrides, get_db, no_db)
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    monkeypatch.setattr(f"api.routes.{limiter}", RateLimiter(0, DAY_SECONDS))

    response = TestClient(app).request(method, f"/api/{path}", json=body)
    assert response.status_code == 429
    assert "daily limit" in response.json()["detail"]
