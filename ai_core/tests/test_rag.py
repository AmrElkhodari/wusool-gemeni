import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from ai_core import api
from ai_core.engines.assessment_engine import AssessmentEngine
from ai_core.engines.group_engine import GroupEngine
from ai_core.engines.lesson_engine import LessonEngine
from ai_core.engines.tutor_engine import TutorEngine
from ai_core.schemas.assessment import QuizGenerateRequest
from ai_core.schemas.common import StudentContext, normalize_db_subject
from ai_core.schemas.group import GroupModerationRequest
from ai_core.schemas.lesson import LessonRequest
from ai_core.schemas.rag import RAGSearchRequest, RetrievedChunk
from ai_core.schemas.tutor import TutorRequest
from ai_core.services.rag_service import (
    AutoRAGService,
    LocalJsonRAGService,
    RAGError,
)
from tests.fakes import FakeLLM, FakeRetriever


def _build_sample_corpus(tmp_path):
    ict_out = tmp_path / "ICT_ARABIC_Prim4_TR1" / "output"
    ict_out.mkdir(parents=True)
    (ict_out / "pages.json").write_text(
        json.dumps([
            {"pdf_page_index": 1, "include_in_rag": False},
            {"pdf_page_index": 6, "include_in_rag": True},
        ]),
        encoding="utf-8",
    )
    (ict_out / "chunks.json").write_text(
        json.dumps([
            {
                "chunk_id": "ict_toc_1",
                "text": "فهرس الكتاب التمهيدي",
                "metadata": {
                    "book_id": "ICT_ARABIC_Prim4_TR1",
                    "subject": "ICT",
                    "grade": 4,
                    "language": "ar",
                    "unit_title": "تمهيد",
                    "lesson_title": "فهرس",
                    "pdf_page_index": 1,
                    "printed_page_number": "1",
                },
            },
            {
                "chunk_id": "ict_p4_l1_c1",
                "text": "يستخدم عالم الآثار أدوات الاستكشاف مثل الرادار المخترق للأرض للكشف عن الأجسام المدفونة تحت سطح الأرض.",
                "metadata": {
                    "book_id": "ICT_ARABIC_Prim4_TR1",
                    "subject": "ICT",
                    "grade": 4,
                    "language": "ar",
                    "unit_title": "دور تكنولوجيا المعلومات",
                    "lesson_title": "أدوات الاستكشافات العلمية",
                    "pdf_page_index": 6,
                    "printed_page_number": "٦",
                },
            },
        ], ensure_ascii=False),
        encoding="utf-8",
    )

    eng_out = tmp_path / "English_Prim4_TR1" / "output"
    eng_out.mkdir(parents=True)
    (eng_out / "pages.json").write_text(
        json.dumps([{"pdf_page_index": 7, "include_in_rag": True}]),
        encoding="utf-8",
    )
    (eng_out / "chunks.json").write_text(
        json.dumps([
            {
                "chunk_id": "eng_p4_l1_c1",
                "text": "We have five senses: sight, hearing, smell, taste, and touch.",
                "metadata": {
                    "book_id": "English_Prim4_TR1",
                    "subject": "English",
                    "grade": 4,
                    "language": "en",
                    "unit_title": "The Five Senses",
                    "lesson_title": "Our Senses",
                    "pdf_page_index": 7,
                    "printed_page_number": "7",
                },
            }
        ]),
        encoding="utf-8",
    )


def test_subject_mapping_for_db():
    assert normalize_db_subject("computer_science") == "ICT"
    assert normalize_db_subject("ict") == "ICT"
    assert normalize_db_subject("science") == "Science"
    assert normalize_db_subject("english") == "English"


def test_request_requires_context_when_rag_disabled():
    with pytest.raises(ValidationError):
        TutorRequest(
            student=StudentContext(grade=4, language="ar"),
            subject="science",
            lesson_title="الكائنات الحية",
            student_message="اشرح لي الدرس",
            use_rag=False,
        )


