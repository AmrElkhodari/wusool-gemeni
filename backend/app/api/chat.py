"""
AI Chat HTTP routes (thin handlers delegating to `chat_service`).

POST /api/chat/messages
GET  /api/chat/history?conversationId=<id>|lessonId=<id>
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.db.models.child import Child
from backend.app.schemas.chat import SendMessageRequest, SendMessageResponse
from backend.app.services import chat_service
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime, to_ai_subject
from backend.app.services.chat_service import ConversationNotFoundError
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog

router = APIRouter()


@router.post("/chat/messages", response_model=SendMessageResponse)
async def send_message(
    body: SendMessageRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await chat_service.send_chat_message(
            runtime,
            catalog,
            db,
            child,
            message=body.message,
            lesson_id=body.lessonId,
            lang=body.lang,
            conversation_id=body.conversationId,
            subject=body.subject,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/chat/history")
def get_chat_history(
    conversationId: Optional[str] = Query(default=None),
    lessonId: Optional[str] = Query(default=None),
    subject: str = Query(default="english"),
    includeThread: bool = Query(default=False),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        lesson = catalog.resolve(lessonId, grade=child.grade) if lessonId else None
        return chat_service.get_conversation_history(
            db,
            child,
            conversation_id=conversationId,
            lesson_id=(lesson.id if lesson else lessonId) or f"general:{to_ai_subject(subject)}",
            include_thread=includeThread,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
