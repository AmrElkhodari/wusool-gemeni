"""
Study-flow business logic backed by AI Core and the textbook curriculum catalog.

Separates orchestration, schema adaptation, and PostgreSQL persistence from the
thin FastAPI HTTP handlers in `backend/app/api/study.py`.
"""
from __future__ import annotations

import re
import uuid

from sqlalchemy.orm import Session

from ai_core.schemas.assessment import EvaluateAnswerRequest, QuizGenerateRequest, QuizQuestion
from ai_core.schemas.lesson import LessonRequest
from ai_core.schemas.rag import RAGSearchRequest
from backend.app.core.config import settings
from backend.app.db.models.child import Child
from backend.app.db.models.lesson import Lesson, LessonExplanation, Question, QuestionOption
from backend.app.schemas.study import (
    CheckAnswerResponse,
    ExercisesResponse,
    ExplainResponse,
    ExplainSection,
    LessonContentResponse,
    LessonMatchResponse,
    LessonRef,
    OptionOut,
    QuestionOut,
)
from backend.app.services.ai_runtime import (
    AIRuntime,
    LLMError,
    build_student_context,
    resolve_lesson_context,
    to_ai_subject,
    validate_language,
)
from backend.app.services.curriculum_catalog import (
    CatalogLesson,
    CurriculumCatalog,
    normalize_text,
)

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?؟])\s+|\n+")


class ResourceNotFoundError(LookupError):
    """Raised when a requested lesson or question does not exist."""


class InvalidSelectionError(ValueError):
    """Raised when an invalid answer option or input value is supplied."""


def _section_headings(lang: str) -> dict[str, str]:
    if lang == "ar":
        return {
            "introduction": "مقدمة",
            "explanation": "الشرح",
            "example": "مثال",
            "check_question": "تحقق من فهمك",
        }
    return {
        "introduction": "Introduction",
        "explanation": "Explanation",
        "example": "Example",
        "check_question": "Check Your Understanding",
    }


def _split_sentences(text: str) -> list[str]:
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text.strip()) if part.strip()]
    return parts or ([text.strip()] if text.strip() else [])


def _ensure_lesson_row(
    db: Session,
    lesson_id: str,
    title: str,
    subject: str,
    grade: int,
    unit_title: str | None,
    lang: str,
) -> Lesson:
    existing = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if existing:
        return existing
    row = Lesson(
        id=lesson_id,
        title=title,
        subject=subject,
        grade=grade,
        unit_title=unit_title,
        language=lang,
    )
    db.add(row)
    db.flush()
    return row


def _extract_choices(question: QuizQuestion, lang: str) -> list[str]:
    if question.choices:
        return [c.strip() for c in question.choices if c.strip()]
    if question.question_type == "true_false":
        return ["صح", "خطأ"] if lang == "ar" else ["True", "False"]
    return []


def _match_correct_option_id(
    options: list[tuple[str, str]],
    expected_answer: str,
) -> str | None:
    expected_norm = normalize_text(expected_answer)
    for opt_id, label in options:
        label_norm = normalize_text(label)
        if label_norm == expected_norm or opt_id.lower() == expected_norm:
            return opt_id
    for opt_id, label in options:
        label_norm = normalize_text(label)
        if expected_norm and (expected_norm in label_norm or label_norm in expected_norm):
            return opt_id
    return None


