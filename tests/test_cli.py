from code_agent import cli


def test_search_without_an_index_exits_with_a_hint_not_a_traceback(make_repo, capsys):
    repo = make_repo()
    assert cli.main(["search", "login", "--repo", repo.root]) == 1
    assert "code_agent index" in capsys.readouterr().err


def test_index_command_builds_the_index(make_repo, monkeypatch, capsys):
    repo = make_repo({"a.py": "x = 1\n"})
    monkeypatch.setattr(cli, "build_index", lambda root, out, model: 7)
    assert cli.main(["index", repo.root]) == 0
    assert "Indexed 7 chunks" in capsys.readouterr().out


def test_run_command_starts_the_repl_with_the_chosen_model(make_repo, monkeypatch):
    repo = make_repo()
    started = []
    monkeypatch.setattr(cli, "run_repl", started.append)
    cli.main(["run", repo.root, "--model", "tiny-model"])
    [agent] = started
    assert agent.repo.root == repo.root
    assert agent.config.code_model == "tiny-model"


def test_repl_runs_tasks_until_exit(make_repo, make_agent, answers, capsys):
    handled = []
    agent = make_agent(make_repo(), llm=None)
    agent.handle = handled.append
    answers += ["", "add a thing", "EXIT"]      # blank lines are ignored
    cli.run_repl(agent)
    assert handled == ["add a thing"]


def test_repl_survives_a_failing_task_and_stops_on_eof(make_repo, make_agent, monkeypatch, capsys):
    agent = make_agent(make_repo(), llm=None)

    def boom(task):
        raise ConnectionError("ollama is down")

    agent.handle = boom
    replies = iter(["do it"])

    def fake_input(prompt=""):
        try:
            return next(replies)
        except StopIteration:
            raise EOFError

    monkeypatch.setattr("builtins.input", fake_input)
    cli.run_repl(agent)
    assert "Error: ConnectionError: ollama is down" in capsys.readouterr().out
