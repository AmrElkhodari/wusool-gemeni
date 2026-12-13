from __future__ import annotations
from pydantic import BaseModel, Field


class ProgressResponse(BaseModel):
    activities: list[str]
    lessons: int
    exercises: int
    hours: float
    streak: int
    badges: list[str]


class RecordActivityRequest(BaseModel):
    activityId: str = Field(min_length=1, max_length=255)
    activeSeconds: int = Field(default=0, ge=0, le=3600)
