import pytest

QUESTION = "What deployment modes does Nimbus support?"


def ask(client, message=QUESTION, history=()):
    res = client.post("/api/chat", json={"message": message, "history": list(history)})
    assert res.status_code == 200
    return res.json()


def test_grounded_answer_comes_with_its_evidence(client, llm):
    llm.search("Nimbus supports three deployment modes")
    llm.answer("Managed Cloud, Self-Hosted and Hybrid.")

    data = ask(client)

    assert data["reply"] == "Managed Cloud, Self-Hosted and Hybrid."
    assert data["trace"]["guardrail"]["blocked"] is False
    assert "deployment.md" in {chunk["source"] for chunk in data["trace"]["retrieved"]}
    assert data["trace"]["tool_calls"] == [
        {"name": "search_docs", "arguments": {"query": "Nimbus supports three deployment modes"}}
    ]
    assert data["summary"]["llm_calls"] == 2
    assert data["summary"]["total_tokens"] == 30


def test_answer_without_a_search_is_refused(client, llm):
    llm.answer("It is sunny.")

    data = ask(client, "What's the weather today?")

    assert data["trace"]["guardrail"]["reason"] == "no_retrieval"
    assert "sunny" not in data["reply"]


def test_answer_from_irrelevant_chunks_is_refused(client, llm):
    llm.search("zebra migration patterns")
    llm.answer("Zebras migrate in spring.")

    data = ask(client, "Where do zebras go?")

    assert data["trace"]["guardrail"]["reason"] == "low_similarity"
    assert "Zebras" not in data["reply"]


def test_running_out_of_steps_gives_a_readable_reply(client, llm):
    for _ in range(4):
        llm.search("Nimbus supports three deployment modes")

    data = ask(client)

    assert not data["reply"].startswith("[")  # used to be the raw JSON search results
    assert "try" in data["reply"].lower()
    assert data["trace"]["guardrail"]["blocked"] is True
    assert data["trace"]["guardrail"]["reason"] == "no_answer"


@pytest.mark.parametrize("empty", [None, "", "  "])
def test_empty_model_answer_gives_a_readable_reply(client, llm, empty):
    llm.search("Nimbus supports three deployment modes")
    llm.answer(empty)

    data = ask(client)

    assert data["reply"] and data["reply"].strip()
    assert data["trace"]["guardrail"]["reason"] == "no_answer"