@pytest.mark.asyncio
async def test_local_json_rag_filters_excluded_pages_and_maps_subjects(tmp_path):
    _build_sample_corpus(tmp_path)
    rag = LocalJsonRAGService(tmp_path)

    # Excluded page (pdf_page_index=1) must not be returned even if query matches it.
    toc_res = await rag.retrieve(
        RAGSearchRequest(query="فهرس الكتاب التمهيدي", subject="computer_science", grade=4)
    )
    assert toc_res.chunks == []

    # computer_science maps to ICT and finds the Arabic chunk.
    res = await rag.retrieve(
        RAGSearchRequest(
            query="الرادار المخترق للأرض",
            subject="computer_science",
            grade=4,
            lesson_title="أدوات الاستكشافات العلمية",
        )
    )
    assert res.backend == "local"
    assert len(res.chunks) == 1
    assert res.chunks[0].chunk_id == "ict_p4_l1_c1"
    assert "ICT_ARABIC_Prim4_TR1" in res.context_text


@pytest.mark.asyncio
async def test_auto_rag_falls_back_to_local_on_primary_error(tmp_path):
    _build_sample_corpus(tmp_path)

    class FailingPrimary:
        async def retrieve(self, request):
            raise RAGError("DB down")

    auto = AutoRAGService(primary=FailingPrimary(), fallback=LocalJsonRAGService(tmp_path))
    res = await auto.retrieve(RAGSearchRequest(query="five senses", subject="english", grade=4))
    assert res.backend == "local"
    assert len(res.chunks) == 1
    assert res.chunks[0].chunk_id == "eng_p4_l1_c1"


@pytest.mark.asyncio
async def test_engines_use_rag_when_textbook_context_omitted():
    chunk = RetrievedChunk(
        chunk_id="sci_p4_c1",
        content="النباتات تصنع غذاءها بنفسها باستخدام ضوء الشمس.",
        book_id="Science_ARABIC_Prim4_TR1",
        subject="Science",
        grade=4,
        language="ar",
        lesson_title="الكائنات الحية",
        printed_page_number="6",
        score=0.92,
    )
    retriever = FakeRetriever([chunk])

    tutor_llm = FakeLLM({
        "message": "النباتات تصنع غذاءها بضوء الشمس.",
        "intent": "explain",
        "ask_question": True,
        "next_step": "ask_check",
    })
    tutor = TutorEngine(tutor_llm, rag=retriever)
    tutor_res = await tutor.respond(
        TutorRequest(
            student=StudentContext(grade=4, language="ar"),
            subject="science",
            lesson_title="الكائنات الحية",
            student_message="كيف تصنع النباتات غذاءها؟",
        )
    )
    assert "النباتات تصنع غذاءها بنفسها" in tutor_llm.last_system
    assert len(tutor_res.retrieved_sources) == 1
    assert tutor_res.retrieved_sources[0].chunk_id == "sci_p4_c1"

    lesson_llm = FakeLLM({
        "title": "الكائنات الحية",
        "introduction": "أهلاً بك في درس اليوم.",
        "explanation": "النباتات تصنع غذاءها بنفسها.",
        "example": "مثل شجرة البرتقال في الحديقة.",
        "check_question": "ماذا يحتاج النبات لصنع غذائه؟",
        "expected_concept": "ضوء الشمس",
    })
    lesson = LessonEngine(lesson_llm, rag=retriever)
    lesson_res = await lesson.teach(
        LessonRequest(
            student=StudentContext(grade=4, language="ar"),
            subject="science",
            lesson_title="الكائنات الحية",
        )
    )
    assert "sci_p4_c1" in lesson_res.source_note
    assert len(lesson_res.retrieved_sources) == 1

    quiz_llm = FakeLLM({
        "title": "اختبار قصير",
        "instructions": "أجب عن السؤال.",
        "questions": [
            {
                "question_id": "q1",
                "question": "كيف يصنع النبات غذاءه؟",
                "question_type": "short_answer",
                "choices": [],
                "expected_answer": "باستخدام ضوء الشمس",
                "explanation": "النبات يعتمد على ضوء الشمس.",
                "points": 1,
            }
        ],
    })
    assess = AssessmentEngine(quiz_llm, rag=retriever)
    quiz_res = await assess.generate_quiz(
        QuizGenerateRequest(
            student=StudentContext(grade=4, language="ar"),
            subject="science",
            lesson_title="الكائنات الحية",
            number_of_questions=1,
        )
    )
    assert len(quiz_res.retrieved_sources) == 1

    group_llm = FakeLLM({
        "moderator_message": "أحسنت يا سارة، لنوضح الفكرة.",
        "action": "explain",
        "invited_participant_id": None,
        "reason": "Clarify concept from textbook.",
    })
    group = GroupEngine(group_llm, rag=retriever)
    group_res = await group.moderate(
        GroupModerationRequest(
            subject="science",
            grade=4,
            lesson_title="الكائنات الحية",
            participants=[
                {"participant_id": "s1", "display_name": "سارة"},
                {"participant_id": "s2", "display_name": "عمر"},
            ],
            current_question="كيف يصنع النبات غذاءه؟",
            latest_speaker_id="s1",
            latest_student_answer="لا أعرف",
            language="ar",
        )
    )
    assert len(group_res.retrieved_sources) == 1


