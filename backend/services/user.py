import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import hash_password, verify_password
from models.user import User
from schemas.user import UserCreate

# Argon2 hash of a throwaway password, verified against for unknown emails so
# login timing does not reveal whether an account exists.
_DUMMY_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$hkofxLSd4PeinwbFqC4cKQ"
    "$ydIYO2dqtxiKWu97tfhs6fkiTw6TkPZ8PvfqiW71x5A"
)


class EmailAlreadyRegisteredError(Exception):
    """Registration raced with (or duplicates) an existing email."""


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    if "\x00" in email:  # PostgreSQL rejects it; the login form allows it.
        return None
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.get(User, user_id)


async def create_user(db: AsyncSession, user_create: UserCreate) -> User:
    user = User(
        email=user_create.email,
        name=user_create.name,
        hashed_password=await hash_password(user_create.password),
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise EmailAlreadyRegisteredError("Email already registered") from None
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email.lower().strip())
    if user is None or user.hashed_password is None:
        await verify_password(password, _DUMMY_HASH)
        return None
    if not await verify_password(password, user.hashed_password):
        return None
    return user


async def revoke_user_tokens(db: AsyncSession, user: User) -> None:
    """Invalidate all outstanding tokens by bumping the token version."""
    user.token_version += 1
    await db.commit()
