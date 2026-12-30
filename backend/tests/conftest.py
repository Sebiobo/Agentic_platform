"""Fake settings, set before ``config`` is imported.

Environment variables win over ``.env``, so tests never use the real database
or real provider keys. Database tests run only when TEST_DATABASE_URL is set.
"""

import os

os.environ.update(
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL")
    or "postgresql+asyncpg://test:test@127.0.0.1:1/unused",
    SECRET_KEY="unit-test-key-" + "x" * 32,
    ALGORITHM="HS256",
    ACCESS_TOKEN_EXPIRE_MINUTES="30",
    GEMINI_API_KEY="",
    GROQ_API_KEY="",
)
