"""Run the repo's tests with pytest and describe the outcome."""
import os
import re
import subprocess
import sys
from dataclasses import dataclass

from .repo import Repo

EXIT_OK = 0
EXIT_NO_TESTS = 5

_FILTER_WORDS = re.compile(r"\bfor\s+/?([\w-]+)", re.I)   # "...for login"


@dataclass(frozen=True)
class RunResult:
    code: int | None   # pytest's exit code; None if it timed out
    output: str

    @property
    def passed(self) -> bool:
        return self.code == EXIT_OK

    @property
    def failed(self) -> bool:
        """Tests ran and something is wrong (not a pass, timeout or empty run)."""
        return self.code not in (EXIT_OK, None, EXIT_NO_TESTS)

    @property
    def nothing_to_fix(self) -> bool:
        return self.code is None or self.code == EXIT_NO_TESTS


def build_command(repo: Repo, task: str) -> list[str]:
    """The pytest command for a task like "run tests/test_users.py" or
    "run the tests for login"."""
    cmd = [sys.executable, "-m", "pytest", "-v", "--tb=short", "-x"]
    named = [p for p in repo.find_mentioned(task)
             if os.path.basename(p).startswith("test_")]
    cmd += named
    keyword = _FILTER_WORDS.search(task)
    if keyword and not named:
        cmd += ["-k", keyword.group(1)]
    return cmd


def run(cmd: list[str], cwd: str, timeout: int) -> RunResult:
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return RunResult(None, f"Error: pytest timed out after {timeout}s")
    return RunResult(done.returncode, (done.stdout + done.stderr).strip())
