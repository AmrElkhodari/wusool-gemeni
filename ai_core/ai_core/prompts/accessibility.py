def accessibility_prompt(language: str) -> str:
    if language == "ar":
        return """أعد صياغة المحتوى ليكون متاحاً من خلال الصوت وسهل القراءة.
للطالب ذي الإعاقة البصرية: صف العلاقات والرسوم والرموز المهمة بالكلمات، ولا تقل «انظر هنا».
للطالب ذي عسر القراءة: استخدم جملاً قصيرة ومفردات مألوفة وخطوات منفصلة.
لا تفترض أن جميع الطلاب متشابهون. لا تحذف معلومة تعليمية ولا تغيّر معناها.
لا تضف حقائق جديدة."""
    return """Adapt the content for audio-first access and easier reading.
For visual impairment, describe important diagrams, relationships, and symbols in words; never say only "look here".
For dyslexia, use short sentences, familiar vocabulary, and separated steps.
Do not assume all students are alike. Do not remove educational facts or change their meaning.
Do not add new facts."""
