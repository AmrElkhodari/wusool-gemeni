"""
API errors carrying a machine-readable `code` alongside `detail`.

The frontend reads `err.data.code` (e.g. "email_taken", "invalid_credentials"),
so these errors serialize as:
    {"code": "email_taken", "detail": "Email already registered"}
"""
from __future__ import annotations

from typing import Optional


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, detail: Optional[str] = None) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.detail = detail or code
