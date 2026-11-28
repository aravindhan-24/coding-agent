"""The language model: a client behind a small protocol, and the prompts."""
from .client import LLM, OllamaLLM

__all__ = ["LLM", "OllamaLLM"]
