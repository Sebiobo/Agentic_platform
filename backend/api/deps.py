from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import decode_access_token
from db.session import get_db
from models.user import User
from services.user import get_user_by_id

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# "function" scope closes the session before background tasks run. The default
# scope would hold a pool connection for a whole build.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: DbSession,
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    decoded = decode_access_token(token)
    if decoded is None:
        raise credentials_exception
    subject, token_version = decoded

    try:
        user_id = UUID(subject)
    except ValueError:
        raise credentials_exception from None

    user = await get_user_by_id(db, user_id)
    if user is None or user.token_version != token_version:
        raise credentials_exception

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
