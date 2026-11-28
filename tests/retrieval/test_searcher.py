"""Searching the embedding index (the embedding model is faked: see conftest)."""
import numpy as np
import pytest

from code_agent.retrieval import Hit, IndexNotFoundError, indexer, searcher


def test_top_hits_ranks_by_score_and_limits_k():
    items = [{"file": f"f{i}.py", "line": i, "text": f"t{i}"} for i in range(4)]
    hits = searcher.top_hits(items, np.array([0.1, 0.9, 0.5, 0.7]), k=2)
    assert hits == [Hit("f1.py", 1, "t1", 0.9), Hit("f3.py", 3, "t3", 0.7)]


def test_cosine_scores_prefers_the_closest_direction():
    matrix = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
    scores = searcher.cosine_scores(matrix, np.array([2.0, 0.0]))
    assert list(np.argsort(-scores)) == [0, 2, 1]
    assert scores[0] == pytest.approx(1.0)


def test_search_returns_hits_for_the_query(make_repo, fake_embed):
    repo = make_repo({"short.py": "a\n", "long.py": "x = 1\n" * 3})
    indexer.build_index(repo.root, repo.index_path, "m")
    hits = searcher.search("query", repo.index_path, "m", k=1)
    assert len(hits) == 1 and isinstance(hits[0], Hit)
    assert fake_embed[-1][1] == "search_query: query"


def test_search_on_an_empty_index_returns_nothing(tmp_path, fake_embed):
    path = tmp_path / "index.json"
    path.write_text("[]")
    assert searcher.search("q", str(path), "m") == []
    assert fake_embed == []     # no embedding call wasted


def test_a_missing_index_explains_how_to_build_it(tmp_path):
    with pytest.raises(IndexNotFoundError, match="code_agent index"):
        searcher.load_index(str(tmp_path / "index.json"))
