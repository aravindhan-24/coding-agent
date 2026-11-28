import sys

from code_agent.workspace.pytest_runner import RunResult, build_command, run


def test_command_runs_pytest_with_this_interpreter(make_repo):
    cmd = build_command(make_repo(), "run the tests")
    assert cmd[:3] == [sys.executable, "-m", "pytest"]
    assert "-k" not in cmd


def test_command_targets_test_files_named_in_the_task(make_repo):
    repo = make_repo({"tests/test_users.py": "", "app/users.py": ""})
    cmd = build_command(repo, "run test_users.py and users.py")
    assert cmd[-1] == "tests/test_users.py"   # non-test files are not passed


def test_command_filters_by_keyword_after_for(make_repo):
    assert build_command(make_repo(), "run the tests for login")[-2:] == ["-k", "login"]
    assert build_command(make_repo(), "run the tests for /login")[-2:] == ["-k", "login"]


def test_a_named_test_file_wins_over_the_keyword_filter(make_repo):
    repo = make_repo({"tests/test_users.py": ""})
    cmd = build_command(repo, "run test_users.py for login")
    assert "-k" not in cmd and cmd[-1] == "tests/test_users.py"


def test_result_states():
    assert RunResult(0, "").passed
    assert RunResult(1, "").failed
    assert RunResult(2, "").failed
    assert not RunResult(0, "").failed
    empty, timed_out = RunResult(5, ""), RunResult(None, "")
    assert empty.nothing_to_fix and timed_out.nothing_to_fix
    assert not empty.failed and not timed_out.failed
    assert not RunResult(1, "").nothing_to_fix


def test_run_captures_output_and_exit_code(tmp_path):
    cmd = [sys.executable, "-c",
           "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"]
    result = run(cmd, str(tmp_path), timeout=30)
    assert result.code == 3
    assert "out" in result.output and "err" in result.output


def test_run_reports_a_timeout_instead_of_raising(tmp_path):
    result = run([sys.executable, "-c", "import time; time.sleep(30)"],
                 str(tmp_path), timeout=1)
    assert result.code is None
    assert "timed out after 1s" in result.output
