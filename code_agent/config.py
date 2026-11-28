"""Settings shared across the agent."""
from dataclasses import dataclass

# Directories never read, indexed, listed or searched for named files.
SKIP_DIRS = frozenset({
    ".git", ".venv", "venv", "__pycache__", "node_modules",
    ".pytest_cache", ".code_agent",
})
INDEXED_EXTENSIONS = frozenset({".py", ".md", ".txt", ".toml", ".ini"})

# Per-repo agent state (the embedding index) lives in <repo>/.code_agent/.
STATE_DIR = ".code_agent"
INDEX_FILENAME = "index.json"


@dataclass(frozen=True)
class Config:
    code_model: str = "qwen3-coder:30b"
    embed_model: str = "nomic-embed-text"
    num_ctx: int = 8192
    keep_alive: str = "10m"           # don't reload the model between calls

    max_fix_attempts: int = 2         # compile-fix attempts per file
    max_fix_rounds: int = 3           # test-fix rounds per task
    max_named_files: int = 4          # cap full-file context so num_ctx isn't blown
    plan_retries: int = 2             # extra tries when the plan isn't valid JSON
    search_hits: int = 6              # index chunks added to the planning context

    pytest_timeout: int = 120         # seconds
    output_tail: int = 3000           # chars of pytest output fed back to the model
