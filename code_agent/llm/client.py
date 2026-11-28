"""The language-model client. Everything else depends on the `LLM` protocol,
so tests (or another backend) can swap it out."""
from typing import Protocol

import ollama

from ..config import Config


class LLM(Protocol):
    def complete(self, prompt: str, *, json_mode: bool = False) -> str:
        """Return the model's reply to a single user prompt."""


class OllamaLLM:
    """Deterministic (temperature 0) chat completions via a local Ollama."""

    def __init__(self, config: Config) -> None:
        self._config = config

    def complete(self, prompt: str, *, json_mode: bool = False) -> str:
        extra = {"format": "json"} if json_mode else {}
        response = ollama.chat(
            model=self._config.code_model,
            messages=[{"role": "user", "content": prompt}],
            options={"num_ctx": self._config.num_ctx, "temperature": 0},
            keep_alive=self._config.keep_alive,
            **extra,
        )
        return response["message"]["content"]
