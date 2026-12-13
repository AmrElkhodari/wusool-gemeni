from ai_core.prompts.accessibility import accessibility_prompt
from ai_core.schemas.accessibility import AccessibilityRequest, AccessibilityResponse
from ai_core.services.context_builder import build_system
from ai_core.services.response_parser import generate_response


class AccessibilityEngine:
    def __init__(self, llm):
        self.llm = llm

    async def adapt(self, request: AccessibilityRequest) -> AccessibilityResponse:
        lang = request.student.language
        prompt = (
            f"GRADE: {request.student.grade}\n"
            f"LEARNING PREFERENCES: {request.student.learning_preferences}\n"
            f"ACCESSIBILITY NEEDS: {request.student.accessibility_needs}\n"
            f"CONTENT TYPE: {request.content_type}\nCONTENT: {request.content}\n"
            "Return JSON with adapted_content and changes_made."
        )
        return await generate_response(
            self.llm, AccessibilityResponse, build_system(lang, accessibility_prompt(lang)), prompt,
        )
