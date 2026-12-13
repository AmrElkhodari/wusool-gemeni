import json

import httpx
import pytest

from ai_core.engines.assessment_engine import AssessmentEngine
from ai_core.schemas.assessment import EvaluateAnswerRequest, QuizGenerateRequest
from ai_core.schemas.common import StudentContext
from ai_core.services.llm_service import GeminiService
from tests.fakes import FakeLLM


@pytest.mark.asyncio
async def test_low_speech_confidence_requests_clarification():
    engine = AssessmentEngine(FakeLLM({}))
    request = EvaluateAnswerRequest(
        student=StudentContext(grade=4, language="en"),
        subject="mathematics", lesson_title="Addition",
        question="What is 2 + 2?", expected_answer="4", student_answer="9",
        textbook_context="Addition combines two or more quantities.",
        speech_confidence=0.3,
    )
    result = await engine.evaluate(request)
    assert result.needs_clarification is True
    assert result.recommended_action == "clarify"


@pytest.mark.asyncio
async def test_numeric_math_answer_checked_deterministically():
    engine = AssessmentEngine(FakeLLM({}))
    request = EvaluateAnswerRequest(
        student=StudentContext(grade=4, language="en"),
        subject="mathematics", lesson_title="Addition",
        question="What is 2 + 2?", expected_answer="4", student_answer="4",
        textbook_context="Addition combines two or more quantities.",
    )
    result = await engine.evaluate(request)
    assert result.is_correct is True
    assert result.score == 1


@pytest.mark.asyncio
async def test_large_quiz_gets_more_than_the_default_output_budget(monkeypatch):
    questions = [
        {
            "question_id": f"q{i}",
            "question": f"What is {i} plus one?",
            "question_type": "short_answer",
            "expected_answer": str(i + 1),
            "explanation": "Count one more.",
        }
        for i in range(1, 16)
    ]

    def respond(request):
        payload = json.loads(request.content)
        assert payload["generationConfig"]["maxOutputTokens"] > 1200
        quiz = json.dumps({"title": "Addition", "instructions": "Add one.", "questions": questions})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": quiz}]}}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **_: client)
    engine = AssessmentEngine(GeminiService(api_key="test-key", max_tokens=1200))
    result = await engine.generate_quiz(QuizGenerateRequest(
        student=StudentContext(grade=4, language="en"),
        subject="mathematics",
        lesson_title="Addition",
        textbook_context="Addition combines two or more quantities.",
        number_of_questions=15,
    ))
    assert len(result.questions) == 15