def _persist_quiz_questions(
    db: Session,
    *,
    lesson_id: str,
    lesson_title: str,
    unit_title: str | None,
    subject: str,
    grade: int,
    lang: str,
    questions: list[QuizQuestion],
) -> list[QuestionOut]:
    _ensure_lesson_row(db, lesson_id, lesson_title, subject, grade, unit_title, lang)

    output: list[QuestionOut] = []
    for item in questions:
        qid = f"q_{uuid.uuid4().hex[:12]}"
        raw_choices = _extract_choices(item, lang)
        indexed_options = [
            (chr(ord("a") + idx), label) for idx, label in enumerate(raw_choices)
        ]
        correct_opt_id = _match_correct_option_id(indexed_options, item.expected_answer)
        if correct_opt_id is None:
            indexed_options = []

        db.add(
            Question(
                id=qid,
                lesson_id=lesson_id,
                subject=subject,
                grade=grade,
                language=lang,
                lesson_title=lesson_title,
                text=item.question,
                question_type=item.question_type if indexed_options else "short_answer",
                expected_answer=item.expected_answer,
                correct_option_id=correct_opt_id,
                explanation=item.explanation,
                points=item.points,
            )
        )
        db.flush()

        for opt_id, label in indexed_options:
            db.add(QuestionOption(id=opt_id, question_id=qid, label=label))

        output.append(
            QuestionOut(
                id=qid,
                questionId=qid,
                question=item.question,
                options=[OptionOut(id=opt_id, label=label) for opt_id, label in indexed_options],
            )
        )

    db.commit()
    return output


def _questions_from_db(db: Session, lesson_id: str, lang: str, limit: int = 3) -> list[QuestionOut]:
    rows = (
        db.query(Question)
        .filter(Question.lesson_id == lesson_id, Question.language == lang)
        .order_by(Question.id)
        .limit(limit)
        .all()
    )
    results: list[QuestionOut] = []
    for row in rows:
        opts = (
            db.query(QuestionOption)
            .filter(QuestionOption.question_id == row.id)
            .order_by(QuestionOption.id)
            .all()
        )
        results.append(
            QuestionOut(
                id=row.id,
                questionId=row.id,
                question=row.text,
                options=[OptionOut(id=o.id, label=o.label) for o in opts],
            )
        )
    return results


async def find_lesson(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    child: Child,
    *,
    subject: str,
    query: str,
    lang: str,
) -> LessonMatchResponse:
    ai_subject = to_ai_subject(subject)
    validate_language(lang)

    # 1. Fast title / canonical-ID match in curriculum catalog
    title_matches = catalog.search_by_title(
        query, subject=ai_subject, grade=child.grade, limit=3
    )
    if title_matches and (
        normalize_text(title_matches[0].lesson_title) == normalize_text(query)
        or normalize_text(query) in normalize_text(title_matches[0].lesson_title)
    ):
        top = title_matches[0]
        return LessonMatchResponse(
            found=True,
            lesson=LessonRef(id=top.id, title=top.lesson_title),
        )

    # 2. Semantic / BM25 RAG retrieval across the textbook chunks
    rag_resp = await runtime.rag.retrieve(
        RAGSearchRequest(
            query=query,
            subject=ai_subject,  # type: ignore[arg-type]
            grade=child.grade if child.grade in (4, 5) else None,
            language=None,
            top_k=max(settings.rag_top_k, 6),
            min_score=settings.rag_min_score,
        )
    )

    seen_ids: set[str] = set()
    scored_lessons: list[tuple[float, CatalogLesson]] = []
    for chunk in rag_resp.chunks:
        if not chunk.lesson_title:
            continue
        matched = catalog.resolve(
            chunk.lesson_title,
            subject=ai_subject,
            grade=child.grade,
        )
        if matched and matched.id not in seen_ids:
            seen_ids.add(matched.id)
            scored_lessons.append((chunk.score, matched))

    if scored_lessons and scored_lessons[0][0] >= settings.lesson_match_min_score:
        top_lesson = scored_lessons[0][1]
        return LessonMatchResponse(
            found=True,
            lesson=LessonRef(id=top_lesson.id, title=top_lesson.lesson_title),
        )

    # 3. Fallback suggestions
    suggestions = [
        LessonRef(id=lesson.id, title=lesson.lesson_title)
        for _score, lesson in scored_lessons[:3]
    ]
    if not suggestions:
        suggestions = [
            LessonRef(id=lesson.id, title=lesson.lesson_title)
            for lesson in catalog.list_lessons(subject=ai_subject, grade=child.grade)[:3]
        ]

    return LessonMatchResponse(found=False, suggestions=suggestions)


