"""Legacy text tutor contract backed by the same AI Core as chat."""
from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.errors import ApiError
from backend.app.models.ask import AskRequest, AskResponse, SourceItem
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime, resolve_lesson_context, to_ai_subject, validate_language
from ai_core.schemas.common import StudentContext
from ai_core.schemas.tutor import TutorRequest

router = APIRouter()


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, runtime: AIRuntime = Depends(get_ai_runtime)) -> AskResponse:
    if request.input_mode == "voice":
        raise ApiError(501, "voice_unavailable", "Use /api/voice/chat for voice messages.")
    start = perf_counter()
    try:
        subject = to_ai_subject(request.subject or "english")
        grade = int(request.grade or 4)
        student = StudentContext(grade=grade, language=validate_language(request.language))
    except ValueError as exc:
        raise HTTPException(400, "Use grades 4 or 5, a supported subject and a supported language") from exc
    context, chunks = await resolve_lesson_context(runtime, None, request.question, subject, grade, None)
    result = await runtime.tutor_engine.respond(TutorRequest(
        student=student, subject=subject, lesson_title=subject,
        student_message=f"{request.mode}: {request.question}", textbook_context=context, use_rag=context is None,
    ))
    return AskResponse(status="success", answer=result.message, latency_ms=(perf_counter() - start) * 1000,
                       sources=[SourceItem(book=c.book_id, lesson=c.lesson_title, chunk_id=c.chunk_id,
                                           page=int(c.printed_page_number) if (c.printed_page_number or "").isascii()
                                           and c.printed_page_number.isdecimal() else None)
                                for c in result.retrieved_sources or chunks])
