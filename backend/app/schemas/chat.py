from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated


class ChatSource(BaseModel):
    title: str
    snippet: str


class SendMessageRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    lessonId: str = Field(default="", max_length=100)
    subject: str = "english"
    lang: str = "ar"
    conversationId: Optional[str] = None


class SendMessageResponse(BaseModel):
    reply: str
    conversationId: str
    sources: Optional[list[ChatSource]] = None
