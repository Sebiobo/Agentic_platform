from fastapi import FastAPI

from api.routes.auth import router as auth_router
from api.routes.builds import router as builds_router
from api.routes.conversations import router as conversations_router
from api.routes.preview import router as preview_router
from api.routes.projects import router as projects_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(builds_router)
app.include_router(conversations_router)
app.include_router(preview_router)
app.include_router(projects_router)
