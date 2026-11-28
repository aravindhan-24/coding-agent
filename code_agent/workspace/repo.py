"""Repository access: path safety, file discovery and tree display."""
import os
import re
from collections.abc import Iterator

from ..config import INDEX_FILENAME, SKIP_DIRS, STATE_DIR

_PATH_TOKEN = re.compile(r"[\w./-]+\.\w+")   # app/main.py
_NAME_TOKEN = re.compile(r"[\w-]+\.\w+")     # main.py
_HIDDEN_SUFFIXES = (".bak",)                 # rollback copies aren't listed


class PathEscapeError(ValueError):
    """A path resolved to somewhere outside the repository."""


class Repo:
    """A directory the agent is allowed to read and modify."""

    def __init__(self, root: str) -> None:
        self.root = os.path.realpath(os.path.expanduser(root))

    @property
    def index_path(self) -> str:
        return os.path.join(self.root, STATE_DIR, INDEX_FILENAME)

    # ----- paths -----

    def safe_path(self, rel: str) -> str:
        """Resolve a repo-relative path, refusing anything outside the repo."""
        full = os.path.realpath(os.path.join(self.root, rel))
        if full != self.root and not full.startswith(self.root + os.sep):
            raise PathEscapeError(f"path escapes repo: {rel}")
        return full

    def exists(self, rel: str) -> bool:
        return os.path.exists(os.path.join(self.root, rel))

    def read(self, rel: str) -> str:
        with open(self.safe_path(rel), encoding="utf-8") as fh:
            return fh.read()

    # ----- discovery -----

    def iter_files(self) -> Iterator[str]:
        """Repo-relative file paths in a stable order, skipping caches/VCS."""
        for dirpath, dirs, files in os.walk(self.root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                yield os.path.relpath(os.path.join(dirpath, name), self.root)

    def find_mentioned(self, task: str) -> list[str]:
        """Files named in the task ('app/main.py' or just 'main.py')."""
        found = self._explicit_paths(task)
        for rel in self._by_basename(task):
            if rel not in found:
                found.append(rel)
        return found

    def _explicit_paths(self, task: str) -> list[str]:
        found: list[str] = []
        for token in _PATH_TOKEN.findall(task):
            rel = os.path.normpath(token)
            if rel not in found and self._is_file(rel):
                found.append(rel)
        return found

    def _is_file(self, rel: str) -> bool:
        try:
            return os.path.isfile(self.safe_path(rel))
        except PathEscapeError:
            return False

    def _by_basename(self, task: str) -> list[str]:
        names = set(_NAME_TOKEN.findall(task))
        if not names:
            return []
        return [rel for rel in self.iter_files()
                if os.path.basename(rel) in names]

    # ----- display -----

    def render_tree(self, changed: set[str]) -> str:
        lines = ["", "Current files (* = changed this task):"]
        for rel in self.iter_files():
            if rel.endswith(_HIDDEN_SUFFIXES):
                continue
            mark = "*" if rel in changed else " "
            lines.append(f"  {mark} {rel}")
        return "\n".join(lines) + "\n"
