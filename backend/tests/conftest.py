"""Runs the real FastAPI app, LangGraph agents and FAISS index with two fakes:
a scripted LLM (no network, no API key) and a word-overlap embedder (no torch
import, no model download). Tests only use the HTTP API, so they don't depend on
how the backend's modules are arranged.
"""

import os
import re
import sys
import types
import zlib

import numpy as np
import pytest

os.environ["LLM_API_KEY"] = "test-key"  # set before the app loads .env, so a real key is never used


class FakeEmbedder:
    DIM = 4096
    STOPWORDS = {"a", "and", "are", "does", "for", "in", "is", "of", "the", "to", "what", "with"}

    def __init__(self, *args, **kwargs):
        pass

    def encode(self, texts, normalize_embeddings=True):
        vectors = np.zeros((len(texts), self.DIM), dtype="float32")
        for row, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                if word not in self.STOPWORDS:
                    vectors[row, zlib.crc32(word.encode()) % self.DIM] = 1
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


_fake_module = types.ModuleType("sentence_transformers")
_fake_module.SentenceTransformer = FakeEmbedder
_fake_module.CrossEncoder = FakeEmbedder
sys.modules["sentence_transformers"] = _fake_module

from app.llm import factory  # noqa: E402
from app.llm.base import LLMProvider, LLMResponse, ToolCall  # noqa: E402


class ScriptedLLM(LLMProvider):
    """Plays back queued turns and records the messages it was sent."""

    def __init__(self):
        self.turns = []
        self.requests = []

    def search(self, query, tool="search_docs"):
        self.turns.append(("search", tool, query))

    def answer(self, text):
        self.turns.append(("answer", text))

    def fail(self, error):
        self.turns.append(("fail", error))

    def chat(self, messages, tools=None):
        self.requests.append([dict(m) for m in messages])
        kind, *args = self.turns.pop(0)
        if kind == "fail":
            raise args[0]
        usage = {"prompt_tokens": 10, "completion_tokens": 5}
        if kind == "search":
            tool, query = args
            call = ToolCall(id=f"call-{len(self.requests)}", name=tool, arguments={"query": query})
            return LLMResponse(content=None, tool_calls=[call], usage=usage)
        return LLMResponse(content=args[0], tool_calls=[], usage=usage)


_llm = ScriptedLLM()
factory.get_provider = lambda: _llm  # patched before app.main builds the agents

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
def llm():
    _llm.turns.clear()
    _llm.requests.clear()
    return _llm


@pytest.fixture
def client():
    return TestClient(app)
