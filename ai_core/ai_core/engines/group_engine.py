from ai_core.prompts.group import group_prompt
from ai_core.schemas.group import GroupModerationRequest, GroupModerationResponse
from ai_core.services.context_builder import (
    build_system,
    curriculum_block,
    resolve_curriculum_context,
)
from ai_core.services.rag_service import RAGRetriever
from ai_core.services.response_parser import generate_response


class GroupEngine:
    def __init__(self, llm, rag: RAGRetriever | None = None):
        self.llm = llm
        self.rag = rag

    async def moderate(self, request: GroupModerationRequest) -> GroupModerationResponse:
        # Peer invitation is restricted by backend-provided opt-in and demonstrated knowledge.
        eligible = [
            p for p in request.participants
            if p.participant_id != request.latest_speaker_id
            and p.opted_in_to_explain and p.demonstrated_topic_strength
        ]
        lang = request.language
        context_text = request.textbook_context
        sources = []
        if not request.conversation_practice or request.use_rag:
            context_text, sources = await resolve_curriculum_context(
                rag=self.rag,
                provided_context=context_text,
                use_rag=request.use_rag,
                query=f"{request.lesson_title} {request.current_question} {request.latest_student_answer}",
                subject=request.subject,
                grade=request.grade,
                language=lang,
                lesson_title=request.lesson_title,
                top_k=request.rag_top_k,
            )
        members = {p.participant_id: p.display_name for p in request.participants}
        latest_name = members.get(request.latest_speaker_id, request.latest_speaker_id)
        system = [
            build_system(lang, group_prompt(lang)),
            f"Participants (ID to name): {members}",
            f"Eligible peer IDs: {[p.participant_id for p in eligible]}. Use only these IDs for invitations.",
            f"Write moderator_message in {'Arabic' if lang == 'ar' else 'English'}.",
            "Answer the latest speaker's message directly. Use earlier turns to resolve references, "
            "and do not respond again to an earlier message.",
            "Return JSON with moderator_message, action, invited_participant_id, and a short reason.",
        ]
        if context_text:
            system.append(curriculum_block(request.subject, request.lesson_title, context_text[:6000]))
        if request.conversation_practice:
            system.append(
                "This is conversational practice. Respond briefly to the topic the latest speaker brings up. "
                "The conversation history records what each child said. "
                "If the latest speaker asks about something already shared in the room, "
                "answer with that detail directly and attribute it to the correct child. "
                "Do not ask a child to repeat an answer that is already in the conversation. "
                "Ask at most one follow-up when it helps."
            )
        if request.current_question:
            system.append(f"Practice question already asked: {request.current_question}")
        history = [
            turn if "role" in turn else {
                "role": "assistant" if turn.get("speaker") == "Wusool AI" else "user",
                "content": f"{turn.get('speaker', 'Student')}: {turn.get('text', '')}",
            }
            for turn in request.conversation_history
        ]
        result = await generate_response(
            self.llm, GroupModerationResponse, "\n\n".join(system),
            f"{latest_name} ({request.latest_speaker_id}): {request.latest_student_answer}",
            history=history,
        )
        if result.invited_participant_id and result.invited_participant_id not in {
            p.participant_id for p in eligible
        }:
            result.invited_participant_id = None
            result.action = "explain"
            result.reason = "Invitation rejected because the peer was not eligible."
        if sources:
            result.retrieved_sources = sources
        return result
