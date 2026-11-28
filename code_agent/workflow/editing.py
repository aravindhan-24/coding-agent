"""Propose a file edit as a diff, and write it to disk with a rollback copy."""
import difflib
import os
import re
import shutil
from dataclasses import dataclass

from ..llm import LLM
from ..llm.prompts import EDIT_PROMPT
from ..workspace import Repo

NEW_FILE_MARKER = "(new file)"
REMOVAL_WARNING_RATIO = 0.3   # warn if more than 30% of existing lines go

_FENCED_BLOCK = re.compile(r"```(?:\w+)?\n(.*?)```", re.S)


@dataclass(frozen=True)
class Proposal:
    path: str
    new: str
    diff: str
    warning: str | None = None

    @property
    def is_noop(self) -> bool:
        return not self.diff


def strip_fences(text: str) -> str:
    """The code inside a ``` fence if the model added one, else the text."""
    match = _FENCED_BLOCK.search(text)
    return (match.group(1) if match else text).strip("\n") + "\n"


def make_diff(path: str, old: str, new: str) -> str:
    return "".join(difflib.unified_diff(
        old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}"))


def removal_warning(old: str, diff: str) -> str | None:
    """A warning if the diff deletes a large share of an existing file."""
    removed = sum(1 for line in diff.splitlines()
                  if line.startswith("-") and not line.startswith("---"))
    total = max(len(old.splitlines()), 1)
    if old and removed / total > REMOVAL_WARNING_RATIO:
        return f"WARNING: {removed} of {total} existing lines removed"
    return None


class Editor:
    """Asks the model for edits and applies approved ones."""

    def __init__(self, repo: Repo, llm: LLM) -> None:
        self._repo = repo
        self._llm = llm
        self._backed_up: set[str] = set()   # files already backed up this session

    def propose(self, path: str, what: str, task: str) -> Proposal:
        """Ask the model for the new content of `path`; raises ValueError if
        the path is outside the repo."""
        full = self._repo.safe_path(path)
        is_new = not os.path.exists(full)
        old = "" if is_new else self._read(full)
        prompt = EDIT_PROMPT.format(
            task=task, path=path, what=what,
            current=NEW_FILE_MARKER if is_new else old)
        new = strip_fences(self._llm.complete(prompt))
        diff = make_diff(path, old, new)
        return Proposal(path, new, diff, removal_warning(old, diff))

    def apply(self, path: str, new: str) -> None:
        full = self._repo.safe_path(path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        self._backup_once(full)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(new)

    @staticmethod
    def _read(full: str) -> str:
        with open(full, encoding="utf-8") as fh:
            return fh.read()

    def _backup_once(self, full: str) -> None:
        """Back up only the first time per session, so fix attempts don't
        overwrite the original with a broken version."""
        if os.path.exists(full) and full not in self._backed_up:
            shutil.copy(full, full + ".bak")
            self._backed_up.add(full)
