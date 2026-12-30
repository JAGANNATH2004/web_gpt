import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.user import SavedLocation, User
from app.schemas.chat import (
    ChatAskRequest,
    ChatAskResponse,
    ChatMessageResponse,
    ChatSessionDetailResponse,
    ChatSessionResponse,
)
from app.services.nlp_engine import WeatherGPTEngine
from app.services.weather_client import WeatherClient, get_weather_client

router = APIRouter(prefix="/api/chat", tags=["WeatherGPT Chat"])


def get_nlp_engine(weather_client: WeatherClient = Depends(get_weather_client)) -> WeatherGPTEngine:
    """FastAPI dependency returning a WeatherGPTEngine instance."""
    return WeatherGPTEngine(weather_client=weather_client)


def _serialize_message(msg: ChatMessage) -> ChatMessageResponse:
    metadata = None
    if msg.metadata_json:
        try:
            metadata = json.loads(msg.metadata_json)
        except ValueError:
            metadata = None
    return ChatMessageResponse(
        id=msg.id,
        session_id=msg.session_id,
        role=msg.role,
        content=msg.content,
        intent=msg.intent,
        metadata=metadata,
        created_at=msg.created_at,
    )


def _extract_last_city(messages: list[ChatMessage]) -> str | None:
    for msg in reversed(messages):
        if msg.role == "assistant" and msg.metadata_json:
            try:
                meta = json.loads(msg.metadata_json)
                if meta.get("location"):
                    return str(meta["location"])
            except ValueError:
                continue
    return None


@router.post("/ask", response_model=ChatAskResponse)
async def ask_weathergpt(
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    engine: WeatherGPTEngine = Depends(get_nlp_engine),
) -> ChatAskResponse:
    """Ask WeatherGPT a natural-language weather or climate question and persist chat history."""
    if payload.session_id is not None:
        session = db.scalar(
            select(ChatSession).where(
                ChatSession.id == payload.session_id,
                ChatSession.user_id == current_user.id,
            )
        )
        if session is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
    else:
        title = payload.message.strip()[:60]
        if len(payload.message.strip()) > 60:
            title += "..."
        session = ChatSession(user_id=current_user.id, title=title or "New Weather Chat")
        db.add(session)
        db.flush()

    existing_messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        )
    )
    history = [{"role": m.role, "content": m.content} for m in existing_messages[-6:]]
    last_city = _extract_last_city(existing_messages)

    default_city = payload.default_city
    if not default_city:
        default_loc = db.scalar(
            select(SavedLocation).where(
                SavedLocation.user_id == current_user.id,
                SavedLocation.is_default.is_(True),
            )
        )
        if default_loc is not None:
            default_city = default_loc.city_name

    result = await engine.answer(
        message=payload.message.strip(),
        history=history,
        default_city=default_city,
        last_city=last_city,
    )

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=payload.message.strip(),
        intent=result.intent,
        metadata_json=json.dumps({"location": result.location}) if result.location else None,
    )
    assistant_meta = {
        "location": result.location,
        "ai_provider": result.ai_provider,
        "model_used": result.model_used,
        "weather_kind": result.weather_data.get("kind") if result.weather_data else None,
    }
    assistant_msg = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result.reply,
        intent=result.intent,
        metadata_json=json.dumps(assistant_meta),
    )
    session.updated_at = datetime.now(timezone.utc)
    db.add_all([user_msg, assistant_msg])
    db.commit()
    db.refresh(session)
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatAskResponse(
        session_id=session.id,
        session_title=session.title,
        user_message=_serialize_message(user_msg),
        assistant_message=_serialize_message(assistant_msg),
        intent=result.intent,
        location=result.location,
        weather_data=result.weather_data,
        ai_provider=result.ai_provider,
        model_used=result.model_used,
    )


@router.get("/sessions", response_model=list[ChatSessionResponse])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSessionResponse]:
    """List the authenticated user's chat sessions ordered by most recently updated."""
    stmt = (
        select(ChatSession, func.count(ChatMessage.id))
        .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
        .where(ChatSession.user_id == current_user.id)
        .group_by(ChatSession.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
    )
    rows = db.execute(stmt).all()
    return [
        ChatSessionResponse(
            id=session.id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=int(count),
        )
        for session, count in rows
    ]


@router.get("/sessions/{session_id}", response_model=ChatSessionDetailResponse)
def get_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSessionDetailResponse:
    """Return a specific chat session and its ordered message history."""
    session = db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )

    messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at, ChatMessage.id)
        )
    )
    return ChatSessionDetailResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[_serialize_message(m) for m in messages],
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a chat session owned by the authenticated user."""
    session = db.scalar(
        select(ChatSession).where(
            ChatSession.id == session_id,
            ChatSession.user_id == current_user.id,
        )
    )
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    db.delete(session)
    db.commit()
