import pytest
from fastapi.testclient import TestClient

from core.rate_limit import LOGIN_EMAIL_LIMIT, RateLimiter
from db.session import get_db
from main import app


def test_login_is_limited_per_email_across_ips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_authenticate(*args: object) -> None:
        return None

    async def fake_db():
        yield None

    monkeypatch.setattr("api.routes.auth.authenticate_user", fake_authenticate)
    monkeypatch.setattr(
        "api.routes.auth.login_email_limiter", RateLimiter(LOGIN_EMAIL_LIMIT)
    )
    monkeypatch.setitem(app.dependency_overrides, get_db, fake_db)

    def login(index: int, email: str) -> int:
        client = TestClient(app, client=(f"10.0.0.{index}", 1234))
        form = {"username": email, "password": "wrong"}
        return client.post("/api/auth/login", data=form).status_code

    for index in range(LOGIN_EMAIL_LIMIT):
        assert login(index, "a@example.com") == 401
    assert login(100, " A@Example.com ") == 429
    assert login(100, "b@example.com") == 401
