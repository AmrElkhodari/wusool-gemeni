import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # LLM Provider: "gemini" (default online) | "ollama" (local)
    llm_provider: str = os.getenv("WUSOOL_LLM_PROVIDER", "gemini").strip().lower()

    # Gemini API Configuration
    gemini_api_key: str = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("WUSOOL_GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or ""
    ).strip()
    gemini_model: str = os.getenv("WUSOOL_GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_base_url: str = os.getenv(
        "WUSOOL_GEMINI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta",
    )
    gemini_timeout: float = float(os.getenv("WUSOOL_GEMINI_TIMEOUT", "60"))

    # Ollama Configuration (optional local fallback)
    ollama_base_url: str = os.getenv("WUSOOL_OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("WUSOOL_OLLAMA_MODEL", "qwen3:1.7b")
    ollama_timeout: float = float(os.getenv("WUSOOL_OLLAMA_TIMEOUT", "90"))
    ollama_context_tokens: int = int(os.getenv("WUSOOL_OLLAMA_CONTEXT_TOKENS", "8192"))
    ollama_think: bool = _env_bool("WUSOOL_OLLAMA_THINK", False)

    default_language: str = os.getenv("WUSOOL_DEFAULT_LANGUAGE", "ar")
    temperature: float = float(os.getenv("WUSOOL_TEMPERATURE", "0.3"))
    max_tokens: int = int(os.getenv("WUSOOL_MAX_TOKENS", "1200"))

    # RAG Configuration
    rag_backend: str = os.getenv("WUSOOL_RAG_BACKEND", "auto").strip().lower()
    database_url: str = os.getenv("WUSOOL_DATABASE_URL", os.getenv("DATABASE_URL", ""))
    textbooks_dir: str = os.getenv("WUSOOL_TEXTBOOKS_DIR", "")
    embedding_model: str = os.getenv("WUSOOL_EMBEDDING_MODEL", "intfloat/multilingual-e5-base")
    embedding_dim: int = int(os.getenv("WUSOOL_EMBEDDING_DIM", "768"))
    rag_top_k: int = int(os.getenv("WUSOOL_RAG_TOP_K", "4"))
    rag_min_score: float = float(os.getenv("WUSOOL_RAG_MIN_SCORE", "0.0"))


settings = Settings()
