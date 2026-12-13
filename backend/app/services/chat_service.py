"""
AI Chat service backed by `ai_core.engines.tutor_engine.TutorEngine`
and PostgreSQL conversation history.
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from ai_core.schemas.rag import RetrievedChunk
from ai_core.schemas.tutor import TutorRequest
from backend.app.core.config import settings
from backend.app.db.models.child import Child
from backend.app.db.models.conversation import Conversation, Message
from backend.app.db.models.lesson import LessonExplanation
from backend.app.schemas.chat import ChatSource, SendMessageResponse
from backend.app.services.ai_runtime import (
    AIRuntime,
    build_student_context,
    resolve_lesson_context,
    to_ai_subject,
)
from backend.app.services.curriculum_catalog import CurriculumCatalog


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist or belongs to another child."""


def _map_sources(chunks: list[RetrievedChunk]) -> list[ChatSource]:
    mapped: list[ChatSource] = []
    for chunk in chunks:
        parts = [chunk.lesson_title or chunk.unit_title or chunk.book_id]
        if chunk.printed_page_number:
            parts.append(f"p.{chunk.printed_page_number}")
        title = " — ".join(parts)
        snippet = chunk.content[:220].strip()
        if len(chunk.content) > 220:
            snippet += "..."
        mapped.append(ChatSource(title=title, snippet=snippet))
    return mapped


async def send_chat_message(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    db: Session,
    child: Child,
    *,
    message: str,
    lesson_id: str,
    lang: str,
    conversation_id: str | None,
    subject: str = "english",
) -> SendMessageResponse:
    student = build_student_context(child, lang)
    catalog_lesson = catalog.resolve(lesson_id, grade=child.grade) if lesson_id else None
    canonical_id = catalog_lesson.id if catalog_lesson else lesson_id
    if lesson_id and catalog_lesson is None:
        raise ConversationNotFoundError("Lesson not found")
    subject = catalog_lesson.subject if catalog_lesson else to_ai_subject(subject)
    scope = canonical_id or f"general:{subject}"
    lesson_title = catalog_lesson.lesson_title if catalog_lesson else f"General {subject} questions"
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.child_id == child.id)
            .first()
        )
        if not conv or conv.lesson_id != scope:
            raise ConversationNotFoundError("Conversation not found")
        conv_id = conv.id
    else:
        conv_id = uuid.uuid4().hex[:12]
        conv = Conversation(id=conv_id, child_id=child.id, lesson_id=scope)

    prior_rows = (
        db.query(Message)
        .filter(Message.conversation_id == conv_id)
        .order_by(Message.id.desc()).limit(20)
        .all()
    )
    history = [
        {"role": "user" if row.from_role == "user" else "assistant", "content": row.text}
        for row in reversed(prior_rows)
    ]

    explanation = db.get(LessonExplanation, (child.id, canonical_id, lang)) if catalog_lesson else None
    if explanation:
        history.insert(0, {"role": "assistant", "content": "\n".join(s["text"] for s in explanation.sections)[:5000]})

    context_text, pre_sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=f"{lesson_title} {message}" if catalog_lesson else message,
        subject=subject,
        grade=child.grade,
        lesson_title=catalog_lesson.lesson_title if catalog_lesson else None,
    )

    tutor_resp = await runtime.tutor_engine.respond(
        TutorRequest(
            student=student,
            subject=to_ai_subject(subject),  # type: ignore[arg-type]
            lesson_title=lesson_title,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            student_message=message,
            conversation_history=history,
        )
    )

    if not conversation_id:
        db.add(conv)
        db.flush()
    db.add(Message(conversation_id=conv_id, from_role="user", text=message))
    db.add(Message(conversation_id=conv_id, from_role="ai", text=tutor_resp.message))
    db.commit()

    chunks = tutor_resp.retrieved_sources or pre_sources
    sources = _map_sources(chunks) if chunks else None

    return SendMessageResponse(
        reply=tutor_resp.message,
        conversationId=conv_id,
        sources=sources,
    )


def get_conversation_history(
    db: Session,
    child: Child,
    *,
    conversation_id: str | None = None,
    lesson_id: str | None = None,
    include_thread: bool = False,
) -> list[dict[str, str]] | dict:
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.child_id == child.id)
            .first()
        )
        if not conv:
            raise ConversationNotFoundError("Conversation not found")
    elif lesson_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.child_id == child.id, Conversation.lesson_id == lesson_id)
            .order_by(Conversation.created_at.desc(), Conversation.id.desc())
            .first()
        )
        if not conv:
            return {"conversationId": None, "messages": []} if include_thread else []
    else:
        raise ValueError("Provide lessonId or conversationId")

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.id)
        .all()
    )
    result = [{"from": m.from_role, "text": m.text} for m in messages]
    return {"conversationId": conv.id, "messages": result} if include_thread else result
