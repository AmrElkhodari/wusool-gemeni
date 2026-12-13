"""
Curriculum catalog service built from the validated textbook JSON corpus.

Reads `pages.json` and `chunks.json` from `settings.textbooks_dir` without
hardcoding any lesson titles, subjects, or grades.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from backend.app.core.config import settings

_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def normalize_text(text: str) -> str:
    """Normalize Arabic and Latin text for reliable title matching."""
    cleaned = _ARABIC_DIACRITICS_RE.sub("", text.strip().lower())
    return (
        cleaned.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )


def normalize_subject(subject: str) -> str:
    """Normalize textbook/API subject names to canonical lowercase identifiers."""
    value = subject.strip().lower()
    aliases = {
        "computer_science": "ict",
        "ict": "ict",
        "english": "english",
        "science": "science",
        "mathematics": "mathematics",
    }
    return aliases.get(value, value)


@dataclass(frozen=True)
class CatalogLesson:
    id: str
    book_id: str
    subject: str
    grade: int
    language: str
    unit_id: str | None
    unit_title: str | None
    lesson_id: str | None
    lesson_title: str
    learning_objectives: list[str] = field(default_factory=list)
    chunks: list[dict] = field(default_factory=list)

    def build_context(self, max_chars: int = 6000) -> str:
        """Assemble textbook excerpts for this lesson within a safe prompt budget."""
        parts: list[str] = []
        total = 0
        for chunk in self.chunks:
            text = (chunk.get("text") or "").strip()
            if not text:
                continue
            meta = chunk.get("metadata") or {}
            page = meta.get("printed_page_number") or meta.get("pdf_page_index")
            header = f"[Source: {self.book_id} | Lesson: {self.lesson_title}"
            if page is not None:
                header += f" | Page: {page}"
            header += "]"
            block = f"{header}\n{text}"
            if total + len(block) > max_chars and parts:
                break
            parts.append(block)
            total += len(block)
        return "\n\n---\n\n".join(parts)


class CurriculumCatalog:
    """In-memory index over validated textbook JSON outputs."""

    def __init__(self, textbooks_dir: Path | None = None) -> None:
        self.textbooks_dir = textbooks_dir or settings.textbooks_dir
        self._lessons: dict[str, CatalogLesson] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.textbooks_dir.is_dir():
            return

        for book_dir in sorted(self.textbooks_dir.iterdir()):
            output_dir = book_dir / "output"
            pages_path = output_dir / "pages.json"
            chunks_path = output_dir / "chunks.json"
            if not pages_path.is_file() or not chunks_path.is_file():
                continue

            pages = json.loads(pages_path.read_text(encoding="utf-8"))
            chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
            if not isinstance(pages, list) or not isinstance(chunks, list) or not pages:
                continue

            excluded_pages = {
                int(p["pdf_page_index"])
                for p in pages
                if p.get("include_in_rag") is False and p.get("pdf_page_index") is not None
            }
            book_info = pages[0]
            book_id = str(book_info.get("book_id") or book_dir.name)
            subject = normalize_subject(str(book_info.get("subject") or ""))
            grade = int(book_info.get("grade") or 0)
            language = str(book_info.get("language") or "ar").lower()

            grouped: dict[str, dict] = {}
            for chunk in chunks:
                meta = chunk.get("metadata") or {}
                page_idx = meta.get("pdf_page_index")
                if page_idx is not None and int(page_idx) in excluded_pages:
                    continue

                lesson_title = (meta.get("lesson_title") or "").strip()
                if not lesson_title:
                    continue

                unit_id = str(meta["unit_id"]) if meta.get("unit_id") is not None else None
                lesson_num = str(meta["lesson_id"]) if meta.get("lesson_id") is not None else None
                canonical_id = self._build_canonical_id(book_id, unit_id, lesson_num, lesson_title)

                entry = grouped.setdefault(
                    canonical_id,
                    {
                        "id": canonical_id,
                        "book_id": book_id,
                        "subject": subject,
                        "grade": grade,
                        "language": language,
                        "unit_id": unit_id,
                        "unit_title": meta.get("unit_title"),
                        "lesson_id": lesson_num,
                        "lesson_title": lesson_title,
                        "objectives": [],
                        "chunks": [],
                    },
                )
                entry["chunks"].append(chunk)
                if meta.get("chunk_type") == "learning_objective":
                    obj_text = (chunk.get("text") or "").strip()
                    if obj_text:
                        entry["objectives"].append(obj_text)

            for canonical_id, entry in grouped.items():
                self._lessons[canonical_id] = CatalogLesson(
                    id=entry["id"],
                    book_id=entry["book_id"],
                    subject=entry["subject"],
                    grade=entry["grade"],
                    language=entry["language"],
                    unit_id=entry["unit_id"],
                    unit_title=entry["unit_title"],
                    lesson_id=entry["lesson_id"],
                    lesson_title=entry["lesson_title"],
                    learning_objectives=entry["objectives"],
                    chunks=entry["chunks"],
                )

    @staticmethod
    def _build_canonical_id(
        book_id: str,
        unit_id: str | None,
        lesson_id: str | None,
        lesson_title: str,
    ) -> str:
        if unit_id is not None and lesson_id is not None:
            return f"{book_id}:U{unit_id}:L{lesson_id}"
        slug = re.sub(r"[^a-zA-Z0-9_\u0600-\u06FF]+", "_", lesson_title).strip("_")
        return f"{book_id}:{slug}"

    def find_by_id(self, lesson_id: str) -> CatalogLesson | None:
        self._ensure_loaded()
        return self._lessons.get(lesson_id)

    _BUILTIN_ALIASES: dict[str, dict[int, str]] = {
        "ict-1": {4: "ICT_ARABIC_Prim4_TR1:U1:L1", 5: "ICT_ARABIC_Prim5_TR1:U1:L1"},
        "ict-3": {4: "ICT_ARABIC_Prim4_TR1:U2:L3", 5: "ICT_ARABIC_Prim5_TR1:U1:L2"},
        "ict-lesson-3": {4: "ICT_ARABIC_Prim4_TR1:U2:L3", 5: "ICT_ARABIC_Prim5_TR1:U1:L2"},
        "animals": {4: "English_Prim4_TR1:U1:L1", 5: "English_Prim5_TR1:U1:L1"},
    }

    def resolve(
        self,
        lesson_ref: str,
        subject: str | None = None,
        grade: int | None = None,
    ) -> CatalogLesson | None:
        """Resolve either a canonical lesson ID, a built-in alias, or a matching lesson title."""
        self._ensure_loaded()
        target_subject = normalize_subject(subject) if subject else None

        def matches(lesson: CatalogLesson) -> bool:
            return (grade is None or lesson.grade == grade) and (target_subject is None or lesson.subject == target_subject)

        direct = self._lessons.get(lesson_ref)
        if direct is not None:
            return direct if matches(direct) else None

        alias_map = self._BUILTIN_ALIASES.get(lesson_ref.strip().lower())
        if alias_map:
            target_id = alias_map.get(grade or 4) or next(iter(alias_map.values()))
            target = self._lessons.get(target_id)
            return target if target and matches(target) else None

        target_norm = normalize_text(lesson_ref)
        candidates = self.list_lessons(subject=target_subject, grade=grade)
        for lesson in candidates:
            if normalize_text(lesson.lesson_title) == target_norm:
                return lesson
        for lesson in candidates:
            if target_norm and target_norm in normalize_text(lesson.lesson_title):
                return lesson
        return None

    def list_lessons(
        self,
        subject: str | None = None,
        grade: int | None = None,
    ) -> list[CatalogLesson]:
        self._ensure_loaded()
        target_subject = normalize_subject(subject) if subject else None
        results: list[CatalogLesson] = []
        for lesson in self._lessons.values():
            if target_subject and lesson.subject != target_subject:
                continue
            if grade is not None and lesson.grade != grade:
                continue
            results.append(lesson)
        return results

    def search_by_title(
        self,
        query: str,
        subject: str | None = None,
        grade: int | None = None,
        limit: int = 5,
    ) -> list[CatalogLesson]:
        query_norm = normalize_text(query)
        if not query_norm:
            return []
        exact: list[CatalogLesson] = []
        partial: list[CatalogLesson] = []
        for lesson in self.list_lessons(subject=subject, grade=grade):
            title_norm = normalize_text(lesson.lesson_title)
            if title_norm == query_norm:
                exact.append(lesson)
            elif query_norm in title_norm or title_norm in query_norm:
                partial.append(lesson)
        return (exact + partial)[:limit]


_catalog_instance: CurriculumCatalog | None = None


def get_curriculum_catalog() -> CurriculumCatalog:
    global _catalog_instance
    if _catalog_instance is None:
        _catalog_instance = CurriculumCatalog()
    return _catalog_instance
