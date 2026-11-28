import pytest

from code_agent.workflow.editing import (Editor, make_diff, removal_warning,
                                         strip_fences)
from tests.helpers import FakeLLM


@pytest.mark.parametrize("reply, expected", [
    ("x = 1", "x = 1\n"),
    ("\n\nx = 1\n\n", "x = 1\n"),
    ("```python\nx = 1\n```", "x = 1\n"),
    ("Here you go:\n```\nx = 1\ny = 2\n```\nDone.", "x = 1\ny = 2\n"),
])
def test_strip_fences(reply, expected):
    assert strip_fences(reply) == expected


def test_make_diff_labels_a_and_b_sides():
    diff = make_diff("app/x.py", "a = 1\n", "a = 2\n")
    assert "--- a/app/x.py" in diff and "+++ b/app/x.py" in diff
    assert "-a = 1" in diff and "+a = 2" in diff


def test_make_diff_is_empty_when_nothing_changed():
    assert make_diff("x.py", "a\n", "a\n") == ""


def test_removal_warning_when_most_of_a_file_is_deleted():
    old = "a\nb\nc\nd\n"
    warning = removal_warning(old, make_diff("x.py", old, "a\n"))
    assert warning == "WARNING: 3 of 4 existing lines removed"


def test_no_removal_warning_for_small_edits_or_new_files():
    old = "a\nb\nc\nd\n"
    assert removal_warning(old, make_diff("x.py", old, "a\nb\nc\nZ\n")) is None
    assert removal_warning("", make_diff("x.py", "", "a\nb\n")) is None


def make_editor(repo, reply):
    llm = FakeLLM(lambda prompt, json_mode: reply)
    return Editor(repo, llm), llm


def test_propose_for_an_existing_file_shows_current_content(make_repo):
    repo = make_repo({"a.py": "x = 1\n"})
    editor, llm = make_editor(repo, "x = 2\n")
    proposal = editor.propose("a.py", "bump x", "task")
    assert "CURRENT CONTENT:\nx = 1\n" in llm.prompts[0]
    assert "CHANGE NEEDED: bump x" in llm.prompts[0]
    assert proposal.new == "x = 2\n" and "+x = 2" in proposal.diff


def test_propose_for_a_new_file_marks_it_as_new(make_repo):
    repo = make_repo()
    editor, llm = make_editor(repo, "x = 1\n")
    proposal = editor.propose("new.py", "create", "task")
    assert "(new file)" in llm.prompts[0]
    assert proposal.warning is None and not proposal.is_noop


def test_an_existing_empty_file_is_not_called_a_new_file(make_repo):
    repo = make_repo({"pkg/__init__.py": ""})
    editor, llm = make_editor(repo, "x = 1\n")
    editor.propose("pkg/__init__.py", "fill", "task")
    assert "(new file)" not in llm.prompts[0]


def test_identical_reply_is_a_noop(make_repo):
    repo = make_repo({"a.py": "x = 1\n"})
    editor, _ = make_editor(repo, "x = 1\n")
    assert editor.propose("a.py", "nothing", "task").is_noop


def test_propose_refuses_paths_outside_the_repo(make_repo):
    editor, _ = make_editor(make_repo(), "x = 1\n")
    with pytest.raises(ValueError):
        editor.propose("../evil.py", "x", "task")


def test_apply_writes_creates_directories_and_backs_up(make_repo):
    repo = make_repo({"a.py": "old\n"})
    editor, _ = make_editor(repo, "")
    editor.apply("a.py", "new\n")
    editor.apply("deep/dir/b.py", "created\n")
    assert open(repo.safe_path("a.py")).read() == "new\n"
    assert open(repo.safe_path("a.py.bak")).read() == "old\n"
    assert open(repo.safe_path("deep/dir/b.py")).read() == "created\n"


def test_backup_is_taken_once_so_fix_attempts_keep_the_original(make_repo):
    repo = make_repo({"a.py": "original\n"})
    editor, _ = make_editor(repo, "")
    editor.apply("a.py", "broken edit\n")
    editor.apply("a.py", "second attempt\n")
    assert open(repo.safe_path("a.py.bak")).read() == "original\n"
