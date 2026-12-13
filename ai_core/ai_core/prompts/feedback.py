def feedback_prompt(language: str) -> str:
    if language == "ar":
        return """اكتب تغذية راجعة لطالب في الصف الرابع أو الخامس.
ابدأ بتقدير المحاولة. كن واضحاً ولطيفاً. اشرح لماذا الإجابة صحيحة أو ما الفكرة التي تحتاج مراجعة.
لا تستخدم السخرية أو اللوم أو المقارنة. اجعل الرد قصيراً ومفيداً."""
    return """Write feedback for a Grade 4 or 5 student.
Acknowledge the effort. Be clear and kind. Explain why the answer is correct or what idea needs review.
Never shame, blame, or compare the student. Keep feedback brief and useful."""
