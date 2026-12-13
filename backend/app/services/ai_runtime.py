"""
AI Core runtime wiring and schema mapping helpers.

Keeps all direct `ai_core` imports and engine instantiation in one place
so the rest of the backend depends only on clean interfaces and settings.
"""
from __future__ import annotations

from dataclasses import dataclass

from backend.app.core.config import settings
from backend.app.db.models.child import Child
from backend.app.services.curriculum_catalog import CatalogLesson, normalize_subject

# Ensure `ai_core` package is importable (path configured in backend.app.core.config)
from ai_core.engines.assessment_engine import AssessmentEngine
from ai_core.engines.feedback_engine import FeedbackEngine
from ai_core.engines.group_engine import GroupEngine
from ai_core.engines.lesson_engine import LessonEngine
from ai_core.engines.tutor_engine import TutorEngine
from ai_core.schemas.common import StudentContext
from ai_core.schemas.rag import RAGSearchRequest, RetrievedChunk
from ai_core.services.llm_service import LLMError, LLMService, create_llm_service
from ai_core.services.rag_service import (
    AutoRAGService,
    LocalJsonRAGService,
    NullRAGService,
    PgVectorRAGService,
    RAGError,
    RAGRetriever,
)

__all__ = [
    "AIRuntime",
    "LLMError",
    "RAGError",
    "build_student_context",
    "get_ai_runtime",
    "resolve_lesson_context",
    "to_ai_subject",
]


def to_ai_subject(subject: str) -> str:
    """Validate and map API subject string to an AI Core supported Subject literal."""
    normalized = normalize_subject(subject)
    if normalized not in settings.supported_subjects:
        raise ValueError(
            f"Unsupported subject '{subject}'. Supported: {settings.supported_subjects}"
        )
    return normalized


def validate_language(lang: str) -> str:
    normalized = lang.strip().lower()
    if normalized not in settings.supported_languages:
        raise ValueError(
            f"Unsupported language '{lang}'. Supported: {settings.supported_languages}"
        )
    return normalized


def build_student_context(child: Child, lang: str) -> StudentContext:
    """Map a PostgreSQL `Child` row and target language into AI Core's `StudentContext`."""
    target_lang = validate_language(lang)
    if child.grade not in (4, 5):
        raise ValueError(
            f"Child grade '{child.grade}' is not supported by AI Core (expected 4 or 5)."
        )

    learning_preferences: list[str] = []
    accessibility_needs: list[str] = []

    if child.dyslexia_font:
        learning_preferences.extend(["short_steps", "repeat_key_points"])
    if child.read_aloud:
        accessibility_needs.extend(["describe_visuals", "audio_friendly"])
    if child.high_contrast:
        accessibility_needs.append("clear_structure")

    return StudentContext(
        student_id=str(child.id),
        grade=child.grade,  # type: ignore[arg-type]
        language=target_lang,  # type: ignore[arg-type]
        learning_preferences=learning_preferences,
        accessibility_needs=accessibility_needs,
    )


def _build_rag_service() -> RAGRetriever:
    backend = settings.rag_backend
    if backend == "none":
        return NullRAGService()

    local_service = (
        LocalJsonRAGService(settings.textbooks_dir)
        if settings.textbooks_dir.is_dir()
        else None
    )
    if backend == "local":
        return local_service or NullRAGService()

    pg_db_url = settings.rag_database_url or settings.database_url
    pg_service = (
        PgVectorRAGService(
            database_url=pg_db_url,
            embedding_model=settings.embedding_model,
            embedding_dim=settings.embedding_dim,
        )
        if pg_db_url
        else None
    )
    if backend == "pgvector":
        return pg_service or NullRAGService()

    if pg_service is not None or local_service is not None:
        return AutoRAGService(primary=pg_service, fallback=local_service)
    return NullRAGService()


@dataclass
class AIRuntime:
    """Holds instantiated AI Core services and engines."""

    llm: LLMService
    rag: RAGRetriever
    tutor_engine: TutorEngine
    lesson_engine: LessonEngine
    assessment_engine: AssessmentEngine
    group_engine: GroupEngine
    feedback_engine: FeedbackEngine

    @classmethod
    def from_settings(
        cls,
        llm: LLMService | None = None,
        rag: RAGRetriever | None = None,
    ) -> AIRuntime:
        resolved_llm = llm if llm is not None else create_llm_service()
        resolved_rag = rag or _build_rag_service()
        return cls(
            llm=resolved_llm,
            rag=resolved_rag,
            tutor_engine=TutorEngine(resolved_llm, rag=resolved_rag),
            lesson_engine=LessonEngine(resolved_llm, rag=resolved_rag),
            assessment_engine=AssessmentEngine(resolved_llm, rag=resolved_rag),
            group_engine=GroupEngine(resolved_llm, rag=resolved_rag),
            feedback_engine=FeedbackEngine(),
        )


async def resolve_lesson_context(
    runtime: AIRuntime,
    catalog_lesson: CatalogLesson | None,
    query: str,
    subject: str,
    grade: int,
    lesson_title: str | None,
) -> tuple[str | None, list[RetrievedChunk]]:
    """
    Retrieve curriculum context and source citations cleanly, including cross-lingual cases
    (e.g., an Arabic-UI student asking about an English textbook lesson).
    """
    if catalog_lesson is not None:
        context = catalog_lesson.build_context()
        if len(context.strip()) >= 10:
            chunks = [
                RetrievedChunk(
                    chunk_id=str(c.get("chunk_id") or ""),
                    content=(c.get("text") or "").strip(),
                    book_id=catalog_lesson.book_id,
                    subject=catalog_lesson.subject,
                    grade=catalog_lesson.grade,
                    language=catalog_lesson.language,
                    unit_title=catalog_lesson.unit_title,
                    lesson_title=catalog_lesson.lesson_title,
                    printed_page_number=(
                        str((c.get("metadata") or {}).get("printed_page_number"))
                        if (c.get("metadata") or {}).get("printed_page_number") is not None
                        else None
                    ),
                    score=1.0,
                )
                for c in catalog_lesson.chunks[: settings.rag_top_k]
                if (c.get("text") or "").strip()
            ]
            return context, chunks

    # Search RAG without forcing UI language so English textbooks still match Arabic UI queries.
    search_resp = await runtime.rag.retrieve(
        RAGSearchRequest(
            query=query.strip() or lesson_title or subject,
            subject=to_ai_subject(subject),  # type: ignore[arg-type]
            grade=grade if grade in (4, 5) else None,
            language=None,
            lesson_title=lesson_title,
            top_k=settings.rag_top_k,
            min_score=settings.rag_min_score,
        )
    )
    if search_resp.context_text and len(search_resp.context_text.strip()) >= 10:
        return search_resp.context_text, search_resp.chunks
    return None, search_resp.chunks


_runtime_instance: AIRuntime | None = None


def get_ai_runtime() -> AIRuntime:
    """FastAPI dependency / singleton accessor for the AI runtime."""
    global _runtime_instance
    if _runtime_instance is None:
        _runtime_instance = AIRuntime.from_settings()
    return _runtime_instance
