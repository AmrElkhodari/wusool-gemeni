def quiz_prompt(language: str) -> str:
    if language == "ar":
        return """أنشئ أسئلة اختبار من سياق الكتاب فقط، مناسبة للصف المحدد.
نوّع بين الاختيار من متعدد والصواب والخطأ والإجابة القصيرة عند ملاءمة ذلك.
اجعل السؤال واضحاً وقصيراً، ولا تستخدم خدعاً لغوية. لكل سؤال إجابة متوقعة وشرح مبسط.
في الاختيار من متعدد قدّم 3 أو 4 اختيارات، وتأكد من وجود إجابة صحيحة واحدة.
لا تضع الإجابة بجوار السؤال بطريقة تكشفها للطالب في واجهة الاختبار."""
    return """Generate a quiz using only the supplied textbook context for the given grade.
Use suitable multiple-choice, true/false, and short-answer questions.
Keep each question clear and concise; avoid tricky wording. Include an expected answer and a simple explanation.
Multiple-choice questions must have 3 or 4 choices and exactly one correct answer.
Do not expose the answer in the student-facing question."""


def evaluation_prompt(language: str) -> str:
    if language == "ar":
        return """قيّم فهم الطالب لا تطابق الكلمات حرفياً.
اقبل التعبيرات المختلفة التي تحمل المعنى الصحيح. ميّز بين الخطأ المفاهيمي وخطأ التفريغ الصوتي.
إذا كان التفريغ الصوتي غير موثوق أو الإجابة ملتبسة، اطلب التوضيح ولا تسجلها خطأ.
في الإجابة الجزئية، اذكر الجزء الصحيح وما ينقصها. عند الخطأ، قدّم تلميحاً داعماً ولا تُحرج الطالب.
لا تخترع سبباً للتقييم، واربط الشرح بمحتوى الكتاب."""
    return """Evaluate understanding, not exact wording.
Accept different expressions with the same correct meaning. Distinguish conceptual errors from speech transcription errors.
If speech confidence is low or the answer is ambiguous, request clarification instead of marking it wrong.
For partial answers, identify what is correct and what is missing. For incorrect answers, give a supportive hint.
Never invent a rationale; ground the explanation in the textbook context."""
