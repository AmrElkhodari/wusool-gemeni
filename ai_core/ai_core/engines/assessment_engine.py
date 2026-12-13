from ai_core.prompts.assessment import evaluation_prompt, quiz_prompt
from ai_core.schemas.assessment import (
    EvaluateAnswerRequest,
    EvaluationResponse,
    QuizGenerateRequest,
    QuizResponse,
)
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.llm_service import LLMError
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import generate_response


class AssessmentEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def generate_quiz(self, request: QuizGenerateRequest) -> QuizResponse:
        lang = request.student.language
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=request.lesson_title,
            subject=request.subject,
            grade=request.student.grade,
            language=lang,
            lesson_title=request.lesson_title,
            top_k=request.rag_top_k,
        )
        prompt = (
            f"{curriculum_block(request.subject, request.lesson_title, context_text)}\n"
            f"GRADE: {request.student.grade}\n"
            f"NUMBER OF QUESTIONS: {request.number_of_questions}\n"
            f"DIFFICULTY: {request.difficulty}\n"
            "Return JSON with title, instructions, and questions. Each question must contain "
            "question_id (string like 'q1'), question, "
            "question_type ('multiple_choice' | 'short_answer' | 'true_false'), "
            "choices, expected_answer, explanation, points (1..5). Keep each explanation brief."
        )
        if request.previous_explanation:
            prompt += f"\nEARLIER LESSON EXPLANATION:\n{request.previous_explanation[:5000]}"
        # Large quizzes need room for both the question text and the JSON fields.
        result = await generate_response(
            self.llm, QuizResponse, build_system(lang, quiz_prompt(lang)), prompt,
            min_output_tokens=256 * request.number_of_questions,
        )
        if len(result.questions) != request.number_of_questions:
            raise LLMError("Quiz generator returned an unexpected number of questions.")
        if sources:
            result.retrieved_sources = sources
        return result

    async def evaluate(self, request: EvaluateAnswerRequest) -> EvaluationResponse:
        # A low-confidence voice transcription is not a wrong answer.
        if request.speech_confidence is not None and request.speech_confidence < 0.65:
            return EvaluationResponse(
                is_correct=False, score=0, understanding_level="unclear",
                identified_mistake=None,
                explanation=("لم أسمع الإجابة بوضوح. هل يمكنك تكرارها؟" if request.student.language == "ar"
                             else "I could not hear that clearly. Could you repeat your answer?"),
                hint=None, recommended_action="clarify", needs_clarification=True
            )

        deterministic = self._simple_numeric_check(request)
        if deterministic is not None:
            return deterministic

        lang = request.student.language
        context_text, sources = await resolve_curriculum_context(
            rag=self.rag,
            provided_context=request.textbook_context,
            use_rag=request.use_rag,
            query=f"{request.lesson_title} {request.question}",
            subject=request.subject,
            grade=request.student.grade,
            language=lang,
            lesson_title=request.lesson_title,
            top_k=request.rag_top_k,
        )
        prompt = (
            f"{curriculum_block(request.subject, request.lesson_title, context_text)}\n"
            f"GRADE: {request.student.grade}\nQUESTION: {request.question}\n"
            f"EXPECTED ANSWER: {request.expected_answer}\n"
            f"STUDENT ANSWER: {request.student_answer}\n"
            f"QUESTION TYPE: {request.question_type}\nCHOICES: {request.choices}\n"
            f"POINTS: {request.points}\n"
            "Return JSON with is_correct, score (0..1), "
            "understanding_level ('excellent' | 'good' | 'partial' | 'needs_support' | 'unclear'), "
            "identified_mistake, explanation, hint, "
            "recommended_action ('continue' | 'retry' | 'clarify' | 'review_lesson'), "
            "needs_clarification."
        )
        result = await generate_response(
            self.llm, EvaluationResponse, build_system(lang, evaluation_prompt(lang)), prompt,
        )
        if sources:
            result.retrieved_sources = sources
        return result

    @staticmethod
    def _simple_numeric_check(request: EvaluateAnswerRequest):
        if request.subject != "mathematics" or request.question_type != "short_answer":
            return None
        expected = request.expected_answer.strip().replace(",", ".")
        answer = request.student_answer.strip().replace(",", ".")
        try:
            expected_num = float(expected)
            answer_num = float(answer)
        except ValueError:
            return None
        correct = abs(expected_num - answer_num) < 1e-9
        if correct:
            msg = ("إجابة صحيحة! أحسنت. هذا يطابق الناتج المطلوب." if request.student.language == "ar"
                   else "Correct! Well done. Your answer matches the expected result.")
            return EvaluationResponse(
                is_correct=True, score=1, understanding_level="excellent",
                explanation=msg, recommended_action="continue"
            )
        msg = ("محاولة جيدة. لنراجع خطوات الحل معاً." if request.student.language == "ar"
               else "Good try. Let's review the steps together.")
        return EvaluationResponse(
            is_correct=False, score=0, understanding_level="needs_support",
            identified_mistake="The numeric answer does not match the expected result.",
            explanation=msg, hint=("راجع عملية الحساب خطوة خطوة." if request.student.language == "ar"
                                   else "Check the calculation one step at a time."),
            recommended_action="retry"
        )
