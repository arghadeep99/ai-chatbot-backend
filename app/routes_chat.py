import logging
import re
from uuid import uuid4
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import OPENAI_MODEL
from app.db import get_db
from app.models import ChatMessage as ChatMessageModel, ChatSession, User
from app.openai_client import get_openai_client
from app.routes_users import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    reply: str
    model: str


class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    created_at: str


class ChatSessionResponse(BaseModel):
    id: int
    title: str
    created_at: str
    updated_at: str
    messages: List[ChatMessageResponse]


MAX_TURNS = 10


def get_or_create_chat_session(db: Session, user: User) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(ChatSession.created_at.desc())
        .first()
    )
    if session:
        return session

    session = ChatSession(user_id=user.id, title="Chat")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def serialize_chat_message(message: ChatMessageModel) -> Dict[str, Any]:
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }


def serialize_chat_session(session: ChatSession) -> Dict[str, Any]:
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
        "messages": [serialize_chat_message(message) for message in session.messages],
    }


def build_history_messages(session: ChatSession, new_message: str) -> list:
    messages = [{"role": "system", "content": "You are a helpful assistant."}]
    for item in session.messages[-(MAX_TURNS * 2):]:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": new_message})
    return messages


def prune_old_messages(db: Session, session: ChatSession) -> None:
    keep_count = MAX_TURNS * 2
    if len(session.messages) <= keep_count:
        return

    old_messages = session.messages[:-keep_count]
    for message in old_messages:
        db.delete(message)
    db.commit()


def build_sse_event(event_type: str, data: str) -> str:
    return "event: {event_type}\ndata: {data}\n\n".format(event_type=event_type, data=data)


def should_flush_stream_buffer(buffer: str) -> bool:
    if not buffer:
        return False
    if "\n" in buffer:
        return True
    if len(buffer) >= 40:
        return True
    return bool(re.search(r"[\s\.\!\?,:;]$", buffer))


@router.post("", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    chat_session = get_or_create_chat_session(db, current_user)
    client = get_openai_client()

    input_messages = build_history_messages(chat_session, data.message)

    logger.info(
        "Sending chat request to OpenAI model=%s messages=%s user=%s",
        OPENAI_MODEL,
        len(input_messages),
        current_user.email,
    )

    try:
        response = client.responses.create(
            model=OPENAI_MODEL,
            input=input_messages,
        )
    except Exception as exc:
        logger.exception("OpenAI chat request failed")
        raise HTTPException(status_code=502, detail="Failed to get response from OpenAI") from exc

    reply_text = getattr(response, "output_text", "") or ""
    if not reply_text:
        logger.warning("OpenAI response returned no output_text")
        raise HTTPException(status_code=502, detail="OpenAI returned an empty response")

    user_message = ChatMessageModel(session_id=chat_session.id, role="user", content=data.message)
    assistant_message = ChatMessageModel(session_id=chat_session.id, role="assistant", content=reply_text)
    db.add(user_message)
    db.add(assistant_message)
    db.commit()
    prune_old_messages(db, chat_session)

    logger.info("OpenAI chat response received model=%s", OPENAI_MODEL)
    return ChatResponse(reply=reply_text, model=OPENAI_MODEL)


@router.post("/stream")
def chat_stream(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    chat_session = get_or_create_chat_session(db, current_user)
    input_messages = build_history_messages(chat_session, data.message)
    client = get_openai_client()
    reply_chunks = []
    stream_id = uuid4().hex

    logger.info(
        "Streaming chat request to OpenAI model=%s messages=%s user=%s",
        OPENAI_MODEL,
        len(input_messages),
        current_user.email,
    )

    def event_generator():
        logger.info("SSE stream opened for user=%s", current_user.email)
        yield "event: stream\ndata: {stream_id}\n\n".format(stream_id=stream_id)
        yield ": connected\n\n"
        buffer = ""
        try:
            stream = client.responses.create(
                model=OPENAI_MODEL,
                input=input_messages,
                stream=True,
            )

            for event in stream:
                event_type = getattr(event, "type", "")
                if event_type == "response.output_text.delta":
                    chunk = getattr(event, "delta", "") or ""
                    if chunk:
                        reply_chunks.append(chunk)
                        buffer += chunk
                        if should_flush_stream_buffer(buffer):
                            logger.info("SSE chunk sent len=%s user=%s", len(buffer), current_user.email)
                            yield build_sse_event("delta", buffer)
                            buffer = ""
                elif event_type == "response.completed":
                    if buffer:
                        logger.info("SSE final chunk sent len=%s user=%s", len(buffer), current_user.email)
                        yield build_sse_event("delta", buffer)
                        buffer = ""
                    yield build_sse_event("done", "[DONE]")
        except Exception:
            logger.exception("OpenAI streaming chat request failed")
            yield build_sse_event("error", "Failed to get response from OpenAI")
            return

        if buffer:
            logger.info("SSE trailing chunk sent len=%s user=%s", len(buffer), current_user.email)
            yield build_sse_event("delta", buffer)

        reply_text = "".join(reply_chunks).strip()
        if reply_text:
            user_message = ChatMessageModel(session_id=chat_session.id, role="user", content=data.message)
            assistant_message = ChatMessageModel(session_id=chat_session.id, role="assistant", content=reply_text)
            db.add(user_message)
            db.add(assistant_message)
            db.commit()
            prune_old_messages(db, chat_session)
            logger.info("OpenAI streaming chat response received model=%s", OPENAI_MODEL)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Content-Type": "text/event-stream",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Stream-Id": stream_id,
        },
    )


@router.get("/history")
def chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.created_at.desc())
        .all()
    )

    return {
        "user": {
            "name": current_user.name,
            "email": current_user.email,
        },
        "sessions": [serialize_chat_session(session) for session in sessions],
    }
