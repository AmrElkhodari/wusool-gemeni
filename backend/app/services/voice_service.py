"""Run the file-based voice engines without loading the desktop audio pipeline."""
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import logging

from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app.core.config import settings
from backend.app.core.errors import ApiError

logger = logging.getLogger(__name__)
MAX_AUDIO_BYTES = 10 * 1024 * 1024
AUDIO_SUFFIXES = {
    "audio/webm": ".webm", "video/webm": ".webm",
    "audio/mp4": ".m4a", "video/mp4": ".mp4", "audio/x-m4a": ".m4a", "audio/m4a": ".m4a",
    "audio/ogg": ".ogg", "audio/opus": ".ogg",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav",
    "audio/mpeg": ".mp3", "audio/flac": ".flac", "audio/x-flac": ".flac",
}


@lru_cache
def capabilities() -> dict[str, bool]:
    stt = bool(settings.groq_api_key) and find_spec("groq") is not None
    tts = find_spec("edge_tts") is not None
    return {"stt": stt, "tts": tts, "chat": stt, "sessionVoice": stt}


@lru_cache
def _stt_engine():
    from ai_voice.stt.speech_to_text import SpeechToTextEngine

    engine = SpeechToTextEngine()
    engine.client = engine.client.with_options(timeout=20, max_retries=0)
    return engine


@lru_cache
def _tts_engine():
    from ai_voice.tts.text_to_speech import TextToSpeechEngine

    return TextToSpeechEngine()


def _audio_suffix(audio: UploadFile) -> str:
    mime = (audio.content_type or "").partition(";")[0].strip().lower()
    if mime in AUDIO_SUFFIXES:
        return AUDIO_SUFFIXES[mime]
    suffix = Path(audio.filename or "").suffix.lower()
    if mime in ("", "application/octet-stream") and suffix in AUDIO_SUFFIXES.values():
        return suffix
    raise ApiError(415, "voice_format", "This audio format is not supported.")


def _transcribe(audio: UploadFile, lang: str | None) -> str:
    suffix = _audio_suffix(audio)
    if audio.size is not None and audio.size > MAX_AUDIO_BYTES:
        raise ApiError(413, "voice_too_large", "The recording is too large.")
    with TemporaryDirectory(prefix="wusool-stt-") as directory:
        path = Path(directory) / f"recording{suffix}"
        size = 0
        audio.file.seek(0)
        with path.open("wb") as target:
            while chunk := audio.file.read(64 * 1024):
                size += len(chunk)
                if size > MAX_AUDIO_BYTES:
                    raise ApiError(413, "voice_too_large", "The recording is too large.")
                target.write(chunk)
        if not size:
            return ""
        return _stt_engine().transcribe(str(path), hint_lang=lang)["text"].strip()


async def transcribe(audio: UploadFile, lang: str | None = None) -> str:
    if not capabilities()["stt"]:
        raise ApiError(501, "voice_unavailable", "Speech recognition is not configured.")
    return await run_in_threadpool(_transcribe, audio, lang)


async def transcribe_message(audio: UploadFile, lang: str | None = None) -> str:
    text = await transcribe(audio, lang)
    if not text:
        raise ApiError(422, "voice_no_transcript", "No speech was recognized. Please try again or type.")
    if len(text) > 2000:
        raise ApiError(422, "voice_too_long", "Please try a shorter recording.")
    return text


def _synthesize(text: str, lang: str) -> bytes:
    with TemporaryDirectory(prefix="wusool-tts-") as directory:
        path = Path(directory) / "reply.mp3"
        _tts_engine().synthesize(text, lang=lang, output_path=str(path))
        audio = path.read_bytes()
        if not audio:
            raise ValueError("Speech provider returned an empty file")
        return audio


async def synthesize(text: str, lang: str) -> bytes:
    if not capabilities()["tts"]:
        raise ApiError(501, "voice_unavailable", "Speech synthesis is not configured.")
    if not text.strip():
        raise ApiError(422, "voice_empty_text", "Enter some text to read aloud.")
    try:
        return await run_in_threadpool(_synthesize, text, lang)
    except Exception as exc:
        logger.warning("Speech synthesis failed (%s)", type(exc).__name__)
        raise ApiError(503, "voice_unavailable", "Speech synthesis is temporarily unavailable.") from exc
