from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.schemas._validators import clean_email, clean_username, coerce_accessibility
from backend.app.schemas.common import AccessibilitySettings


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

class ParentRegisterInput(BaseModel):
    name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=5)
    password: str = Field(..., min_length=8)

    @field_validator("email", mode="before")
    @classmethod
    def _normalize_email(cls, v):
        return clean_email(v)


class ChildRegisterInput(BaseModel):
    name: str = Field(..., min_length=1)
    username: str = Field(..., min_length=3, max_length=20, pattern=r"^[a-z0-9_]+$")
    grade: int
    lang: Literal["ar", "en"] = "ar"
    accessibility: AccessibilitySettings = Field(default_factory=AccessibilitySettings)

    @field_validator("username", mode="before")
    @classmethod
    def _normalize_username(cls, v):
        return clean_username(v)

    @field_validator("accessibility", mode="before")
    @classmethod
    def _normalize_accessibility(cls, v):
        return coerce_accessibility(v)


class RegisterRequest(BaseModel):
    """
    Accepts both the frontend flat payload:
        { parentName, email, password, childName, username, grade, accessibility }
    and the nested payload:
        { parent: { name, email, password }, child: { name, username, grade, ... } }
    """
    parent: ParentRegisterInput
    child: ChildRegisterInput

    @model_validator(mode="before")
    @classmethod
    def _accept_flat_body(cls, data):
        if isinstance(data, dict) and "parent" not in data and "child" not in data:
            return {
                "parent": {
                    "name": data.get("parentName"),
                    "email": data.get("email"),
                    "password": data.get("password"),
                },
                "child": {
                    "name": data.get("childName"),
                    "username": data.get("username"),
                    "grade": data.get("grade"),
                    "lang": data.get("lang") or "ar",
                    "accessibility": data.get("accessibility") or {},
                },
            }
        return data


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    """Accepts `{ identifier, password }` (email or username) as well as `{ email, password }`."""
    identifier: Optional[str] = None
    email: Optional[str] = None
    password: str

    @model_validator(mode="after")
    def _need_identifier(self):
        if not (self.identifier or self.email or "").strip():
            raise ValueError("identifier (email or username) is required")
        return self


# ---------------------------------------------------------------------------
# Child select / switch
# ---------------------------------------------------------------------------

class SelectChildRequest(BaseModel):
    parentPassword: str = Field(min_length=1)


class ParentSettingsRequest(SelectChildRequest):
    name: str = Field(min_length=1, max_length=255, pattern=r"\S")


# ---------------------------------------------------------------------------
# Shared output shapes
# ---------------------------------------------------------------------------

class ParentOut(BaseModel):
    id: int
    name: str
    email: str
    role: str = "parent"


class ParentRef(BaseModel):
    name: str
    email: str


class UserOut(BaseModel):
    """User object returned on auth/me matching the frontend profile shape."""
    id: int
    name: str
    username: str
    grade: int
    role: str = "child"
    lang: str
    accessibility: Optional[str] = None
    settings: AccessibilitySettings
    parent: ParentRef


class ChildOut(BaseModel):
    id: int
    name: str
    username: str
    grade: int
    role: str = "child"
    lang: str
    accessibility: AccessibilitySettings


class ChildSummary(BaseModel):
    """Lightweight child info used in login response list."""
    id: int
    name: str
    username: str
    grade: int
    accessibility: AccessibilitySettings


# ---------------------------------------------------------------------------
# Response bodies
# ---------------------------------------------------------------------------

class RegisterResponse(BaseModel):
    token: str
    user: UserOut
    parentToken: str
    childToken: str
    parent: ParentOut
    child: ChildOut


class LoginResponse(BaseModel):
    token: str
    user: UserOut
    parentToken: str
    parent: ParentOut
    children: list[ChildSummary]


class SelectChildResponse(BaseModel):
    token: str
    user: UserOut


class UsernameCheckResponse(BaseModel):
    available: bool
