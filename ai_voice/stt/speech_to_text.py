import os
import re
from groq import Groq
from dotenv import load_dotenv

load_dotenv()


class SpeechToTextEngine:
    """
    Fast Speech-to-Text engine powered by Groq Whisper (whisper-large-v3-turbo)
    with automatic language detection (Arabic / English) and hallucination filtering for Wusool.
    """

    def __init__(self, model: str = "whisper-large-v3-turbo"):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found in environment variables (.env).")
        self.client = Groq(api_key=api_key)
        self.model = model

    def _detect_language(self, text: str, api_lang: str = None) -> str:
        """
        Determines whether the spoken text is Arabic ('ar') or English ('en').
        Uses character script check as primary ground truth, falling back to Whisper metadata.
        """
        if re.search(r'[\u0600-\u06FF]', text):
            return "ar"
        if api_lang and api_lang.lower().startswith("ar"):
            return "ar"
        return "en"

    def transcribe(self, audio_path: str, hint_lang: str = None, context_prompt: str = None) -> dict:
        """
        Transcribes an audio file into text and detects its language.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        default_prompt = (
            "العلوم، اللغة الإنجليزية، أساسيات الحاسب الآلي، الصف الرابع، الصف الخامس، "
            "English, Science, ICT, Primary 4, Primary 5."
        )

        try:
            with open(audio_path, "rb") as audio_file:
                kwargs = {
                    "file": (os.path.basename(audio_path), audio_file.read()),
                    "model": self.model,
                    "response_format": "verbose_json",
                    "temperature": 0.0,
                    "prompt": context_prompt or default_prompt,
                }
                if hint_lang in ("ar", "en"):
                    kwargs["language"] = hint_lang

                transcription = self.client.audio.transcriptions.create(**kwargs)

            transcript = transcription.text.strip()

            # Filter out common Whisper silence hallucinations
            hallucinations = {"موسيقى", "على الألو", "ألا ألا", "اشتركوا في القناة", "thank you", "you"}
            if transcript.strip(".,!?؟ ") in hallucinations:
                transcript = ""

            detected_lang = self._detect_language(
                transcript,
                getattr(transcription, "language", None)
            )

            return {
                "text": transcript,
                "language": detected_lang
            }

        except Exception as e:
            print(f"[STT Warning] Network or API issue: {e}")
            return {"text": "", "language": hint_lang or "ar"}


if __name__ == "__main__":
    stt = SpeechToTextEngine()

    for sample in ["ai_voice/assets/welcome_ar.mp3", "ai_voice/assets/welcome_en.mp3"]:
        if os.path.exists(sample):
            result = stt.transcribe(sample)
            print(f"File: {sample} -> {result}")