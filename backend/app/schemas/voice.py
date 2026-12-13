from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class STTResponse(BaseModel):
    text: str


class VoiceChatResponse(BaseModel):
    transcript: str
    reply: str
    conversationId: str
    audioUrl: Optional[str] = None


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    lang: Literal["ar", "en"] = "ar"


class RAGDocumentResponse(BaseModel):
    id: str
    status: str
