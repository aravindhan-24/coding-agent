"""Semantic search over the embedding index."""
import json
from dataclasses import dataclass

import numpy as np
import ollama


@dataclass(frozen=True)
class Hit:
    file: str
    line: int
    text: str
    score: float


class IndexNotFoundError(FileNotFoundError):
    """The repo hasn't been indexed yet."""


def load_index(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        raise IndexNotFoundError(
            f"no index at {path}. Build it with: python -m code_agent index <repo>"
        ) from None


def cosine_scores(matrix: np.ndarray, query: np.ndarray) -> np.ndarray:
    """Cosine similarity of each row of `matrix` against `query`."""
    return matrix @ query / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query))


def top_hits(items: list[dict], scores: np.ndarray, k: int) -> list[Hit]:
    order = np.argsort(-scores)[:k]
    return [Hit(items[i]["file"], items[i]["line"], items[i]["text"],
                float(scores[i])) for i in order]


def search(query: str, index_path: str, embed_model: str, k: int = 5) -> list[Hit]:
    items = load_index(index_path)
    if not items:
        return []
    embedded = ollama.embed(model=embed_model, input=f"search_query: {query}")
    matrix = np.array([item["embedding"] for item in items])
    scores = cosine_scores(matrix, np.array(embedded["embeddings"][0]))
    return top_hits(items, scores, k)


class IndexSearcher:
    """Callable `(query, k) -> hits` bound to one repo's index."""

    def __init__(self, index_path: str, embed_model: str) -> None:
        self._index_path = index_path
        self._embed_model = embed_model

    def __call__(self, query: str, k: int) -> list[Hit]:
        return search(query, self._index_path, self._embed_model, k)
