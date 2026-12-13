from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from ai_core.services.llm_service import GeminiService, LLMError, LLMService, OllamaService

ResponseModel = TypeVar("ResponseModel", bound=BaseModel)

_QUESTION_TYPE_ALIASES = {
    "multiple_choice": "multiple_choice",
    "mcq": "multiple_choice",
    "choice": "multiple_choice",
    "اختيار من متعدد": "multiple_choice",
    "short_answer": "short_answer",
    "short": "short_answer",
    "open": "short_answer",
    "إجابة قصيرة": "short_answer",
    "اجابة قصيرة": "short_answer",
    "true_false": "true_false",
    "boolean": "true_false",
    "صح أو خطأ": "true_false",
    "صح او خطا": "true_false",
    "صواب وخطأ": "true_false",
}

_GROUP_ACTION_ALIASES = {
    "acknowledge": "acknowledge",
    "invite_peer": "invite_peer",
    "invite": "invite_peer",
    "explain": "explain",
    "ask_followup": "ask_followup",
    "followup": "ask_followup",
    "redirect": "redirect",
    "end_turn": "end_turn",
    "end": "end_turn",
}

_EVAL_ACTIONS = {"continue", "retry", "clarify", "review_lesson"}
_UNDERSTANDING_LEVELS = {"excellent", "good", "partial", "needs_support", "unclear"}


def _normalize_payload(schema_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    data = dict(payload)

    if schema_name == "TutorResponse" and isinstance(data.get("ask_question"), str):
        followup = data["ask_question"].strip()
        if followup.endswith(("?", "؟")) and isinstance(data.get("message"), str):
            if followup not in data["message"]:
                data["message"] += f"\n\n{followup}"
            data["ask_question"] = True

    elif schema_name == "QuizResponse" and isinstance(data.get("questions"), list):
        normalized_questions = []
        for idx, q in enumerate(data["questions"], start=1):
            if not isinstance(q, dict):
                normalized_questions.append(q)
                continue
            item = dict(q)
            if "question_id" in item and not isinstance(item["question_id"], str):
                item["question_id"] = str(item["question_id"])
            elif not item.get("question_id"):
                item["question_id"] = f"q{idx}"
            raw_type = str(item.get("question_type", "")).strip().lower()
            if raw_type in _QUESTION_TYPE_ALIASES:
                item["question_type"] = _QUESTION_TYPE_ALIASES[raw_type]
            normalized_questions.append(item)
        data["questions"] = normalized_questions

    elif schema_name == "EvaluationResponse":
        raw_action = str(data.get("recommended_action", "")).strip().lower()
        if raw_action not in _EVAL_ACTIONS:
            if data.get("needs_clarification"):
                data["recommended_action"] = "clarify"
            elif data.get("is_correct"):
                data["recommended_action"] = "continue"
            else:
                data["recommended_action"] = "retry"
        raw_level = str(data.get("understanding_level", "")).strip().lower()
        if raw_level not in _UNDERSTANDING_LEVELS:
            data["understanding_level"] = "excellent" if data.get("is_correct") else "needs_support"

    elif schema_name == "GroupModerationResponse":
        raw_action = str(data.get("action", "")).strip().lower()
        if raw_action in _GROUP_ACTION_ALIASES:
            data["action"] = _GROUP_ACTION_ALIASES[raw_action]

    return data


def validate_response(schema: type[ResponseModel], payload: dict) -> ResponseModel:
    try:
        normalized = _normalize_payload(schema.__name__, payload)
        return schema.model_validate(normalized)
    except ValidationError as exc:
        issues = [(error["loc"], error["type"]) for error in exc.errors(include_input=False)]
        raise LLMError(f"Model response did not match {schema.__name__}: {issues}") from exc


def recent_dialogue(history: list[dict[str, str]], max_chars: int = 6000) -> list[dict[str, str]]:
    """Keep recent messages in order within a separate budget from textbook context."""
    dialogue = []
    for turn in reversed(history):
        role = turn.get("role")
        content = turn.get("content", "").strip()
        if role not in ("user", "assistant") or not content:
            continue
        if len(content) > max_chars:
            break
        dialogue.append({"role": role, "content": content})
        max_chars -= len(content)
    return list(reversed(dialogue))


async def generate_response(
    llm: LLMService,
    schema: type[ResponseModel],
    system: str,
    prompt: str,
    *,
    history: list[dict[str, str]] | None = None,
    min_output_tokens: int = 0,
) -> ResponseModel:
    dialogue = recent_dialogue(history or [])
    if isinstance(llm, (GeminiService, OllamaService)):
        output_schema = schema.model_json_schema()
        # The engines populate citations from retrieval, not from model output.
        output_schema.get("properties", {}).pop("retrieved_sources", None)
        output_schema.get("$defs", {}).pop("RetrievedChunk", None)
        payload = await llm.generate_json(
            system, prompt, history=dialogue, schema=output_schema, min_output_tokens=min_output_tokens,
        )
    else:
        if dialogue:
            transcript = "\n".join(f"{turn['role']}: {turn['content']}" for turn in dialogue)
            prompt = f"Earlier dialogue:\n{transcript}\n\nLatest message:\n{prompt}"
        payload = await llm.generate_json(system, prompt)
    return validate_response(schema, payload)
