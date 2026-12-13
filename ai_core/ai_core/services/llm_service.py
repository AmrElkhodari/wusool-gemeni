import json
import re
from typing import Any, Protocol

import httpx

from ai_core.config import settings


class LLMError(RuntimeError):
    pass


class LLMService(Protocol):
    async def generate_json(self, system: str, prompt: str) -> dict[str, Any]: ...


_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)


def _parse_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    match = _FENCE_RE.match(cleaned)
    if match:
        cleaned = match.group(1).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise LLMError("The model response must be a JSON object.")
    return parsed


class GeminiService:
    """Async client for Google Gemini generateContent API with JSON output."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ):
        self.api_key = (settings.gemini_api_key if api_key is None else api_key).strip()
        self.model = model or settings.gemini_model
        self.base_url = (base_url or settings.gemini_base_url).rstrip("/")
        self.timeout = timeout or settings.gemini_timeout
        self.temperature = settings.temperature if temperature is None else temperature
        self.max_tokens = settings.max_tokens if max_tokens is None else max_tokens

    async def generate_json(
        self,
        system: str,
        prompt: str,
        *,
        history: list[dict[str, str]] | None = None,
        schema: dict[str, Any] | None = None,
        min_output_tokens: int = 0,
    ) -> dict[str, Any]:
        if not self.api_key:
            raise LLMError(
                "GEMINI_API_KEY is not configured. Set GEMINI_API_KEY in .env or environment."
            )

        url = f"{self.base_url}/models/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        generation = {
            "temperature": self.temperature,
            "maxOutputTokens": max(self.max_tokens, min_output_tokens),
            "responseMimeType": "application/json",
        }
        if schema is not None:
            generation["responseJsonSchema"] = schema
        dialogue = history or []
        if dialogue and dialogue[0]["role"] == "assistant":
            system += "\n\nEarlier tutor reply:\n" + dialogue[0]["content"]
            dialogue = dialogue[1:]
        contents = [
            {
                "role": "model" if turn["role"] == "assistant" else "user",
                "parts": [{"text": turn["content"]}],
            }
            for turn in dialogue
        ]
        contents.append({"role": "user", "parts": [{"text": prompt}]})
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": generation,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()

            candidates = data.get("candidates") or []
            if not candidates:
                raise LLMError("Gemini returned no candidates.")
            if candidates[0].get("finishReason") == "MAX_TOKENS":
                raise LLMError("Gemini reached the output token limit before completing the response.")
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(
                part.get("text", "") for part in parts
                if isinstance(part, dict) and not part.get("thought")
            )
            if not text.strip():
                raise LLMError("Gemini returned an empty response.")
            return _parse_json_object(text)
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
            raise LLMError(f"Gemini request failed or returned invalid JSON: {exc}") from exc


class OllamaService:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        temperature: float | None = None,
        think: bool | None = None,
        max_tokens: int | None = None,
        context_tokens: int | None = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url or "http://localhost:11434").strip().rstrip("/")
        self.base_url = self.base_url.removesuffix("/api/chat").removesuffix("/api")
        self.model = model or settings.ollama_model
        self.timeout = timeout or settings.ollama_timeout
        self.temperature = settings.temperature if temperature is None else temperature
        self.think = settings.ollama_think if think is None else think
        self.max_tokens = settings.max_tokens if max_tokens is None else max_tokens
        self.context_tokens = settings.ollama_context_tokens if context_tokens is None else context_tokens

    async def generate_json(
        self,
        system: str,
        prompt: str,
        *,
        history: list[dict[str, str]] | None = None,
        schema: dict[str, Any] | None = None,
        min_output_tokens: int = 0,
    ) -> dict[str, Any]:
        payload = {
            "model": self.model,
            "stream": False,
            "format": schema if schema is not None else "json",
            # Qwen3 enables reasoning by default; disable it for concise structured JSON.
            "think": self.think,
            "messages": [
                {"role": "system", "content": system},
                *(history or []),
                {"role": "user", "content": prompt},
            ],
            "options": {
                "temperature": self.temperature,
                "num_predict": max(self.max_tokens, min_output_tokens),
                "num_ctx": self.context_tokens,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            content = data.get("message", {}).get("content", "")
            return _parse_json_object(content)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise LLMError(f"Ollama request failed or returned invalid JSON: {exc}") from exc


def create_llm_service() -> LLMService:
    """Create the configured LLM service (Gemini online by default, or Ollama)."""
    if settings.llm_provider == "ollama":
        return OllamaService()
    if settings.llm_provider == "gemini":
        return GeminiService()
    raise LLMError("WUSOOL_LLM_PROVIDER must be 'gemini' or 'ollama'.")
