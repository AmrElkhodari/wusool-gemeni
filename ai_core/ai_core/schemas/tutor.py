from pydantic import Field, model_validator

from .common import StrictModel, StudentContext, Subject
from .rag import RetrievedChunk


class TutorRequest(StrictModel):
    student: StudentContext
    subject: Subject
    lesson_title: str
    textbook_context: str | None = Field(default=None, min_length=10)
    use_rag: bool = True
    rag_top_k: int | None = Field(default=None, ge=1, le=20)
    student_message: str
    conversation_history: list[dict[str, str]] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ensure_context_or_rag(self):
        if not self.textbook_context and not self.use_rag:
            raise ValueError("Provide textbook_context or enable use_rag=True.")
        return self


class TutorResponse(StrictModel):
    message: str
    intent: str
    ask_question: bool = False
    next_step: str
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)
