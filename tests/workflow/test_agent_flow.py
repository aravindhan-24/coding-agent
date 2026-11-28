"""End-to-end agent flows with a scripted model and scripted user answers."""
import os

from tests.helpers import scripted_llm

YES, NO = "y", "n"


def read(repo, rel):
    with open(repo.safe_path(rel), encoding="utf-8") as fh:
        return fh.read()


def exists(repo, rel):
    return os.path.exists(repo.safe_path(rel))


# ---------- edit flow ----------

def test_a_plan_can_import_a_module_it_creates_later(make_repo, make_agent, answers, capsys):
    """Checks run after ALL edits are written, so main.py's import of the
    not-yet-created status.py isn't flagged."""
    repo = make_repo({"main.py": "print('hi')\n"})
    llm = scripted_llm(
        [{"path": "main.py", "action": "modify", "what": "use status"},
         {"path": "status.py", "action": "create", "what": "helper"}],
        {"main.py": "from status import get_status\nprint(get_status())\n",
         "status.py": "def get_status():\n    return 'ok'\n"})
    answers += [YES, YES]

    make_agent(repo, llm).handle("add a status helper")

    out = capsys.readouterr().out
    assert "Check main.py: OK" in out and "Check status.py: OK" in out
    assert "All changed files compile and pass the error check." in out
    assert out.index("Written.") < out.index("Checking changed files...")


def test_a_bad_edit_is_caught_and_fixed_by_the_model(make_repo, make_agent, answers, capsys):
    good = "x = 1\n"
    repo = make_repo({"cfg.py": good})
    llm = scripted_llm(
        [{"path": "cfg.py", "action": "modify", "what": "tweak"}],
        {"cfg.py": ["from not_real_mod import thing\nprint(never_defined)\n", good]})
    answers += [YES,    # apply the edit
                YES,    # ask the model to fix
                YES]    # apply the fix

    make_agent(repo, llm).handle("tweak the config")

    out = capsys.readouterr().out
    assert "Check cfg.py: FAILED" in out
    assert "no module named 'not_real_mod' installed" in out
    assert "undefined name 'never_defined'" in out
    assert "Check cfg.py: OK" in out
    assert read(repo, "cfg.py") == good
    assert "Fix these errors found in the file" in llm.prompts[-1]
    assert "never_defined" in llm.prompts[-1]          # the errors reached the model


def test_a_syntax_error_is_reported_and_left_for_the_user_to_undo(
        make_repo, make_agent, answers, capsys):
    repo = make_repo({"m.py": "x = 1\n"})
    llm = scripted_llm([{"path": "m.py", "action": "modify", "what": "oops"}],
                       {"m.py": "def broken(:\n    pass\n"})
    answers += [YES, NO]    # apply the edit; decline the model fix

    make_agent(repo, llm).handle("break it")

    out = capsys.readouterr().out
    assert "Check m.py: FAILED" in out and "syntax error" in out
    assert "m.py still has errors. Undo with: mv m.py.bak m.py" in out
    assert "Files with errors: m.py" in out
    assert read(repo, "m.py.bak") == "x = 1\n"        # original is recoverable


def test_declining_an_edit_writes_nothing(make_repo, make_agent, answers, capsys):
    repo = make_repo({"m.py": "x = 1\n"})
    llm = scripted_llm([{"path": "m.py", "action": "modify", "what": "w"}],
                       {"m.py": "x = 2\n"})
    answers += [NO]

    make_agent(repo, llm).handle("change x")

    assert read(repo, "m.py") == "x = 1\n" and not exists(repo, "m.py.bak")
    assert "Skipped." in capsys.readouterr().out


def test_an_unchanged_file_is_not_offered_for_approval(make_repo, make_agent, answers, capsys):
    repo = make_repo({"m.py": "x = 1\n"})
    llm = scripted_llm([{"path": "m.py", "action": "modify", "what": "w"}],
                       {"m.py": "x = 1\n"})
    make_agent(repo, llm).handle("do nothing")             # `answers` stays empty
    assert "m.py: no changes" in capsys.readouterr().out


def test_a_plan_path_outside_the_repo_is_skipped(make_repo, make_agent, answers, capsys):
    repo = make_repo()
    llm = scripted_llm([{"path": "../evil.py", "action": "create", "what": "w"}],
                       {"../evil.py": "x = 1\n"})
    make_agent(repo, llm).handle("write outside")
    assert "Skipping ../evil.py: path escapes repo" in capsys.readouterr().out


