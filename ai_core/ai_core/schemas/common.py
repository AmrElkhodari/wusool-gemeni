from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["ar", "en"]
Subject = Literal["mathematics", "computer_science", "ict", "science", "english"]

SUBJECT_TO_DB_MAP: dict[str, str] = {
    "mathematics": "Mathematics",
    "computer_science": "ICT",
    "ict": "ICT",
    "science": "Science",
    "english": "English",
}


def normalize_db_subject(subject: str) -> str:
    """Map an API subject identifier to the textbook database subject name."""
    return SUBJECT_TO_DB_MAP.get(subject.strip().lower(), subject)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StudentContext(StrictModel):
    student_id: str | None = None
    grade: Literal[4, 5]
    language: Language = "ar"
    learning_preferences: list[str] = Field(default_factory=list)
    # Examples: "short_steps", "repeat_key_points", "describe_visuals"
    accessibility_needs: list[str] = Field(default_factory=list)
