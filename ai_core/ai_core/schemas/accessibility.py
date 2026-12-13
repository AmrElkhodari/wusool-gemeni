from pydantic import Field

from .common import StrictModel, StudentContext


class AccessibilityRequest(StrictModel):
    student: StudentContext
    content: str = Field(min_length=1)
    content_type: str = "lesson_explanation"


class AccessibilityResponse(StrictModel):
    adapted_content: str
    changes_made: list[str] = Field(default_factory=list)
