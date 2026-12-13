import os
import re
import time
import pygame
from typing import Callable, Optional
from ai_voice.audio_utils.recorder import AutoAudioRecorder
from ai_voice.stt.speech_to_text import SpeechToTextEngine
from ai_voice.tts.text_to_speech import TextToSpeechEngine


class VoicePipeline:
    """
    End-to-End Hands-Free Voice Pipeline for Wusool:
    Auto Record -> Groq Whisper STT -> AI Brain -> Edge TTS (Nouran / Rachel) -> Audio Playback
    """

    def __init__(self, temp_dir: str = "ai_voice/temp"):
        self.temp_dir = temp_dir
        os.makedirs(self.temp_dir, exist_ok=True)

        self.recorder = AutoAudioRecorder()
        self.stt = SpeechToTextEngine()
        self.tts = TextToSpeechEngine()
        pygame.mixer.init()

    def detect_language(self, text: str) -> str:
        """Detects Arabic ('ar') vs English ('en') from text."""
        return "ar" if re.search(r"[\u0600-\u06FF]", text) else "en"

    def generate_tutor_response_audio(
        self,
        response_text: str,
        forced_lang: Optional[str] = None,
        output_audio_path: str = "ai_voice/temp/response.mp3",
    ) -> str:
        """Converts the AI tutor's text response into natural neural speech."""
        target_lang = forced_lang if forced_lang else self.detect_language(response_text)
        os.makedirs(os.path.dirname(output_audio_path) or ".", exist_ok=True)
        return self.tts.synthesize(
            text=response_text,
            lang=target_lang,
            output_path=output_audio_path,
        )

    def play_audio(self, audio_path: str) -> None:
        """Plays an MP3/WAV file and waits until playback completes."""
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        pygame.mixer.music.load(audio_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
        pygame.mixer.music.unload()

    def speak(self, text: str, lang: Optional[str] = None, output_filename: str = "response.mp3") -> str:
        """Synthesizes text with Nouran ('ar') or Rachel ('en') and plays it."""
        if not text or not text.strip():
            return ""
        out_path = os.path.join(self.temp_dir, output_filename)
        self.generate_tutor_response_audio(text, forced_lang=lang, output_audio_path=out_path)
        self.play_audio(out_path)
        return out_path

    def listen(self, hint_lang: Optional[str] = None) -> dict:
        """Records clean audio from microphone until silence and transcribes via Groq."""
        raw_path = os.path.join(self.temp_dir, "user_input.wav")
        recorded = self.recorder.record(output_path=raw_path, apply_noise_filter=False)
        if not recorded:
            return {"text": "", "language": hint_lang or "ar"}
        return self.stt.transcribe(recorded, hint_lang=hint_lang)

    def run_voice_turn(
        self,
        brain_callback: Callable[[str, str], str],
        hint_lang: Optional[str] = None,
    ) -> dict:
        """
        Executes a full conversational turn:
        1. Listen to child
        2. Pass transcript & language to AI/RAG callback
        3. Speak AI response back in the detected language
        """
        stt_result = self.listen(hint_lang=hint_lang)
        user_text = stt_result["text"]
        lang = stt_result["language"]

        if not user_text:
            fallback = (
                "لَم أَسمَع صَوتَكَ بوضوح يا بَطَل، هَل يُمكِنُكَ المُحاوَلَةُ مَرَّةً أُخرى؟"
                if lang == "ar"
                else "I didn't quite catch that. Could you please say it again?"
            )
            self.speak(fallback, lang=lang)
            return {"user_text": "", "language": lang, "ai_response": fallback}

        print(f"Child [{lang}]: {user_text}")
        ai_response = brain_callback(user_text, lang)
        print(f"Tutor [{lang}]: {ai_response}")

        self.speak(ai_response, lang=lang)
        return {
            "user_text": user_text,
            "language": lang,
            "ai_response": ai_response,
        }


def mock_tutor_brain(user_text: str, lang: str) -> str:
    if lang == "ar":
        return f"رائِع! لَقَد قُلتَ: {user_text}. هَيّا نَبدَأُ الدَّرسَ مَعاً!"
    return f"Great job! You said: {user_text}. Let's start our lesson together!"


if __name__ == "__main__":
    pipeline = VoicePipeline()

    welcome_file = "ai_voice/assets/welcome_ar.mp3"
    if os.path.exists(welcome_file):
        pipeline.play_audio(welcome_file)

    pipeline.run_voice_turn(brain_callback=mock_tutor_brain)