import uuid

import pytest

RESUME = "Asha Example\n\nBackend engineer at Acme, building payment services in Python.\n\nStudied physics."


@pytest.fixture
def headers():
    return {"X-Session-Id": str(uuid.uuid4())}


@pytest.fixture
def uploaded(client, headers):
    res = client.post("/api/resume/text", json={"text": RESUME}, headers=headers)
    assert res.json() == {"status": "ok", "chunks": 3}
    return headers


def ask(client, headers, message):
    res = client.post("/api/resume/chat", json={"message": message}, headers=headers)
    assert res.status_code == 200
    return res.json()


def test_chat_before_upload_asks_for_a_resume(client, headers):
    data = ask(client, headers, "Where do they work?")
    assert "Upload your resume" in data["reply"]
    assert data["trace"] is None


def test_follow_up_remembers_the_conversation_but_gets_its_own_trace(client, llm, uploaded):
    llm.search("backend engineer Acme", tool="search_resume")
    llm.answer("They work at Acme.")
    llm.search("studied physics", tool="search_resume")
    llm.answer("They studied physics.")

    ask(client, uploaded, "Where do they work?")
    second = ask(client, uploaded, "And what did they study?")

    assert "They work at Acme." in [m["content"] for m in llm.requests[-1]]
    assert [tc["arguments"]["query"] for tc in second["trace"]["tool_calls"]] == ["studied physics"]


def test_one_session_cannot_see_another_sessions_resume(client, uploaded):
    other = {"X-Session-Id": str(uuid.uuid4())}
    assert client.get("/api/session", headers=uploaded).json()["has_resume"] is True
    assert client.get("/api/session", headers=other).json()["has_resume"] is False


def test_clearing_removes_resume_and_memory(client, llm, uploaded):
    llm.search("backend engineer Acme", tool="search_resume")
    llm.answer("They work at Acme.")
    ask(client, uploaded, "Where do they work?")

    client.delete("/api/session", headers=uploaded)
    assert client.get("/api/session", headers=uploaded).json()["has_resume"] is False

    client.post("/api/resume/text", json={"text": RESUME}, headers=uploaded)
    llm.search("physics", tool="search_resume")
    llm.answer("Physics.")
    ask(client, uploaded, "What did they study?")
    assert "They work at Acme." not in [m["content"] for m in llm.requests[-1]]


def test_running_out_of_steps_gives_a_readable_reply(client, llm, uploaded):
    for _ in range(4):
        llm.search("backend engineer Acme", tool="search_resume")

    data = ask(client, uploaded, "Where do they work?")

    assert not data["reply"].startswith("[")
    assert data["trace"]["guardrail"]["reason"] == "no_answer"
