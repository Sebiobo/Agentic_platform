from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import CurrentUser, DbSession
from models.conversations import Conversation
from models.user import User
from schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    MessageCreate,
    MessageRead,
)
from services.conversation import (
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
    conversation = await create_conversation(
        db=db,
        user_id=current_user.id,
        project_id=payload.project_id,
    )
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
) -> list[Conversation]:
    return await list_conversations(db, current_user.id)


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
async def read_messages(
    conversation_id: UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> list[MessageRead]:
    conversation = await get_owned_conversation(db, current_user, conversation_id)
    return await list_messages(db, conversation.id)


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
    conversation = await get_owned_conversation(db, current_user, conversation_id)
    return await add_message(
        db=db,
        conversation=conversation,
        role="user",
        content=payload.content,
    )
