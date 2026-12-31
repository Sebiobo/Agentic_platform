from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import CurrentUser, DbSession
from core.rate_limit import message_daily_limiter
from models.conversations import Conversation
from models.user import User
from schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    MessageCreate,
    MessageRead,
)
from services.conversation import (
    ConversationAlreadyExistsError,
    add_message,
    create_conversation,
    get_conversation,
    list_conversations,
    list_messages,
)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


async def get_owned_conversation(
    db: AsyncSession,
    current_user: User,
    conversation_id: UUID,
) -> Conversation:
    conversation = await get_conversation(db, current_user.id, conversation_id)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )
    return conversation


@router.post(
    "",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_new_conversation(
    payload: ConversationCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> ConversationRead:
    try:
        conversation = await create_conversation(
            db=db,
            user_id=current_user.id,
            project_id=payload.project_id,
        )
    except ConversationAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project already has a conversation",
        ) from None
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    return conversation


@router.get("", response_model=list[ConversationRead])
async def read_conversations(
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ConversationRead]:
    return await list_conversations(db, current_user.id, limit=limit, offset=offset)


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
async def read_messages(
    conversation_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[MessageRead]:
    conversation = await get_owned_conversation(db, current_user, conversation_id)
    return await list_messages(
        db, current_user.id, conversation.id, limit=limit, offset=offset
    )


@router.post(
    "/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: UUID,
    payload: MessageCreate,
    db: DbSession,
    current_user: CurrentUser,
) -> MessageRead:
    message_daily_limiter.check(str(current_user.id))
    conversation = await get_owned_conversation(db, current_user, conversation_id)
    return await add_message(
        db=db,
        conversation=conversation,
        role="user",
        content=payload.content,
    )
