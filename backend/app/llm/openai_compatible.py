import json

from openai import OpenAI, OpenAIError

from .base import LLMProvider, LLMResponse, ToolCall
from .errors import LLMError, from_provider

# The SDK's defaults (10 minutes, 2 retries) would leave someone watching "thinking" for far too long.
TIMEOUT_SECONDS = 30
MAX_RETRIES = 1


class OpenAICompatibleProvider(LLMProvider):
    """Works for any provider that speaks the OpenAI chat-completions API:
    Groq, OpenAI itself, and most other OpenAI-compatible free/paid endpoints.
    """

    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self.client = OpenAI(
            api_key=api_key, base_url=base_url, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES
        )
        self.model = model

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> LLMResponse:
        kwargs: dict = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = tools

        try:
            completion = self.client.chat.completions.create(**kwargs)
        except OpenAIError as e:
            response = getattr(e, "response", None)
            retry_after = response.headers.get("retry-after") if response is not None else None
            raise from_provider(e, getattr(e, "status_code", None), retry_after) from e
        choice = completion.choices[0].message

        tool_calls = []
        for tc in choice.tool_calls or []:
            try:
                arguments = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError as e:
                raise LLMError("The AI model gave an unreadable response. Please try again.", 502) from e
            tool_calls.append(ToolCall(id=tc.id, name=tc.function.name, arguments=arguments))

        usage = None
        if completion.usage:
            usage = {
                "prompt_tokens": completion.usage.prompt_tokens,
                "completion_tokens": completion.usage.completion_tokens,
            }

        return LLMResponse(content=choice.content, tool_calls=tool_calls, usage=usage)
