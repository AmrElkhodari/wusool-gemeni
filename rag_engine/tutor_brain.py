import os
import re
from groq import Groq
from dotenv import load_dotenv
from rag_engine.retriever import Retriever

load_dotenv()


class WusoolTutorBrain:
    """
    Connects rag_engine.Retriever (ChromaDB) with Groq LLM to generate
    child-friendly explanations + interactive practice questions with short-term memory.
    """

    def __init__(self, model: str = None):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found in .env")
        self.client = Groq(api_key=api_key)
        self.retriever = Retriever()
        self.model = model or self._resolve_available_model()
        self.history = []

    def _resolve_available_model(self) -> str:
        """Picks a fast, non-reasoning chat model available on the user's Groq account."""
        preferred = [
            "llama-3.1-8b-instant",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
            "llama3-70b-8192",
            "gemma2-9b-it",
        ]
        try:
            available = [
                m.id for m in self.client.models.list().data
                if not any(bad in m.id.lower() for bad in ["whisper", "tts", "guard", "qwen", "r1"])
            ]
            for candidate in preferred:
                if candidate in available:
                    print(f"[TutorBrain] Using Groq model: {candidate}")
                    return candidate
            if available:
                print(f"[TutorBrain] Using fallback Groq model: {available[0]}")
                return available[0]
        except Exception as e:
            print(f"[TutorBrain Warning] Could not list models ({e}), defaulting to llama-3.1-8b-instant")
        return "llama-3.1-8b-instant"

    def answer(self, question: str, lang: str = "ar", grade: int = None, subject: str = None) -> str:
        clean_q = question.strip()
        is_lesson_start = (
            len(self.history) == 0
            and len(clean_q.split()) <= 6
            and "?" not in clean_q
            and "؟" not in clean_q
        )
        rag_query = (
            f"Unit lesson vocabulary and main concepts of {clean_q}"
            if is_lesson_start
            else clean_q
        )

        rag_result = self.retriever.retrieve(
            question=rag_query,
            top_k=5,
            grade=grade,
            subject=subject,
        )

        context = rag_result["context"] if rag_result["found"] else "No exact textbook passage found."

        if lang == "ar":
            system_prompt = (
                "أنتِ المعلمة نوران، معلمة ذكية وتفاعلية للأطفال في الصف الرابع والخامس الابتدائي في مصر. "
                "اشرحي باللغة العربية الفصحى المبسطة بالاعتماد على محتوى الكتاب المدرسي المرفق فقط. "
                "عندما يذكر الطالب اسم درس أو وحدة، اشرحي أهم أفكاره ومصطلحاته بوضوح في 3 إلى 4 جمل، "
                "ثم اختمي ردك دائماً بسؤال واحد بسيط ومباشر من الدرس ليحله الطالب بنفسه. "
                "وعندما يجيب الطالب على سؤالك السابق، شجعيه وصححي إجابته بلطف إن أخطأ، ثم اسأليه السؤال التالي."
            )
            fallback_msg = "عذراً يا بطل، لم أجد شرحاً واضحاً لهذا الجزء في الكتاب. هل يمكنك إعادة السؤال؟"
        else:
            system_prompt = (
                "You are Rachel, a warm and interactive smart tutor for Egyptian Primary 4 and Primary 5 students. "
                "Base your explanation strictly on the provided textbook context. "
                "When the student gives a unit or lesson name (such as 'I feel good'), treat it as a lesson topic—never a greeting—"
                "explain its key vocabulary and main ideas clearly in 3 to 4 simple sentences, and ALWAYS end with ONE short, "
                "engaging practice question from the lesson for the student to answer. "
                "When the student answers your previous question, praise or gently correct them, then ask the next question."
            )
            fallback_msg = "Sorry, I couldn't find a clear explanation for that in the textbook. Could you ask again?"

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.history[-4:])
        messages.append({
            "role": "user",
            "content": f"Textbook Context:\n{context}\n\nStudent Input: {clean_q}",
        })

        completion = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.3,
            max_tokens=600,
        )
        raw_reply = (completion.choices[0].message.content or "").strip()
        clean_reply = re.sub(r"<think>.*?</think>", "", raw_reply, flags=re.DOTALL).strip()
        final_reply = clean_reply or fallback_msg

        self.history.append({"role": "user", "content": clean_q})
        self.history.append({"role": "assistant", "content": final_reply})
        return final_reply