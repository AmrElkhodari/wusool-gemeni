from typing import Literal

from pydantic import Field, model_validator

from .common import StrictModel, Subject
from .rag import RetrievedChunk


class Participant(StrictModel):
    participant_id: str
    display_name: str
    opted_in_to_explain: bool = False
    demonstrated_topic_strength: bool = False


class GroupModerationRequest(StrictModel):
    subject: Subject
    grade: Literal[4, 5] | None = None
    lesson_title: str
    textbook_context: str | None = Field(default=None, min_length=10)
    use_rag: bool = True
    rag_top_k: int | None = Field(default=None, ge=1, le=20)
    participants: list[Participant] = Field(min_length=2, max_length=8)
    current_question: str
    latest_speaker_id: str
    latest_student_answer: str
    language: Literal["ar", "en"] = "ar"
    conversation_history: list[dict[str, str]] = Field(default_factory=list)
    conversation_practice: bool = False

    @model_validator(mode="after")
    def _ensure_context_or_rag(self):
        if not self.textbook_context and not self.use_rag and not self.conversation_practice:
            raise ValueError("Provide textbook_context or enable use_rag=True.")
        return self


class GroupModerationResponse(StrictModel):
    moderator_message: str
    action: Literal["acknowledge", "invite_peer", "explain", "ask_followup", "redirect", "end_turn"]
    invited_participant_id: str | None = None
    reason: str
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)
