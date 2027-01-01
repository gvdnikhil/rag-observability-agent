import uuid

import httpx
import pytest
from openai import OpenAI

from google.api_core.exceptions import ResourceExhausted

from app.llm import gemini_provider
from app.llm.errors import LLMError
from app.llm.openai_compatible import OpenAICompatibleProvider

ORIGIN = {"Origin": "http://localhost:5173"}


def provider_returning(*args, **kwargs):
    """The real provider and OpenAI SDK, with the network replaced by one fixed response."""
    provider = OpenAICompatibleProvider(api_key="test", model="m", base_url="http://llm.test")
    transport = httpx.MockTransport(lambda request: httpx.Response(*args, **kwargs))
    provider.client = OpenAI(
        api_key="test", base_url="http://llm.test", max_retries=0, http_client=httpx.Client(transport=transport)
    )
    return provider


@pytest.mark.parametrize(
    "status, headers, shown, expected",
    [
        (429, {"retry-after": "12"}, 429, "in 12 seconds"),
        (429, {"retry-after": "600"}, 429, "in about 10 minutes"),
        (429, {"retry-after": "40000"}, 429, "later today"),
        (429, {}, 429, "in a minute"),
        (401, {}, 503, "isn't set up correctly"),
        (400, {}, 502, "rephrase"),
        (500, {}, 503, "isn't responding"),
    ],
)
def test_provider_errors_become_safe_messages(status, headers, shown, expected):
    secret = {"error": {"message": "Incorrect API key provided: sk-secret"}}
    with pytest.raises(LLMError, match=expected) as caught:
        provider_returning(status, headers=headers, json=secret).chat([{"role": "user", "content": "hi"}])
    assert caught.value.status == shown
    assert "sk-secret" not in str(caught.value)


def test_no_connection_to_the_provider():
    def refuse(request):
        raise httpx.ConnectError("refused")

    provider = provider_returning(200)
    provider.client = OpenAI(
        api_key="test",
        base_url="http://llm.test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(refuse)),
    )
    with pytest.raises(LLMError, match="isn't responding"):
        provider.chat([{"role": "user", "content": "hi"}])


def test_tool_call_with_broken_json():
    call = {"id": "1", "type": "function", "function": {"name": "search_docs", "arguments": '{"query": '}}
    message = {"role": "assistant", "content": None, "tool_calls": [call]}
    body = {"id": "1", "object": "chat.completion", "created": 1, "model": "m"}
    body["choices"] = [{"index": 0, "finish_reason": "tool_calls", "message": message}]
    with pytest.raises(LLMError, match="unreadable"):
        provider_returning(200, json=body).chat([{"role": "user", "content": "hi"}])


def test_browser_can_read_the_reason(client, llm):
    llm.fail(LLMError("The AI model has reached its usage limit.", 429))
    res = client.post("/api/chat", json={"message": "hi"}, headers=ORIGIN)
    assert res.status_code == 429
    assert res.json() == {"detail": "The AI model has reached its usage limit."}
    assert res.headers["access-control-allow-origin"] == ORIGIN["Origin"]


def test_resume_chat_works_again_after_a_failure(client, llm):
    headers = {"X-Session-Id": str(uuid.uuid4())}
    client.post("/api/resume/text", json={"text": "Backend engineer at Acme."}, headers=headers)
    ask = lambda: client.post("/api/resume/chat", json={"message": "Where do they work?"}, headers=headers)  # noqa: E731

    llm.search("backend engineer Acme", tool="search_resume")
    llm.fail(LLMError("The AI model isn't responding."))
    assert ask().status_code == 503

    llm.search("backend engineer Acme", tool="search_resume")
    llm.answer("They work at Acme.")
    retried = ask().json()
    assert retried["reply"] == "They work at Acme."
    assert len(retried["trace"]["tool_calls"]) == 1


def test_gemini_errors_use_the_same_messages(monkeypatch):
    def out_of_quota(self, *args, **kwargs):
        raise ResourceExhausted("quota details")

    monkeypatch.setattr(gemini_provider.genai.ChatSession, "send_message", out_of_quota)
    provider = gemini_provider.GeminiProvider(api_key="test", model="gemini-2.0-flash")
    with pytest.raises(LLMError, match="usage limit") as caught:
        provider.chat([{"role": "user", "content": "hi"}])
    assert caught.value.status == 429
