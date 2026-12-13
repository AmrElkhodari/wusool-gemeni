from ai_core.prompts.tutor import lesson_prompt
from ai_core.schemas.lesson import LessonRequest, LessonResponse
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import generate_response


class LessonEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def teach(self, request: LessonRequest) -> LessonResponse:
        lang = request.student.language
        query_parts = [request.lesson_title, *request.learning_objectives]
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=" ".join(part for part in query_parts if part),
            subject=request.subject,
            grade=request.student.grade,
            language=lang,
            lesson_title=request.lesson_title,
            unit_title=request.unit_title,
            top_k=request.rag_top_k,
        )
        prompt = (
            f"{curriculum_block(request.subject, request.lesson_title, context_text)}\n"
            f"GRADE: {request.student.grade}\n"
            f"OBJECTIVES: {request.learning_objectives}\n"
            "Return JSON with title, introduction, explanation, example, check_question, expected_concept."
        )
        result = await generate_response(self.llm, LessonResponse, build_system(lang, lesson_prompt(lang)), prompt)
        if sources:
            result.retrieved_sources = sources
            result.source_note = (
                "Based on retrieved textbook passages: "
                + ", ".join(s.chunk_id for s in sources)
            )
        return result
