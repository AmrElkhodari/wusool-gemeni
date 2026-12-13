from ai_core.schemas.assessment import EvaluationResponse


class FeedbackEngine:
    """Formats validated assessment results into student-friendly feedback."""

    def render(self, result: EvaluationResponse, language: str) -> str:
        if language == "ar":
            if result.needs_clarification:
                return result.explanation
            prefix = "أحسنت المحاولة! " if not result.is_correct else "رائع! "
            return prefix + result.explanation
        if result.needs_clarification:
            return result.explanation
        prefix = "Good effort! " if not result.is_correct else "Great job! "
        return prefix + result.explanation
