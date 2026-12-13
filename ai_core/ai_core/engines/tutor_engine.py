from ai_core.prompts.tutor import tutor_prompt
from ai_core.schemas.tutor import TutorRequest, TutorResponse
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import generate_response


class TutorEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def respond(self, request: TutorRequest) -> TutorResponse:
        lang = request.student.language
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=f"{request.lesson_title} {request.student_message}",
            subject=request.subject,
            grade=request.student.grade,
            language=lang,
            lesson_title=request.lesson_title,
            top_k=request.rag_top_k,
        )
        system = (
            f"{build_system(lang, tutor_prompt(lang))}\n\n"
            f"{curriculum_block(request.subject, request.lesson_title, context_text[:6000])}\n"
            f"Grade: {request.student.grade}.\n"
            "Answer the latest student message. Use prior dialogue to remember what the student said. "
            "Return JSON with message, intent, ask_question, and next_step. "
            "Put any follow-up question inside message; ask_question is a boolean."
        )
        if "audio_friendly" in request.student.accessibility_needs:
            system += "\nWrite for listening: say symbols aloud and describe essential visuals in words."
        result = await generate_response(
            self.llm, TutorResponse, system, request.student_message, history=request.conversation_history,
        )
        if sources:
            result.retrieved_sources = sources
        return result
