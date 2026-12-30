from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ChatAskRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: int | None = None
    default_city: str | None = Field(default=None, max_length=120)


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    role: str
    content: str
    intent: str | None = None
    metadata: dict[str, Any] | None = None
    created_at: datetime


class ChatSessionResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class ChatSessionDetailResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageResponse]


class ChatAskResponse(BaseModel):
    session_id: int
    session_title: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    intent: str
    location: str | None = None
    weather_data: dict[str, Any] | None = None
    ai_provider: str  # "gemini" | "fallback"
    model_used: str | None = None
