from ai_voice.pipeline import VoicePipeline
from ai_voice.onboarding import VoiceOnboarding
from rag_engine.tutor_brain import WusoolTutorBrain


def start_wusool_voice_session(initial_lang: str = "ar"):
    pipeline = VoicePipeline()
    onboarding = VoiceOnboarding(pipeline=pipeline)
    brain = WusoolTutorBrain()

    # 1. Voice Onboarding (Subject, Grade, First Lesson Topic)
    session = onboarding.run(initial_lang=initial_lang)
    subject = session["subject"]
    grade_num = 4 if "4" in session["grade"] else 5
    lang = session["language"]

    # 2. Explain the initial lesson requested during onboarding
    first_answer = brain.answer(
        question=session["lesson_query"],
        lang=lang,
        grade=grade_num,
        subject=subject,
    )
    print(f"\nTutor [{lang}]: {first_answer}")
    pipeline.speak(first_answer, lang=lang, output_filename="lesson_intro.mp3")

    # 3. Continuous interactive Q&A loop
    while True:
        follow_up = (
            "هَل لَدَيكَ سُؤالٌ آخَرُ يا بَطَل؟ أَو قُل خُروج لِلإنهاء."
            if lang == "ar"
            else "Do you have another question? Or say exit to finish."
        )
        pipeline.speak(follow_up, lang=lang, output_filename="followup_prompt.mp3")

        turn = pipeline.run_voice_turn(
            brain_callback=lambda q, l: brain.answer(q, lang=l, grade=grade_num, subject=subject),
            hint_lang=lang,
        )

        if any(word in turn["user_text"].lower() for word in ["خروج", "انهاء", "إنهاء", "exit", "stop", "bye"]):
            goodbye = (
                "إلى اللِّقاءِ يا بَطَل! أَحسَنتَ اليَوم."
                if lang == "ar"
                else "Goodbye! Great job studying today!"
            )
            pipeline.speak(goodbye, lang=lang, output_filename="goodbye.mp3")
            break


if __name__ == "__main__":
    start_wusool_voice_session(initial_lang="ar")