def test_api_rag_search_and_tutor_endpoints(monkeypatch, tmp_path):
    _build_sample_corpus(tmp_path)
    local_rag = LocalJsonRAGService(tmp_path)
    fake_llm = FakeLLM({
        "message": "We have five senses such as sight and hearing.",
        "intent": "explain",
        "ask_question": False,
        "next_step": "continue",
    })
    monkeypatch.setattr(api, "rag_service", local_rag)
    monkeypatch.setattr(api, "tutor_engine", TutorEngine(fake_llm, rag=local_rag))

    client = TestClient(api.app)

    search_resp = client.post(
        "/ai/rag/search",
        json={"query": "five senses", "subject": "english", "grade": 4, "top_k": 2},
    )
    assert search_resp.status_code == 200
    body = search_resp.json()
    assert body["backend"] == "local"
    assert len(body["chunks"]) == 1
    assert body["chunks"][0]["chunk_id"] == "eng_p4_l1_c1"

    tutor_resp = client.post(
        "/ai/tutor/respond",
        json={
            "student": {"grade": 4, "language": "en"},
            "subject": "english",
            "lesson_title": "Our Senses",
            "student_message": "What are the five senses?",
        },
    )
    assert tutor_resp.status_code == 200
    tutor_body = tutor_resp.json()
    assert len(tutor_body["retrieved_sources"]) == 1
    assert tutor_body["retrieved_sources"][0]["chunk_id"] == "eng_p4_l1_c1"


def test_response_parser_normalizes_small_llm_variants():
    from ai_core.schemas.assessment import EvaluationResponse, QuizResponse
    from ai_core.schemas.group import GroupModerationResponse
    from ai_core.services.response_parser import validate_response

    quiz = validate_response(
        QuizResponse,
        {
            "title": "اختبار",
            "instructions": "أجب",
            "questions": [
                {
                    "question_id": 1,
                    "question": "سؤال؟",
                    "question_type": "إجابة قصيرة",
                    "choices": [],
                    "expected_answer": "جواب",
                    "explanation": "شرح",
                    "points": 1,
                }
            ],
        },
    )
    assert quiz.questions[0].question_id == "1"
    assert quiz.questions[0].question_type == "short_answer"

    ev = validate_response(
        EvaluationResponse,
        {
            "is_correct": True,
            "score": 1.0,
            "understanding_level": "ممتاز",
            "explanation": "صحيح",
            "recommended_action": "تابع الدرس",
        },
    )
    assert ev.recommended_action == "continue"
    assert ev.understanding_level == "excellent"

    grp = validate_response(
        GroupModerationResponse,
        {
            "moderator_message": "تفضل يا عمر",
            "action": "invite",
            "invited_participant_id": "s2",
            "reason": "Peer can explain",
        },
    )
    assert grp.action == "invite_peer"


