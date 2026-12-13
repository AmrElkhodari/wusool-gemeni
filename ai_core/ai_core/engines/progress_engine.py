from ai_core.schemas.progress import ProgressRecord, ProgressSummary


class ProgressEngine:
    """Deterministic progress summary; persist source records in the main backend."""

    def summarize(self, records: list[ProgressRecord], language: str = "ar") -> ProgressSummary:
        total = sum(r.total_questions for r in records)
        correct = sum(r.correct_answers for r in records)
        ratio = correct / total if total else 0
        topics = sorted({topic for r in records for topic in r.topics_to_review})
        if language == "ar":
            summary = f"أجبت إجابة صحيحة عن {correct} من {total} سؤالاً."
            strengths = ["تتقدم في الدروس التي تدربت عليها."] if ratio >= 0.7 else []
            recommendations = [f"راجع: {t}" for t in topics]
            next_step = "انتقل إلى درس جديد." if ratio >= 0.8 else "أعد مراجعة النقاط التي تحتاج إلى تدريب."
        else:
            summary = f"You answered {correct} out of {total} questions correctly."
            strengths = ["You are making progress in the lessons you practiced."] if ratio >= 0.7 else []
            recommendations = [f"Review: {t}" for t in topics]
            next_step = "Move to a new lesson." if ratio >= 0.8 else "Review the topics that need more practice."
        return ProgressSummary(
            summary=summary, strengths=strengths,
            practice_recommendations=recommendations, suggested_next_step=next_step
        )
