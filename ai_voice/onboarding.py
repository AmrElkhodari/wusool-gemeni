import os
import time
from typing import Dict, Optional, Tuple
from ai_voice.pipeline import VoicePipeline
from rag_engine.retriever import Retriever


class VoiceOnboarding:
    """
    Hands-free voice onboarding flow for Wusool:
    Step 0: Choose session language (Arabic or English)
    Step 1: Choose subject (or say a full lesson title)
    Step 2: Choose grade (Primary 4 or Primary 5)
    Step 3: Choose lesson/topic
    """

    def __init__(self, pipeline: Optional[VoicePipeline] = None):
        self.pipeline = pipeline or VoicePipeline()
        self.pipeline.recorder.silence_threshold = 0.005
        self.pipeline.recorder.silence_duration = 1.2
        self.pipeline.recorder.max_duration = 8.0
        self.retriever = Retriever()

    def _listen_clean(self, hint_lang: Optional[str]) -> dict:
        """Waits 0.4s after speaker playback ends so mic never clips the first syllable."""
        time.sleep(0.4)
        res = self.pipeline.listen(hint_lang=hint_lang)
        print(f"   -> Heard [{res['language']}]: '{res['text']}'")
        if not res["text"]:
            typed = input("   [Mic silent - type answer or press Enter to retry]: ").strip()
            if typed:
                lang = self.pipeline.detect_language(typed)
                return {"text": typed, "language": lang}
        return res

    def _match_language(self, text: str) -> Optional[str]:
        t = text.lower().strip()
        if not t:
            return None
        if any(k in t for k in ["عربي", "عربى", "العربية", "العربيه", "arabic"]):
            return "ar"
        if any(k in t for k in ["إنجليزي", "انجليزي", "انجلش", "إنجليزية", "انجليزية", "english"]):
            return "en"
        return None

    def _match_subject(self, text: str) -> Optional[str]:
        t = text.lower().strip()
        if not t:
            return None
        if any(k in t for k in ["إنجليزي", "انجليزي", "انجلش", "english", "لغة", "لغه", "إنجليزية", "انجليزية"]):
            return "English"
        if any(k in t for k in ["علوم", "ساينس", "science", "العلوم"]):
            return "Science"
        if any(k in t for k in ["حاسب", "حاسبية", "حاسوبية", "اساسيات", "أساسيات", "كمبيوتر", "تكنولوجيا", "ict", "computer"]):
            return "ICT"
        return None

    def _infer_from_topic(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """Infers subject/grade only when a full multi-word lesson title matches strongly (>= 0.83)."""
        t = text.strip()
        if not t or len(t.split()) < 2:
            return None, None
        try:
            matches = self.retriever.search(t, top_k=1)
            if matches and matches[0].get("score", 0) >= 0.83:
                top = matches[0]
                inferred_subject = top.get("subject")
                inferred_grade = f"Prim{top.get('grade')}_TR1" if top.get("grade") in (4, 5) else None
                print(
                    f"   [Auto-Detected Lesson] Subject: {inferred_subject}, "
                    f"Grade: {inferred_grade} (Lesson: {top.get('lesson_title')}, score: {top.get('score')})"
                )
                return inferred_subject, inferred_grade
        except Exception as e:
            print(f"   [Topic Inference Warning]: {e}")
        return None, None

    def _match_grade(self, text: str) -> Optional[str]:
        t = text.lower().strip()
        if not t:
            return None
        if any(k in t for k in ["رابع", "رابعة", "رابعه", "اربعة", "أربعة", "4", "four", "fourth", "prim4"]):
            return "Prim4_TR1"
        if any(k in t for k in ["خامس", "خامسة", "خامسه", "خمسة", "5", "five", "fifth", "prim5"]):
            return "Prim5_TR1"
        return None

    def run(self, initial_lang: str = "ar") -> Dict[str, str]:
        # Step 0: Ask preferred explanation language first (Arabic or English)
        self.pipeline.speak(
            "أهلاً بِكَ في وُصول! تُحِبُّ أن نَشرَحَ بالعَرَبِيِّ أَم بالإنجليزِي؟",
            lang="ar",
            output_filename="step0_lang_ar.mp3",
        )
        self.pipeline.speak(
            "Would you like Arabic or English?",
            lang="en",
            output_filename="step0_lang_en.mp3",
        )

        chosen_lang = None
        for attempt in range(3):
            res = self._listen_clean(hint_lang=None)
            chosen_lang = self._match_language(res["text"])
            if chosen_lang:
                break
            if attempt < 2:
                self.pipeline.speak(
                    "قُل عَرَبِي أَو إنجليزِي. Say Arabic or English.",
                    lang="ar",
                    output_filename="retry_lang.mp3",
                )

        if not chosen_lang:
            chosen_lang = initial_lang

        # Step 1: Subject selection in the chosen language
        subject_prompt = (
            "مُمتاز! ماذا تُحِبُّ أن نَتَعَلَّمَ اليَوم؟ اللُّغَةَ الإنجليزِيَّة، أمِ العُلوم، أم أساسِيّاتِ الحاسِبِ الآلِي؟"
            if chosen_lang == "ar"
            else "Great! What would you like to learn today? English, Science, or ICT?"
        )
        self.pipeline.speak(subject_prompt, lang=chosen_lang, output_filename="step1_subject.mp3")

        subject = None
        inferred_grade = None
        direct_topic = None

        for attempt in range(3):
            res = self._listen_clean(hint_lang=chosen_lang)
            if res["text"]:
                subject = self._match_subject(res["text"])
                if not subject:
                    subject, inferred_grade = self._infer_from_topic(res["text"])
                    if subject:
                        direct_topic = res["text"]
            if subject:
                break
            if attempt < 2:
                retry_msg = (
                    "لَم أَفهَمِ المادَّةَ يا بَطَل، قُل: العُلوم، أَو الإنجليزِيَّة، أَو الحاسِب."
                    if chosen_lang == "ar"
                    else "I didn't catch the subject. Please say English, Science, or ICT."
                )
                self.pipeline.speak(retry_msg, lang=chosen_lang, output_filename="retry_subject.mp3")

        if not subject:
            subject = "Science"

        # Step 2: Grade selection
        grade = inferred_grade
        if not grade:
            grade_prompt = (
                "رائِع! وفي أَيِّ صَفٍّ دِراسِيٍّ أَنتَ؟ الصَّفُّ الرّابِعُ أَمِ الصَّفُّ الخامِسُ الابتِدائِي؟"
                if chosen_lang == "ar"
                else "Awesome! Which grade are you in? Primary 4 or Primary 5?"
            )
            self.pipeline.speak(grade_prompt, lang=chosen_lang, output_filename="step2_grade.mp3")

            for attempt in range(3):
                res = self._listen_clean(hint_lang=chosen_lang)
                grade = self._match_grade(res["text"])
                if grade:
                    break
                if attempt < 2:
                    retry_grade = (
                        "مِن فَضلِكَ قُل: الصَّفُّ الرّابِع، أَو الصَّفُّ الخامِس."
                        if chosen_lang == "ar"
                        else "Please say Primary 4 or Primary 5."
                    )
                    self.pipeline.speak(retry_grade, lang=chosen_lang, output_filename="retry_grade.mp3")

        if not grade:
            grade = "Prim4_TR1"

        # Step 3: Lesson / Topic query
        if direct_topic:
            lesson_query = direct_topic
        else:
            topic_prompt = (
                "ما اسمُ الدَّرسِ أَوِ المَوضوعِ الَّذي تُريدُ أَن نَشرَحَهُ الآن؟"
                if chosen_lang == "ar"
                else "What is the name of the lesson or topic you want to learn now?"
            )
            self.pipeline.speak(topic_prompt, lang=chosen_lang, output_filename="step3_topic.mp3")

            topic_hint = None if subject == "English" else chosen_lang
            topic_res = self._listen_clean(hint_lang=topic_hint)
            lesson_query = topic_res["text"] or ("Lesson 1" if subject == "English" else "الدرس الأول")

        dataset_key = (
            f"English_{grade}"
            if subject == "English"
            else f"{subject}_ARABIC_{grade}"
        )

        confirm_msg = (
            f"حَسَناً يا بَطَل! سَنَبدَأُ الآنَ في {lesson_query}. استَعِد!"
            if chosen_lang == "ar"
            else f"Got it! Let's start learning about {lesson_query}. Get ready!"
        )
        self.pipeline.speak(confirm_msg, lang=chosen_lang, output_filename="step4_confirm.mp3")

        session_payload = {
            "language": chosen_lang,
            "subject": subject,
            "grade": grade,
            "dataset_folder": dataset_key,
            "lesson_query": lesson_query,
        }
        print("\n[Onboarding Complete] Payload for RAG/Backend:", session_payload)
        return session_payload


if __name__ == "__main__":
    onboarding = VoiceOnboarding()
    onboarding.run(initial_lang="ar")