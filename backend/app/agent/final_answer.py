NO_ANSWER_MESSAGE = (
    "I searched, but couldn't put together a final answer. "
    "Please try again, or ask something more specific."
)


def require_answer(verdict: dict, last_message: dict) -> dict:
    """Block the reply when the loop ended without an answer: the step limit was
    reached while the model was still searching (the last message is then a raw tool
    result), or the model returned blank text.
    """
    has_answer = last_message["role"] == "assistant" and (last_message["content"] or "").strip()
    if verdict["blocked"] or has_answer:
        return verdict
    return {**verdict, "blocked": True, "reason": "no_answer", "message": NO_ANSWER_MESSAGE}
