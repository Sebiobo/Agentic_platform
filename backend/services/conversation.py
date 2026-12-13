from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.conversations import Conversation
from models.messages import Message
from models.project import Project
from services.project import get_project


async def create_conversation(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> Conversation | None:
    project = await get_project(db, user_id, project_id)
    if project is None:
        return None

    conversation = Conversation(project_id=project.id, project=project)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    conversation.project = project
    return conversation


async def list_conversations(db: AsyncSession, user_id: UUID) -> list[Conversation]:
    result = await db.scalars(
        select(Conversation)
        .join(Project)
        .where(Project.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.all())


async def get_conversation(
    db: AsyncSession, user_id: UUID, conversation_id: UUID
) -> Conversation | None:
    result = await db.scalars(
        select(Conversation)
        .join(Project)
        .where(
            Conversation.id == conversation_id,
            Project.user_id == user_id,
        )
    )
    return result.first()


async def get_project_conversation(
    db: AsyncSession, project_id: UUID
) -> Conversation | None:
    result = await db.scalars(
        select(Conversation).where(Conversation.project_id == project_id)
    )
    return result.first()


async def add_message(
    db: AsyncSession, conversation: Conversation, role: str, content: str
) -> Message:
    message = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
    )
    db.add(message)
    conversation.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(message)
    return message


async def list_messages(db: AsyncSession, conversation_id: UUID) -> list[Message]:
    result = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    return list(result.all())
