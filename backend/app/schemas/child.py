from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

from backend.app.schemas._validators import clean_username, coerce_accessibility
from backend.app.schemas.common import AccessibilitySettings


class AddChildRequest(BaseModel):
    name: str = Field(..., min_length=1)
    username: str = Field(..., min_length=3, max_length=20, pattern=r"^[a-z0-9_]+$")
    grade: int
    lang: Literal["ar", "en"] = "ar"
    accessibility: AccessibilitySettings = Field(default_factory=AccessibilitySettings)
    parentPassword: str

    @field_validator("username", mode="before")
    @classmethod
    def _normalize_username(cls, v):
        return clean_username(v)

    @field_validator("accessibility", mode="before")
    @classmethod
    def _normalize_accessibility(cls, v):
        return coerce_accessibility(v)


class AddChildResponse(BaseModel):
    id: int
    name: str
    username: str
    grade: int
    lang: str
    accessibility: AccessibilitySettings


class UpdateSettingsRequest(BaseModel):
    dyslexiaFont: Optional[bool] = None
    highContrast: Optional[bool] = None
    readAloud: Optional[bool] = None
    lang: Literal["ar", "en"] | None = None


class UpdateSettingsResponse(BaseModel):
    dyslexiaFont: bool
    highContrast: bool
    readAloud: bool
    lang: str
