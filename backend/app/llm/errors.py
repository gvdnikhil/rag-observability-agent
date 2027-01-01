import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """The LLM provider failed. `str(error)` is safe to show to the user."""

    def __init__(self, message: str, status: int = 503):
        super().__init__(message)
        self.status = status


def _wait(retry_after: str | None) -> str:
    try:
        seconds = float(retry_after or "")
    except ValueError:
        return "in a minute"
    if seconds > 3600:
        return "later today"
    if seconds > 90:
        return f"in about {round(seconds / 60)} minutes"
    return f"in {max(1, round(seconds))} seconds"


def from_provider(error: Exception, status: int | None, retry_after: str | None = None) -> LLMError:
    """Turn a provider SDK's error into an LLMError. Only its type and status are logged,
    because the provider's own text can include part of the API key or the conversation.
    """
    logger.error("LLM provider call failed: %s (status=%s)", type(error).__name__, status)
    if status == 429:
        return LLMError(f"The AI model has reached its usage limit. Please try again {_wait(retry_after)}.", 429)
    if status in (401, 403, 404):
        return LLMError("The AI model isn't set up correctly on the server, so it can't answer right now.")
    if status is not None and 400 <= status < 500:
        return LLMError("The AI model couldn't process that question. Please try again or rephrase it.", 502)
    return LLMError("The AI model isn't responding. Please try again in a moment.")


async def _respond(request: Request, error: LLMError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=error.status)


def register(app: FastAPI) -> None:
    app.add_exception_handler(LLMError, _respond)
