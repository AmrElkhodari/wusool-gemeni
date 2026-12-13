"""Shared Pydantic field normalizers for auth and child schemas."""
from __future__ import annotations

from backend.app.core.accessibility import need_to_flags


def clean_username(value):
    """Strip leading `@`, trim whitespace, and lowercase."""
    if isinstance(value, str):
        return value.replace("@", "").strip().lower()
    return value


def clean_email(value):
    """Trim whitespace, lowercase, and validate basic email structure."""
    if isinstance(value, str):
        value = value.strip().lower()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("invalid email address")
    return value


def coerce_accessibility(value):
    """Accept either the frontend string ('dyslexia'|'blind'|'both') or a 3-flag object."""
    if isinstance(value, str):
        return need_to_flags(value)
    return value
