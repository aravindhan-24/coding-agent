"""Shared fixtures: temp repos, a scripted agent, scripted user input, fake embeddings."""
import builtins
import textwrap

import pytest

from code_agent.retrieval import indexer, searcher
from code_agent.workflow import Agent
from code_agent.workspace import Repo


@pytest.fixture
def make_repo(tmp_path):
    """Write {relative path: source} into a temp dir and return a Repo."""
    def _make(files=None):
        for rel, body in (files or {}).items():
            path = tmp_path / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(textwrap.dedent(body))
        return Repo(str(tmp_path))
    return _make


@pytest.fixture
def make_agent():
    """An Agent that never touches Ollama: scripted model, no search, no index."""
    def _make(repo, llm):
        return Agent(repo, llm=llm, searcher=lambda query, k: [],
                     indexer=lambda: 0)
    return _make


@pytest.fixture
def answers(monkeypatch):
    """Queue of replies to input(). Fails on an unexpected prompt, and on
    answers the code never asked for."""
    queue = []

    def fake_input(prompt=""):
        assert queue, f"unexpected prompt: {prompt!r}"
        return queue.pop(0)

    monkeypatch.setattr(builtins, "input", fake_input)
    yield queue
    assert not queue, f"unused answers: {queue}"


@pytest.fixture
def fake_embed(monkeypatch):
    """Replace ollama.embed: each text embeds to [len(text), 1]. Records calls."""
    calls = []

    def embed(model, input):
        calls.append((model, input))
        texts = [input] if isinstance(input, str) else input
        return {"embeddings": [[float(len(t)), 1.0] for t in texts]}

    monkeypatch.setattr(indexer.ollama, "embed", embed)
    monkeypatch.setattr(searcher.ollama, "embed", embed)
    return calls