async def explain_lesson(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    child: Child,
    *,
    lesson_id: str,
    subject: str,
    lang: str,
) -> ExplainResponse:
    ai_subject = to_ai_subject(subject)
    student = build_student_context(child, lang)
    catalog_lesson = catalog.resolve(lesson_id, subject=ai_subject, grade=child.grade)

    lesson_title = catalog_lesson.lesson_title if catalog_lesson else lesson_id
    unit_title = catalog_lesson.unit_title if catalog_lesson else None
    objectives = catalog_lesson.learning_objectives if catalog_lesson else []

    context_text, _sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=lesson_title,
        subject=ai_subject,
        grade=child.grade,
        lesson_title=lesson_title,
    )

    result = await runtime.lesson_engine.teach(
        LessonRequest(
            student=student,
            subject=ai_subject,  # type: ignore[arg-type]
            unit_title=unit_title,
            lesson_title=lesson_title,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            learning_objectives=objectives,
        )
    )

    headings = _section_headings(student.language)
    sections = [
        ExplainSection(heading=headings["introduction"], text=result.introduction),
        ExplainSection(heading=headings["explanation"], text=result.explanation),
        ExplainSection(heading=headings["example"], text=result.example),
    ]
    if result.check_question:
        sections.append(
            ExplainSection(heading=headings["check_question"], text=result.check_question)
        )
    return ExplainResponse(title=result.title, sections=sections)


async def generate_exercises(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    db: Session,
    child: Child,
    *,
    lesson_id: str,
    subject: str,
    lang: str,
    count: int,
) -> ExercisesResponse:
    ai_subject = to_ai_subject(subject)
    student = build_student_context(child, lang)
    catalog_lesson = catalog.resolve(lesson_id, subject=ai_subject, grade=child.grade)

    resolved_lesson_id = catalog_lesson.id if catalog_lesson else lesson_id
    lesson_title = catalog_lesson.lesson_title if catalog_lesson else lesson_id
    unit_title = catalog_lesson.unit_title if catalog_lesson else None

    context_text, _sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=lesson_title,
        subject=ai_subject,
        grade=child.grade,
        lesson_title=lesson_title,
    )

    saved = db.get(LessonExplanation, (child.id, resolved_lesson_id, student.language))
    previous_explanation = "\n".join(section["text"] for section in saved.sections)[:5000] if saved else None
    quiz = await runtime.assessment_engine.generate_quiz(
        QuizGenerateRequest(
            student=student,
            subject=ai_subject,  # type: ignore[arg-type]
            lesson_title=lesson_title,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            number_of_questions=count,
            previous_explanation=previous_explanation,
        )
    )
    if not quiz.questions:
        raise LLMError("The model did not generate any exercises")

    questions = _persist_quiz_questions(
        db,
        lesson_id=resolved_lesson_id,
        lesson_title=lesson_title,
        unit_title=unit_title,
        subject=ai_subject,
        grade=child.grade,
        lang=student.language,
        questions=quiz.questions[:count],
    )
    return ExercisesResponse(questions=questions)


