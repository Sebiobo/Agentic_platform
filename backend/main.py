from fastapi import FastAPI

from api.routes.auth import router as auth_router
from api.routes.conversations import router as conversations_router

app = FastAPI()
app.include_router(auth_router)
app.include_router(conversations_router)
