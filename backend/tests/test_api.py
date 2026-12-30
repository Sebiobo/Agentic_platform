import asyncio
import os
import uuid

import httpx
import pytest

import models  # noqa: F401
from db.base import Base
from db.session import engine
from main import app

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set"
)


async def _login(client: httpx.AsyncClient) -> dict[str, str]:
    email = f"{uuid.uuid4().hex}@example.com"
    password = "correct-horse"
    created = await client.post(
        "/api/auth/register", json={"email": email, "password": password}
    )
    assert created.status_code == 201
    token = await client.post(
        "/api/auth/login", data={"username": email, "password": password}
    )
    return {"Authorization": f"Bearer {token.json()['access_token']}"}


async def _scenario() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        owner, other = await _login(client), await _login(client)
        created = await client.post(
            "/api/projects", json={"initial_prompt": "todo app"}, headers=owner
        )
        url = f"/api/projects/{created.json()['id']}"

        assert (await client.get(url, headers=owner)).status_code == 200
        for method, path in [
            ("GET", ""),
            ("POST", "/plan/generate"),
            ("POST", "/plan/approve"),
            ("POST", "/builds"),
            ("GET", "/builds/latest"),
            ("GET", "/preview"),
            ("POST", "/preview/start"),
            ("POST", "/preview/stop"),
        ]:
            response = await client.request(method, url + path, headers=other)
            assert response.status_code == 404, (method, path)

        conversation = await client.post(
            "/api/conversations",
            json={"project_id": created.json()["id"]},
            headers=owner,
        )
        messages = f"/api/conversations/{conversation.json()['id']}/messages"
        for content in ("one", "two", "three"):
            await client.post(messages, json={"content": content}, headers=owner)
        latest = await client.get(messages, params={"limit": 2}, headers=owner)
        assert [m["content"] for m in latest.json()] == ["two", "three"]
        assert (await client.get(messages, headers=other)).status_code == 404
    await engine.dispose()


def test_other_users_data_is_not_found_and_latest_messages_load() -> None:
    asyncio.run(_scenario())
