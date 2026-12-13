"""
Study flow HTTP routes (thin handlers delegating to `study_service`).

POST /api/study/lesson
POST /api/study/explain
POST /api/study/exercises
GET  /api/lessons/{id}?lang=
POST /api/exercises/{questionId}/check
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.app.core.dependencies import get_current_child, get_db
from backend.app.db.models.child import Child
from backend.app.db.models.lesson import LessonExplanation
from backend.app.api.progress import record_completion
from backend.app.core.config import settings
from backend.app.schemas.study import (
    CheckAnswerRequest,
    CheckAnswerResponse,
    CatalogLessonRef,
    ExercisesRequest,
    ExercisesResponse,
    ExplainRequest,
    ExplainResponse,
    LessonContentResponse,
    LessonMatchRequest,
    LessonMatchResponse,
)
from backend.app.services import study_service
from backend.app.services.ai_runtime import AIRuntime, get_ai_runtime, validate_language
from backend.app.services.curriculum_catalog import CurriculumCatalog, get_curriculum_catalog
from backend.app.services.study_service import InvalidSelectionError, ResourceNotFoundError

router = APIRouter()


@router.get("/study/catalog", response_model=list[CatalogLessonRef])
def list_lessons(child: Child = Depends(get_current_child), catalog: CurriculumCatalog = Depends(get_curriculum_catalog)):
    return [CatalogLessonRef(id=lesson.id, title=lesson.lesson_title, subject=lesson.subject, unit=lesson.unit_title)
            for subject in settings.supported_subjects
            for lesson in catalog.list_lessons(subject=subject, grade=child.grade)]


@router.post("/study/lesson", response_model=LessonMatchResponse)
async def find_lesson(
    body: LessonMatchRequest,
    child: Child = Depends(get_current_child),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.find_lesson(
            runtime,
            catalog,
            child,
            subject=body.subject,
            query=body.query,
            lang=body.lang,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/study/explain", response_model=ExplainResponse)
async def explain_lesson(
    body: ExplainRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        lang = validate_language(body.lang)
        lesson = catalog.resolve(body.lessonId, subject=body.subject, grade=child.grade)
        if not lesson:
            raise ResourceNotFoundError("Lesson not found")
        key = (child.id, lesson.id, lang)
        saved = db.get(LessonExplanation, key)
        if saved:
            return ExplainResponse(title=saved.title, sections=saved.sections)
        response = await study_service.explain_lesson(
            runtime,
            catalog,
            child,
            lesson_id=lesson.id,
            subject=body.subject,
            lang=lang,
        )
        db.add(LessonExplanation(child_id=child.id, lesson_id=lesson.id, language=lang,
                                 title=response.title, sections=[section.model_dump() for section in response.sections]))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            saved = db.get(LessonExplanation, key)
            if saved is None:
                raise
            return ExplainResponse(title=saved.title, sections=saved.sections)
        return response
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/study/exercises", response_model=ExercisesResponse)
async def get_exercises(
    body: ExercisesRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        if not catalog.resolve(body.lessonId, subject=body.subject, grade=child.grade):
            raise ResourceNotFoundError("Lesson not found")
        return await study_service.generate_exercises(
            runtime,
            catalog,
            db,
            child,
            lesson_id=body.lessonId,
            subject=body.subject,
            lang=body.lang,
            count=body.count,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/lessons/{lesson_id}", response_model=LessonContentResponse)
async def get_lesson(
    lesson_id: str,
    lang: str = Query(default="ar"),
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        return await study_service.get_lesson_content(
            runtime,
            catalog,
            db,
            child,
            lesson_id=lesson_id,
            lang=lang,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/exercises/{question_id}/check", response_model=CheckAnswerResponse)
async def check_answer(
    question_id: str,
    body: CheckAnswerRequest,
    child: Child = Depends(get_current_child),
    db: Session = Depends(get_db),
    runtime: AIRuntime = Depends(get_ai_runtime),
    catalog: CurriculumCatalog = Depends(get_curriculum_catalog),
):
    try:
        result = await study_service.check_answer(
            runtime,
            catalog,
            db,
            child,
            question_id=question_id,
            answer_id=body.answerId,
        )
        record_completion(db, child.id, f"exercise:{question_id}", body.activeSeconds, exercise=True)
        return result
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (InvalidSelectionError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
