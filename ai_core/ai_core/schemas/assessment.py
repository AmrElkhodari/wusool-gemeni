from typing import Literal

from pydantic import Field, model_validator

from .common import StrictModel, StudentContext, Subject
from .rag import RetrievedChunk

QuestionType = Literal["multiple_choice", "short_answer", "true_false"]


class QuizGenerateRequest(StrictModel):
    student: StudentContext
    subject: Subject
    lesson_title: str
    textbook_context: str | None = Field(default=None, min_length=10)
    use_rag: bool = True
    rag_top_k: int | None = Field(default=None, ge=1, le=20)
    number_of_questions: int = Field(default=5, ge=1, le=15)
    difficulty: Literal["easy", "medium", "mixed"] = "mixed"
    previous_explanation: str | None = None

    @model_validator(mode="after")
    def _ensure_context_or_rag(self):
        if not self.textbook_context and not self.use_rag:
            raise ValueError("Provide textbook_context or enable use_rag=True.")
        return self


class QuizQuestion(StrictModel):
    question_id: str
    question: str
    question_type: QuestionType
    choices: list[str] = Field(default_factory=list)
    expected_answer: str
    explanation: str
    points: int = Field(default=1, ge=1, le=5)


class QuizResponse(StrictModel):
    title: str
    instructions: str
    questions: list[QuizQuestion]
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)


class EvaluateAnswerRequest(StrictModel):
    student: StudentContext
    subject: Subject
    lesson_title: str
    question: str
    expected_answer: str
    student_answer: str
    textbook_context: str | None = Field(default=None, min_length=10)
    use_rag: bool = True
    rag_top_k: int | None = Field(default=None, ge=1, le=20)
    question_type: QuestionType = "short_answer"
    choices: list[str] = Field(default_factory=list)
    points: int = Field(default=1, ge=1, le=5)
    speech_confidence: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def _ensure_context_or_rag(self):
        if not self.textbook_context and not self.use_rag:
            raise ValueError("Provide textbook_context or enable use_rag=True.")
        return self


class EvaluationResponse(StrictModel):
    is_correct: bool
    score: float = Field(ge=0, le=1)
    understanding_level: Literal["excellent", "good", "partial", "needs_support", "unclear"]
    identified_mistake: str | None = None
    explanation: str
    hint: str | None = None
    recommended_action: Literal["continue", "retry", "clarify", "review_lesson"]
    needs_clarification: bool = False
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)
