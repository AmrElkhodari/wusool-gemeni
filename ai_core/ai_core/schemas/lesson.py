from pydantic import Field, model_validator

from .common import StrictModel, StudentContext, Subject
from .rag import RetrievedChunk


class LessonRequest(StrictModel):
    student: StudentContext
    subject: Subject
    unit_title: str | None = None
    lesson_title: str
    textbook_context: str | None = Field(default=None, min_length=10)
    use_rag: bool = True
    rag_top_k: int | None = Field(default=None, ge=1, le=20)
    learning_objectives: list[str] = Field(default_factory=list)
    previous_interaction: str | None = None

    @model_validator(mode="after")
    def _ensure_context_or_rag(self):
        if not self.textbook_context and not self.use_rag:
            raise ValueError("Provide textbook_context or enable use_rag=True.")
        return self


class LessonResponse(StrictModel):
    title: str
    introduction: str
    explanation: str
    example: str
    check_question: str
    expected_concept: str
    source_note: str = "Based on the supplied textbook context."
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)
