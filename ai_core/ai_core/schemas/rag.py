from typing import Literal

from pydantic import Field

from .common import Language, StrictModel, Subject


class RAGSearchRequest(StrictModel):
    query: str = Field(min_length=1)
    subject: Subject | None = None
    grade: Literal[4, 5] | None = None
    language: Language | None = None
    lesson_title: str | None = None
    unit_title: str | None = None
    top_k: int = Field(default=4, ge=1, le=20)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)


class RetrievedChunk(StrictModel):
    chunk_id: str
    content: str
    book_id: str
    subject: str | None = None
    grade: int | None = None
    language: str | None = None
    unit_title: str | None = None
    lesson_title: str | None = None
    printed_page_number: str | None = None
    score: float = 0.0


class RAGSearchResponse(StrictModel):
    query: str
    backend: str
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    context_text: str = ""