def test_non_python_files_are_written_without_a_compile_check(
        make_repo, make_agent, answers, capsys):
    repo = make_repo({"notes.md": "# old\n"})
    llm = scripted_llm([{"path": "notes.md", "action": "modify", "what": "w"}],
                       {"notes.md": "# new\n"})
    answers += [YES]
    make_agent(repo, llm).handle("update the notes")
    assert "Check notes.md: OK - skipped (not a .py file)" in capsys.readouterr().out


def test_reindex_failure_does_not_abort_the_task(make_repo, answers, capsys):
    from code_agent.workflow import Agent
    repo = make_repo({"m.py": "x = 1\n"})
    llm = scripted_llm([{"path": "m.py", "action": "modify", "what": "w"}],
                       {"m.py": "x = 2\n"})

    def broken_indexer():
        raise ConnectionError("ollama is down")

    answers += [YES]
    Agent(repo, llm=llm, searcher=lambda q, k: [], indexer=broken_indexer).handle("bump")

    out = capsys.readouterr().out
    assert "reindex failed: ConnectionError: ollama is down" in out
    assert "All changed files compile" in out


# ---------- run tests / fix loop ----------

BROKEN_CALC = "def add(a, b):\n    return a - b\n"
FIXED_CALC = "def add(a, b):\n    return a + b\n"
CALC_TEST = "from calc import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"


def test_running_passing_tests_reports_the_exit_code(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": FIXED_CALC, "test_calc.py": CALC_TEST})
    make_agent(repo, scripted_llm([], {})).handle("run the tests")     # no prompts
    out = capsys.readouterr().out
    assert "1 passed" in out and "exit code: 0" in out


def test_failing_tests_are_fixed_by_the_loop(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": BROKEN_CALC, "test_calc.py": CALC_TEST})
    llm = scripted_llm([{"path": "calc.py", "action": "modify", "what": "fix add"}],
                       {"calc.py": FIXED_CALC})
    answers += [YES]        # apply the proposed fix to calc.py

    make_agent(repo, llm).handle("run the tests and fix the errors")

    out = capsys.readouterr().out
    assert "--- fix round 1/3 ---" in out and "Tests pass." in out
    assert read(repo, "calc.py") == FIXED_CALC
    assert "assert add(2, 3) == 5" in llm.prompts[0]       # failure output reached the model


def test_run_then_offer_to_fix_passes_the_hint_along(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": BROKEN_CALC, "test_calc.py": CALC_TEST})
    llm = scripted_llm([{"path": "calc.py", "action": "modify", "what": "fix add"}],
                       {"calc.py": FIXED_CALC})
    answers += [YES,                 # "Tests failed. Try to fix?"
                "operator is wrong", # hint
                YES]                 # apply the fix

    make_agent(repo, llm).handle("run the tests")

    assert "operator is wrong" in llm.prompts[0]
    assert "Tests pass." in capsys.readouterr().out


def test_declining_the_fix_offer_stops_after_the_run(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": BROKEN_CALC, "test_calc.py": CALC_TEST})
    answers += [NO]
    make_agent(repo, scripted_llm([], {})).handle("run the tests")
    assert read(repo, "calc.py") == BROKEN_CALC


def test_the_fix_loop_stops_when_no_edit_is_applied(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": BROKEN_CALC, "test_calc.py": CALC_TEST})
    llm = scripted_llm([{"path": "calc.py", "action": "modify", "what": "fix add"}],
                       {"calc.py": FIXED_CALC})
    answers += [NO]         # reject the only proposed fix

    make_agent(repo, llm).handle("run the tests and fix the errors")

    assert "No changes applied; stopping." in capsys.readouterr().out
    assert read(repo, "calc.py") == BROKEN_CALC


def test_the_fix_loop_gives_up_after_the_round_limit(make_repo, make_agent, answers, capsys):
    repo = make_repo({"calc.py": BROKEN_CALC, "test_calc.py": CALC_TEST})
    # a different wrong answer each round (identical text would be a no-op edit)
    wrong_answers = [f"def add(a, b):\n    return a {op} b\n" for op in ("*", "**", "//")]
    llm = scripted_llm([{"path": "calc.py", "action": "modify", "what": "fix add"}],
                       {"calc.py": wrong_answers})
    answers += [YES, YES, YES]      # one approved (but useless) edit per round

    make_agent(repo, llm).handle("run the tests and fix the errors")

    out = capsys.readouterr().out
    assert "--- fix round 3/3 ---" in out
    assert "Max rounds reached; tests still failing." in out
