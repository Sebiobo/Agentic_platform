import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from api.routes.auth import router as auth_router
from api.routes.builds import router as builds_router
from api.routes.conversations import router as conversations_router
from api.routes.preview import router as preview_router
from api.routes.projects import router as projects_router
from config import settings
from db.session import async_session
from services.build import recover_after_restart

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Let a failure stop startup: running on would leave orphaned builds stuck.
    async with async_session() as db:
        await recover_after_restart(db)
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(auth_router)
app.include_router(builds_router)
app.include_router(conversations_router)
app.include_router(preview_router)
app.include_router(projects_router)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response
