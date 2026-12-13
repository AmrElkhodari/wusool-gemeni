from ai_core.config import settings
from ai_core.prompts.system import global_prompt
from ai_core.schemas.common import Language, Subject
from ai_core.schemas.rag import RAGSearchRequest, RetrievedChunk
from ai_core.services.rag_service import RAGRetriever


def build_system(language: str, task_prompt: str) -> str:
    return f"{global_prompt(language)}\n\n{task_prompt}"


def curriculum_block(subject: str, lesson_title: str, textbook_context: str) -> str:
    return (
        f"SUBJECT: {subject}\n"
        f"LESSON: {lesson_title}\n"
        "TEXTBOOK CONTEXT (the only source of curriculum facts):\n"
        f"{textbook_context}"
    )


async def resolve_curriculum_context(
    *,
    rag: RAGRetriever | None,
    provided_context: str | None,
    use_rag: bool,
    query: str,
    subject: Subject,
    grade: int | None = None,
    language: Language | None = None,
    lesson_title: str | None = None,
    unit_title: str | None = None,
    top_k: int | None = None,
) -> tuple[str, list[RetrievedChunk]]:
    """Return supplied textbook_context or retrieve relevant chunks via RAG."""
    if provided_context and len(provided_context.strip()) >= 10:
        return provided_context.strip(), []

    if use_rag and rag is not None:
        search_req = RAGSearchRequest(
            query=query.strip() or (lesson_title or subject),
            subject=subject,
            grade=grade if grade in (4, 5) else None,
            # Do not filter textbook chunks by student UI language: an Arabic-speaking
            # student asking about the English textbook still needs English chunks.
            language=None,
            lesson_title=lesson_title,
            unit_title=unit_title,
            top_k=top_k or settings.rag_top_k,
            min_score=settings.rag_min_score,
        )
        result = await rag.retrieve(search_req)
        if result.chunks and result.context_text:
            return result.context_text, result.chunks

    return (
        "No matching textbook context was found in the curriculum database.",
        [],
    )
