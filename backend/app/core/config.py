"""
Centralised application settings loaded from .env / environment variables.
Never read os.environ directly in other modules — import `settings` from here.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

# Load backend/.env first, then optional repo-root .env without overriding OS env vars.
load_dotenv(dotenv_path=BACKEND_DIR / ".env", override=False)
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    values = [item.strip() for item in raw.split(",") if item.strip()]
    return values or default


def _env_int_csv(name: str, default: list[int]) -> list[int]:
    raw = os.getenv(name)
    if not raw:
        return default
    values = [int(item.strip()) for item in raw.split(",") if item.strip()]
    return values or default


def _resolve_path(raw: str) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def _ensure_ai_core_on_path() -> None:
    """Support both nested `ai_core/ai_core` and flat `ai_core` layouts."""
    nested_parent = PROJECT_ROOT / "ai_core"
    if (nested_parent / "ai_core" / "__init__.py").is_file():
        parent_str = str(nested_parent)
        if parent_str not in sys.path:
            sys.path.insert(0, parent_str)


_ensure_ai_core_on_path()


class Settings:
    # Paths
    project_root: Path = PROJECT_ROOT
    backend_dir: Path = BACKEND_DIR

    # App identity
    app_name: str = os.getenv("APP_NAME", "Wusool AI Tutor")
    app_version: str = os.getenv("APP_VERSION", "0.3.0")
    app_description: str = (
        "Voice-first AI educational tutor for children, "
        "including blind and visually impaired students."
    )

    # Server & CORS
    environment: str = os.getenv("ENVIRONMENT", "development")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "")
    cors_origins: list[str] = _env_csv(
        "CORS_ORIGINS",
        [os.getenv("FRONTEND_ORIGIN")] if os.getenv("FRONTEND_ORIGIN") else
        (["http://localhost:5173", "http://127.0.0.1:5173"] if environment == "development" else []),
    )

    # Database
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_ROOT / 'wusool.db'}" if environment == "development" else "")

    # JWT & Admin
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "CHANGE-ME")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
    admin_token: str = os.getenv("ADMIN_TOKEN", "CHANGE-ME")
    reserved_usernames: list[str] = [
        u.lower() for u in _env_csv("RESERVED_USERNAMES", ["admin", "wusool", "support"])
    ]

    # Supported curriculum values (Grades 4 & 5; English, ICT, Science)
    supported_grades: list[int] = _env_int_csv("SUPPORTED_GRADES", [4, 5])
    supported_subjects: list[str] = [
        s.lower() for s in _env_csv("SUPPORTED_SUBJECTS", ["english", "ict", "science"])
    ]
    supported_languages: list[str] = [
        lang.lower() for lang in _env_csv("SUPPORTED_LANGUAGES", ["ar", "en"])
    ]

    # Voice and WebRTC
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    rtc_stun_urls: list[str] = _env_csv("RTC_STUN_URLS", ["stun:stun.l.google.com:19302"])
    rtc_turn_urls: list[str] = _env_csv("RTC_TURN_URLS", [])
    rtc_turn_secret: str = os.getenv("RTC_TURN_SECRET", "")

    # AI Core / RAG
    rag_backend: str = os.getenv("WUSOOL_RAG_BACKEND", "local").strip().lower()
    textbooks_dir: Path = _resolve_path(
        os.getenv("WUSOOL_TEXTBOOKS_DIR", "data_pipeline/database/textbooks")
    )
    rag_database_url: str = os.getenv("WUSOOL_DATABASE_URL", "")
    embedding_model: str = os.getenv(
        "WUSOOL_EMBEDDING_MODEL", "intfloat/multilingual-e5-base"
    )
    embedding_dim: int = int(os.getenv("WUSOOL_EMBEDDING_DIM", "768"))
    rag_top_k: int = int(os.getenv("WUSOOL_RAG_TOP_K", "4"))
    rag_min_score: float = float(os.getenv("WUSOOL_RAG_MIN_SCORE", "0.0"))
    lesson_match_min_score: float = float(os.getenv("LESSON_MATCH_MIN_SCORE", "0.25"))


settings = Settings()

# Propagate resolved textbooks dir into process env so ai_core.config sees the resolved
# path (instead of any OS-specific path in ai_core/.env) when imported later.
os.environ["WUSOOL_TEXTBOOKS_DIR"] = str(settings.textbooks_dir)
if settings.rag_backend:
    os.environ["WUSOOL_RAG_BACKEND"] = settings.rag_backend
if settings.rag_database_url:
    os.environ["WUSOOL_DATABASE_URL"] = settings.rag_database_url
