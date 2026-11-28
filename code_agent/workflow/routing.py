"""Decide what a task is asking for. Done in plain Python, before the
planner, so the model is never asked whether it should run something."""
import re
from enum import Enum

# No trailing \b (it broke on the underscore in "test_users").
# Matches: "run the test cases", "run test_users.py", "execute pytest"
_RUN_WORDS = re.compile(r"\b(run|execute|rerun)\b.*(test|pytest)", re.I)
# "fix the errors and run the tests", "fix failing tests"
_FIX_WORDS = re.compile(r"\b(fix|repair|debug)\b", re.I)


class Intent(Enum):
    EDIT = "edit"
    RUN_TESTS = "run_tests"
    FIX_TESTS = "fix_tests"


def classify(task: str) -> Intent:
    if not _RUN_WORDS.search(task):
        return Intent.EDIT
    return Intent.FIX_TESTS if _FIX_WORDS.search(task) else Intent.RUN_TESTS
