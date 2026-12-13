from pydantic import Field

from .common import StrictModel


class ProgressRecord(StrictModel):
    lesson_title: str
    attempts: int = Field(ge=0)
    correct_answers: int = Field(ge=0)
    total_questions: int = Field(ge=0)
    topics_to_review: list[str] = Field(default_factory=list)


class ProgressSummary(StrictModel):
    summary: str
    strengths: list[str] = Field(default_factory=list)
    practice_recommendations: list[str] = Field(default_factory=list)
    suggested_next_step: str
