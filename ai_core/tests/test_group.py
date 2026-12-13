import pytest

from ai_core.engines.group_engine import GroupEngine
from ai_core.schemas.group import GroupModerationRequest
from tests.fakes import FakeLLM


@pytest.mark.asyncio
async def test_group_engine_rejects_non_opted_in_peer():
    fake = FakeLLM({
        "moderator_message": "I will explain that step.",
        "action": "explain",
        "invited_participant_id": "student-b",
        "reason": "The peer can help."
    })
    engine = GroupEngine(fake)
    request = GroupModerationRequest(
        subject="mathematics", lesson_title="Fractions",
        textbook_context="A fraction represents part of a whole.",
        participants=[
            {"participant_id": "student-a", "display_name": "A"},
            {"participant_id": "student-b", "display_name": "B",
             "opted_in_to_explain": False, "demonstrated_topic_strength": True}
        ],
        current_question="What is one half?",
        latest_speaker_id="student-a",
        latest_student_answer="one third",
        language="en"
    )
    result = await engine.moderate(request)
    assert result.invited_participant_id is None
    assert result.action == "explain"
