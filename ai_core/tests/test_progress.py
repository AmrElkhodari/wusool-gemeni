from ai_core.engines.progress_engine import ProgressEngine
from ai_core.schemas.progress import ProgressRecord


def test_progress_summary():
    engine = ProgressEngine()
    result = engine.summarize([
        ProgressRecord(lesson_title="Addition", attempts=1, correct_answers=8,
                       total_questions=10, topics_to_review=["Carrying"])
    ], "en")
    assert "8 out of 10" in result.summary
    assert result.practice_recommendations == ["Review: Carrying"]
