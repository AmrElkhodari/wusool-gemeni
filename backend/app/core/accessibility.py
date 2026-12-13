"""
Mapping between the frontend's accessibility string and the 3 DB boolean flags.

Frontend (`wosol/src`): `"dyslexia" | "blind" | "both"`
Database (`children`):  `dyslexia_font`, `high_contrast`, `read_aloud`
"""
from __future__ import annotations

from typing import Optional

VALID_NEEDS = ("dyslexia", "blind", "both")


def need_to_flags(need: Optional[str]) -> dict[str, bool]:
    """Convert a frontend accessibility string into the 3-flag settings dict."""
    normalized = (need or "").strip().lower()
    if normalized not in VALID_NEEDS:
        raise ValueError(f"accessibility must be one of {', '.join(VALID_NEEDS)}")
    return {
        "dyslexiaFont": normalized in ("dyslexia", "both"),
        "readAloud": normalized in ("blind", "both"),
        "highContrast": False,
    }


def flags_to_need(dyslexia_font: bool, read_aloud: bool) -> Optional[str]:
    """Convert stored child flags back to the frontend string representation."""
    if dyslexia_font and read_aloud:
        return "both"
    if read_aloud:
        return "blind"
    if dyslexia_font:
        return "dyslexia"
    return None
