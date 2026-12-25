"""Saved Genie conversations. Each one belongs to one user."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import ChatMessage


def load_messages(session: Session, user_id: str, conversation_id: str) -> list[str]:
    return list(
        session.scalars(
            select(ChatMessage.content)
            .where(ChatMessage.user_id == user_id, ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.id)
        )
    )


def save_messages(
    session: Session, user_id: str, conversation_id: str, contents: list[str]
) -> None:
    session.add_all(
        ChatMessage(user_id=user_id, conversation_id=conversation_id, content=content)
        for content in contents
    )
    session.commit()
