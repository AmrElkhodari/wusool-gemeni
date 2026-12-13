from fastapi import APIRouter, FastAPI, HTTPException

from ai_core.config import settings
from ai_core.engines.accessibility_engine import AccessibilityEngine
from ai_core.engines.assessment_engine import AssessmentEngine
from ai_core.engines.feedback_engine import FeedbackEngine
from ai_core.engines.group_engine import GroupEngine
from ai_core.engines.lesson_engine import LessonEngine
from ai_core.engines.progress_engine import ProgressEngine
from ai_core.engines.tutor_engine import TutorEngine
from ai_core.schemas.accessibility import AccessibilityRequest
from ai_core.schemas.assessment import EvaluateAnswerRequest, QuizGenerateRequest
from ai_core.schemas.group import GroupModerationRequest
from ai_core.schemas.lesson import LessonRequest
from ai_core.schemas.progress import ProgressRecord
from ai_core.schemas.rag import RAGSearchRequest, RAGSearchResponse
from ai_core.schemas.tutor import TutorRequest
from ai_core.services.llm_service import LLMError, create_llm_service
from ai_core.services.rag_service import RAGError, create_rag_service

app = FastAPI(title="Wusool AI Core", version="0.2.0")
router = APIRouter(prefix="/ai", tags=["AI Core"])

llm = create_llm_service()
rag_service = create_rag_service()
tutor_engine = TutorEngine(llm, rag=rag_service)
lesson_engine = LessonEngine(llm, rag=rag_service)
assessment_engine = AssessmentEngine(llm, rag=rag_service)
group_engine = GroupEngine(llm, rag=rag_service)
accessibility_engine = AccessibilityEngine(llm)
feedback_engine = FeedbackEngine()
progress_engine = ProgressEngine()


def _handle_llm_error(exc: Exception):
    raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/health")
async def health():
    active_model = (
        settings.ollama_model
        if settings.llm_provider == "ollama"
        else settings.gemini_model
    )
    return {
        "status": "ok",
        "service": "wusool-ai-core",
        "llm_provider": settings.llm_provider,
        "llm_model": active_model,
        "rag_backend": settings.rag_backend,
    }


@router.post("/rag/search", response_model=RAGSearchResponse)
async def rag_search(request: RAGSearchRequest):
    try:
        return await rag_service.retrieve(request)
    except (RAGError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/tutor/respond")
async def tutor_respond(request: TutorRequest):
    try:
        return await tutor_engine.respond(request)
    except (LLMError, RAGError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/lessons/teach")
async def teach_lesson(request: LessonRequest):
    try:
        return await lesson_engine.teach(request)
    except (LLMError, RAGError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/quizzes/generate")
async def generate_quiz(request: QuizGenerateRequest):
    try:
        return await assessment_engine.generate_quiz(request)
    except (LLMError, RAGError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/assess/evaluate")
async def evaluate_answer(request: EvaluateAnswerRequest):
    try:
        result = await assessment_engine.evaluate(request)
        return {"evaluation": result, "student_feedback": feedback_engine.render(result, request.student.language)}
    except (LLMError, RAGError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/groups/moderate")
async def moderate_group(request: GroupModerationRequest):
    try:
        return await group_engine.moderate(request)
    except (LLMError, RAGError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/accessibility/adapt")
async def adapt_content(request: AccessibilityRequest):
    try:
        return await accessibility_engine.adapt(request)
    except (LLMError, ValueError) as exc:
        _handle_llm_error(exc)


@router.post("/progress/summary")
async def progress_summary(records: list[ProgressRecord], language: str = "ar"):
    if language not in {"ar", "en"}:
        raise HTTPException(status_code=422, detail="language must be 'ar' or 'en'")
    return progress_engine.summarize(records, language)


app.include_router(router)