async def get_lesson_content(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    db: Session,
    child: Child,
    *,
    lesson_id: str,
    lang: str,
) -> LessonContentResponse:
    student = build_student_context(child, lang)
    catalog_lesson = catalog.resolve(lesson_id, grade=child.grade)
    db_lesson = db.query(Lesson).filter(Lesson.id == lesson_id, Lesson.grade == child.grade).first()

    if catalog_lesson is None and db_lesson is None:
        raise ResourceNotFoundError(f"Lesson '{lesson_id}' not found")

    resolved_id = catalog_lesson.id if catalog_lesson else db_lesson.id  # type: ignore[union-attr]
    lesson_title = (
        catalog_lesson.lesson_title if catalog_lesson else db_lesson.title  # type: ignore[union-attr]
    )
    subject = (
        catalog_lesson.subject if catalog_lesson else db_lesson.subject  # type: ignore[union-attr]
    )
    unit_title = (
        catalog_lesson.unit_title if catalog_lesson else db_lesson.unit_title  # type: ignore[union-attr]
    )
    objectives = catalog_lesson.learning_objectives if catalog_lesson else []

    context_text, _sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=lesson_title,
        subject=subject,
        grade=child.grade,
        lesson_title=lesson_title,
    )

    taught = await runtime.lesson_engine.teach(
        LessonRequest(
            student=student,
            subject=to_ai_subject(subject),  # type: ignore[arg-type]
            unit_title=unit_title,
            lesson_title=lesson_title,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            learning_objectives=objectives,
        )
    )

    sentences = _split_sentences(f"{taught.introduction} {taught.explanation}")

    exercises = _questions_from_db(db, resolved_id, student.language, limit=3)
    if not exercises:
        generated = await generate_exercises(
            runtime,
            catalog,
            db,
            child,
            lesson_id=resolved_id,
            subject=subject,
            lang=student.language,
            count=3,
        )
        exercises = generated.questions

    return LessonContentResponse(
        id=resolved_id,
        title=taught.title,
        sentences=sentences,
        example=taught.example,
        exercises=exercises,
    )


async def check_answer(
    runtime: AIRuntime,
    catalog: CurriculumCatalog,
    db: Session,
    child: Child,
    *,
    question_id: str,
    answer_id: str,
) -> CheckAnswerResponse:
    question = db.query(Question).filter(Question.id == question_id).first()
    if not question or question.grade != child.grade:
        raise ResourceNotFoundError(f"Question '{question_id}' not found")

    options = (
        db.query(QuestionOption)
        .filter(QuestionOption.question_id == question.id)
        .order_by(QuestionOption.id)
        .all()
    )

    if options:
        selected = next((opt for opt in options if opt.id == answer_id), None)
        if selected is None:
            raise InvalidSelectionError(
                f"Option '{answer_id}' does not belong to question '{question_id}'"
            )
        student_answer = selected.label
        choice_labels = [opt.label for opt in options]
        if question.correct_option_id:
            correct = selected.id == question.correct_option_id
            prefix = ("إجابة صحيحة!" if correct else "إجابة غير صحيحة.") if question.language == "ar" else ("Correct!" if correct else "Not quite.")
            return CheckAnswerResponse(correct=correct, feedback=f"{prefix} {question.explanation or question.expected_answer}")
    else:
        student_answer = answer_id
        choice_labels = []

    student = build_student_context(child, question.language or child.lang)
    catalog_lesson = catalog.resolve(
        question.lesson_id,
        subject=question.subject,
        grade=question.grade,
    )
    context_text, _sources = await resolve_lesson_context(
        runtime=runtime,
        catalog_lesson=catalog_lesson,
        query=f"{question.lesson_title} {question.text}",
        subject=question.subject,
        grade=question.grade,
        lesson_title=question.lesson_title,
    )

    q_type = question.question_type
    if q_type not in ("multiple_choice", "short_answer", "true_false"):
        q_type = "multiple_choice" if choice_labels else "short_answer"

    eval_result = await runtime.assessment_engine.evaluate(
        EvaluateAnswerRequest(
            student=student,
            subject=to_ai_subject(question.subject),  # type: ignore[arg-type]
            lesson_title=question.lesson_title,
            question=question.text,
            expected_answer=question.expected_answer,
            student_answer=student_answer,
            textbook_context=context_text,
            use_rag=context_text is None,
            rag_top_k=settings.rag_top_k,
            question_type=q_type,  # type: ignore[arg-type]
            choices=choice_labels,
            points=question.points,
        )
    )

    feedback = runtime.feedback_engine.render(eval_result, student.language)
    return CheckAnswerResponse(correct=eval_result.is_correct, feedback=feedback)
