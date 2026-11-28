"""Semantic code search: build an embedding index of a repo, then query it."""
from .indexer import build_index
from .searcher import Hit, IndexNotFoundError, IndexSearcher, search

__all__ = ["Hit", "IndexNotFoundError", "IndexSearcher", "build_index", "search"]
