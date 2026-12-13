import asyncio
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Protocol

from ai_core.config import settings
from ai_core.schemas.common import normalize_db_subject
from ai_core.schemas.rag import RAGSearchRequest, RAGSearchResponse, RetrievedChunk


class RAGError(RuntimeError):
    pass


class RAGRetriever(Protocol):
    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse: ...


def format_chunks_as_context(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved curriculum chunks into a single cited context block."""
    if not chunks:
        return ""
    blocks: list[str] = []
    for chunk in chunks:
        meta_parts = [f"Source: {chunk.book_id}"]
        if chunk.lesson_title:
            meta_parts.append(f"Lesson: {chunk.lesson_title}")
        elif chunk.unit_title:
            meta_parts.append(f"Unit: {chunk.unit_title}")
        if chunk.printed_page_number:
            meta_parts.append(f"Page: {chunk.printed_page_number}")
        header = "[" + " | ".join(meta_parts) + "]"
        blocks.append(f"{header}\n{chunk.content.strip()}")
    return "\n\n---\n\n".join(blocks)


_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_TOKEN_RE = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)


def _normalize_text(text: str) -> str:
    text = _ARABIC_DIACRITICS_RE.sub("", text.lower())
    text = (
        text.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )
    return text


def _arabic_stem(token: str) -> str | None:
    for prefix in ("وال", "بال", "كال", "فال", "لل", "ال"):
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            return token[len(prefix) :]
    return None


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for tok in _TOKEN_RE.findall(_normalize_text(text)):
        if len(tok) <= 1:
            continue
        tokens.append(tok)
        stem = _arabic_stem(tok)
        if stem:
            tokens.append(stem)
    return tokens


class NullRAGService:
    """No-op retriever used when RAG is disabled or unconfigured."""

    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse:
        return RAGSearchResponse(
            query=request.query,
            backend="none",
            chunks=[],
            context_text="",
        )


class LocalJsonRAGService:
    """In-memory BM25-style retriever over exported Wusool textbook JSON files."""

    def __init__(self, textbooks_dir: str | Path):
        self.textbooks_dir = Path(textbooks_dir)
        self._records: list[dict] = []
        self._df: Counter[str] = Counter()
        self._avg_len: float = 1.0
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not self.textbooks_dir.exists():
            raise RAGError(f"Textbooks directory does not exist: {self.textbooks_dir}")

        records: list[dict] = []
        df: Counter[str] = Counter()
        total_len = 0

        for book_dir in sorted(self.textbooks_dir.iterdir()):
            if not book_dir.is_dir():
                continue
            chunks_path = book_dir / "output" / "chunks.json"
            if not chunks_path.exists():
                continue

            excluded_pages: set[int] = set()
            pages_path = book_dir / "output" / "pages.json"
            if pages_path.exists():
                pages = json.loads(pages_path.read_text(encoding="utf-8"))
                for page in pages:
                    if page.get("include_in_rag") is False and page.get("pdf_page_index") is not None:
                        excluded_pages.add(int(page["pdf_page_index"]))

            chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
            for item in chunks:
                meta = item.get("metadata") or {}
                page_idx = meta.get("pdf_page_index")
                if page_idx is not None and int(page_idx) in excluded_pages:
                    continue
                content = (item.get("text") or "").strip()
                if not content:
                    continue

                searchable = " ".join(
                    str(part)
                    for part in (
                        content,
                        meta.get("unit_title") or "",
                        meta.get("lesson_title") or "",
                        meta.get("section_title") or "",
                    )
                    if part
                )
                tokens = _tokenize(searchable)
                if not tokens:
                    continue

                tf = Counter(tokens)
                for term in tf:
                    df[term] += 1
                total_len += len(tokens)

                records.append(
                    {
                        "chunk_id": str(item.get("chunk_id") or ""),
                        "content": content,
                        "book_id": str(meta.get("book_id") or book_dir.name),
                        "subject": meta.get("subject"),
                        "grade": meta.get("grade"),
                        "language": meta.get("language"),
                        "unit_title": meta.get("unit_title"),
                        "lesson_title": meta.get("lesson_title"),
                        "printed_page_number": (
                            str(meta["printed_page_number"])
                            if meta.get("printed_page_number") is not None
                            else None
                        ),
                        "tf": tf,
                        "doc_len": len(tokens),
                    }
                )

        self._records = records
        self._df = df
        self._avg_len = (total_len / len(records)) if records else 1.0
        self._loaded = True

    def _score_record(self, rec: dict, query_tokens: list[str], request: RAGSearchRequest) -> float:
        n_docs = max(len(self._records), 1)
        k1 = 1.5
        b = 0.75
        bm25 = 0.0
        doc_len = rec["doc_len"]
        tf = rec["tf"]

        for term in query_tokens:
            freq = tf.get(term, 0)
            if freq == 0:
                continue
            df = self._df.get(term, 0)
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            denom = freq + k1 * (1.0 - b + b * (doc_len / self._avg_len))
            bm25 += idf * ((freq * (k1 + 1.0)) / denom)

        # Boost when lesson_title or unit_title matches the requested lesson/unit.
        boost = 0.0
        if request.lesson_title and rec["lesson_title"]:
            req_lesson = _normalize_text(request.lesson_title)
            rec_lesson = _normalize_text(rec["lesson_title"])
            if req_lesson in rec_lesson or rec_lesson in req_lesson:
                boost += 1.5
        if request.unit_title and rec["unit_title"]:
            req_unit = _normalize_text(request.unit_title)
            rec_unit = _normalize_text(rec["unit_title"])
            if req_unit in rec_unit or rec_unit in req_unit:
                boost += 0.75

        raw_score = bm25 + boost
        if raw_score <= 0.0:
            return 0.0
        # Squash to (0, 1) for consistent min_score thresholding.
        return round(raw_score / (raw_score + 4.0), 4)

    def _search_sync(self, request: RAGSearchRequest) -> RAGSearchResponse:
        self._ensure_loaded()
        query_tokens = _tokenize(request.query)
        if not query_tokens and request.lesson_title:
            query_tokens = _tokenize(request.lesson_title)

        target_subject = normalize_db_subject(request.subject).lower() if request.subject else None
        scored: list[tuple[float, dict]] = []

        for rec in self._records:
            if target_subject and (rec["subject"] or "").strip().lower() != target_subject:
                continue
            if request.grade is not None and rec["grade"] != request.grade:
                continue
            if request.language and rec["language"] != request.language:
                continue

            score = self._score_record(rec, query_tokens, request)
            if score >= request.min_score and score > 0.0:
                scored.append((score, rec))

        scored.sort(key=lambda item: item[0], reverse=True)
        chunks = [
            RetrievedChunk(
                chunk_id=rec["chunk_id"],
                content=rec["content"],
                book_id=rec["book_id"],
                subject=rec["subject"],
                grade=rec["grade"],
                language=rec["language"],
                unit_title=rec["unit_title"],
                lesson_title=rec["lesson_title"],
                printed_page_number=rec["printed_page_number"],
                score=score,
            )
            for score, rec in scored[: request.top_k]
        ]
        return RAGSearchResponse(
            query=request.query,
            backend="local",
            chunks=chunks,
            context_text=format_chunks_as_context(chunks),
        )

    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse:
        return await asyncio.to_thread(self._search_sync, request)


class PgVectorRAGService:
    """PostgreSQL + pgvector semantic retriever aligned with Wusool's data pipeline."""

    def __init__(
        self,
        database_url: str | None = None,
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
    ):
        self.database_url = database_url or settings.database_url
        self.embedding_model = embedding_model or settings.embedding_model
        self.embedding_dim = embedding_dim or settings.embedding_dim
        self._encoder = None

    def _encode_query(self, query_text: str):
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer

            self._encoder = SentenceTransformer(self.embedding_model)
        prefix = "query: " if "e5" in self.embedding_model.lower() else ""
        return self._encoder.encode(prefix + query_text, normalize_embeddings=True)

    def _search_sync(self, request: RAGSearchRequest) -> RAGSearchResponse:
        if not self.database_url:
            raise RAGError("WUSOOL_DATABASE_URL is not configured.")
        try:
            import psycopg  # type: ignore[import-not-found]
            from pgvector.psycopg import register_vector  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RAGError(
                "pgvector dependencies are not installed. Install with `pip install -e '.[rag]'`."
            ) from exc

        query_vec = self._encode_query(request.query)
        dim = int(self.embedding_dim)
        if len(query_vec) != dim:
            raise RAGError(
                f"Query vector has {len(query_vec)} dims but embedding_dim={dim}."
            )

        dist = f"(e.embedding::vector({dim})) <=> %s"
        sql = f"""
            SELECT c.chunk_id, c.content, t.book_id, t.subject, t.grade, t.language,
                   c.unit_title, c.lesson_title, p.printed_page_number,
                   {dist} AS distance
            FROM chunk_embeddings e
            JOIN chunks c ON c.id = e.chunk_id
            JOIN textbooks t ON t.id = c.textbook_id
            JOIN pages p ON p.id = c.page_id
            WHERE e.embedding_model = %s AND p.include_in_rag = TRUE
        """
        params: list = [query_vec, self.embedding_model]
        if request.subject:
            sql += " AND LOWER(t.subject) = LOWER(%s)"
            params.append(normalize_db_subject(request.subject))
        if request.grade is not None:
            sql += " AND t.grade = %s"
            params.append(request.grade)
        if request.language:
            sql += " AND t.language = %s"
            params.append(request.language)

        fetch_limit = request.top_k * 2 if (request.lesson_title or request.unit_title) else request.top_k
        sql += f" ORDER BY {dist} LIMIT %s"
        params.extend([query_vec, fetch_limit])

        try:
            with psycopg.connect(self.database_url) as conn:
                register_vector(conn)
                with conn.cursor() as cur:
                    cur.execute(sql, params)
                    rows = cur.fetchall()
        except Exception as exc:
            raise RAGError(f"PostgreSQL vector search failed: {exc}") from exc

        chunks: list[RetrievedChunk] = []
        req_lesson = _normalize_text(request.lesson_title) if request.lesson_title else ""
        req_unit = _normalize_text(request.unit_title) if request.unit_title else ""

        for row in rows:
            (
                chunk_id,
                content,
                book_id,
                subject,
                grade,
                language,
                unit_title,
                lesson_title,
                printed_page_number,
                distance,
            ) = row
            score = max(0.0, min(1.0, 1.0 - float(distance)))
            if req_lesson and lesson_title and req_lesson in _normalize_text(lesson_title):
                score = min(1.0, score + 0.05)
            if req_unit and unit_title and req_unit in _normalize_text(unit_title):
                score = min(1.0, score + 0.03)
            if score < request.min_score:
                continue
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(chunk_id),
                    content=content,
                    book_id=book_id,
                    subject=subject,
                    grade=grade,
                    language=language,
                    unit_title=unit_title,
                    lesson_title=lesson_title,
                    printed_page_number=printed_page_number,
                    score=round(score, 4),
                )
            )

        chunks.sort(key=lambda c: c.score, reverse=True)
        chunks = chunks[: request.top_k]
        return RAGSearchResponse(
            query=request.query,
            backend="pgvector",
            chunks=chunks,
            context_text=format_chunks_as_context(chunks),
        )

    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse:
        return await asyncio.to_thread(self._search_sync, request)