@pytest.mark.asyncio
async def test_local_rag_arabic_stemming_and_lesson_boost(tmp_path):
    _build_sample_corpus(tmp_path)
    rag = LocalJsonRAGService(tmp_path)

    # Stemming: query without 'ال' ('رادار') matches 'الرادار' in text.
    stem_res = await rag.retrieve(
        RAGSearchRequest(query="رادار", subject="computer_science", grade=4)
    )
    assert len(stem_res.chunks) == 1
    assert stem_res.chunks[0].chunk_id == "ict_p4_l1_c1"

    # Generic conversational query still retrieves via lesson_title boost.
    lesson_res = await rag.retrieve(
        RAGSearchRequest(
            query="اشرح لي هذا",
            subject="computer_science",
            grade=4,
            lesson_title="أدوات الاستكشافات العلمية",
        )
    )
    assert len(lesson_res.chunks) == 1
    assert lesson_res.chunks[0].chunk_id == "ict_p4_l1_c1"


@pytest.mark.asyncio
async def test_arabic_student_gets_english_textbook_chunks(tmp_path):
    _build_sample_corpus(tmp_path)
    rag = LocalJsonRAGService(tmp_path)
    fake_llm = FakeLLM({
        "message": "الحواس الخمس هي البصر والسمع والشم والتذوق واللمس.",
        "intent": "explain",
        "ask_question": False,
        "next_step": "continue",
    })
    tutor = TutorEngine(fake_llm, rag=rag)
    res = await tutor.respond(
        TutorRequest(
            student=StudentContext(grade=4, language="ar"),
            subject="english",
            lesson_title="Our Senses",
            student_message="What are the five senses?",
        )
    )
    assert len(res.retrieved_sources) == 1
    assert res.retrieved_sources[0].chunk_id == "eng_p4_l1_c1"


@pytest.mark.asyncio
async def test_gemini_service_parses_fenced_json_and_requires_key(monkeypatch):
    import httpx

    from ai_core.services.llm_service import GeminiService, LLMError

    svc_no_key = GeminiService(api_key="")
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        await svc_no_key.generate_json("sys", "prompt")

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": '```json\n{"message": "ok", "intent": "explain", "ask_question": false, "next_step": "continue"}\n```'}
                            ]
                        }
                    }
                ]
            }

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            assert headers["x-goog-api-key"] == "test-key"
            assert json["generationConfig"]["responseMimeType"] == "application/json"
            assert json["generationConfig"]["responseJsonSchema"]["properties"]["ask_question"]["type"] == "boolean"
            assert json["contents"] == [
                {"role": "user", "parts": [{"text": "I named my robot Pebble."}]},
                {"role": "model", "parts": [{"text": "I will remember that."}]},
                {"role": "user", "parts": [{"text": "What did I name it?"}]},
            ]
            return FakeResp()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    svc = GeminiService(api_key="test-key", model="gemini-2.5-flash")
    from ai_core.schemas.tutor import TutorResponse
    from ai_core.services.response_parser import generate_response

    out = await generate_response(svc, TutorResponse, "sys", "What did I name it?", history=[
        {"role": "user", "content": "I named my robot Pebble."},
        {"role": "assistant", "content": "I will remember that."},
    ])
    assert out.message == "ok"


def test_tutor_keeps_a_follow_up_returned_in_the_boolean_field():
    from ai_core.schemas.tutor import TutorResponse
    from ai_core.services.response_parser import validate_response

    reply = validate_response(TutorResponse, {
        "message": "A rabbit is a mammal.",
        "intent": "explain",
        "ask_question": "What other mammals do you know?",
        "next_step": "check_understanding",
    })
    assert reply.ask_question is True
    assert reply.message.endswith("What other mammals do you know?")