class AutoRAGService:
    """Tries primary backend (pgvector) and falls back to local JSON corpus if configured."""

    def __init__(self, primary: RAGRetriever | None, fallback: RAGRetriever | None):
        self.primary = primary
        self.fallback = fallback

    async def retrieve(self, request: RAGSearchRequest) -> RAGSearchResponse:
        if self.primary is not None:
            try:
                return await self.primary.retrieve(request)
            except RAGError:
                if self.fallback is None:
                    raise
        if self.fallback is not None:
            return await self.fallback.retrieve(request)
        return await NullRAGService().retrieve(request)


def _dir_exists(path_str: str) -> bool:
    if not path_str:
        return False
    try:
        return Path(path_str).exists()
    except OSError:
        return False


def create_rag_service() -> RAGRetriever:
    """Build the configured RAG retriever from settings."""
    backend = settings.rag_backend
    if backend == "none":
        return NullRAGService()

    local_service = (
        LocalJsonRAGService(settings.textbooks_dir)
        if _dir_exists(settings.textbooks_dir)
        else None
    )

    if backend == "local":
        return local_service or NullRAGService()

    pg_service = (
        PgVectorRAGService(
            database_url=settings.database_url,
            embedding_model=settings.embedding_model,
            embedding_dim=settings.embedding_dim,
        )
        if settings.database_url
        else None
    )

    if backend == "pgvector":
        return pg_service or NullRAGService()

    # Auto mode: prefer pgvector when available, fall back to local JSON corpus.
    if pg_service is not None or local_service is not None:
        return AutoRAGService(primary=pg_service, fallback=local_service)
    return NullRAGService()
