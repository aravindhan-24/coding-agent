import json

import pytest

from code_agent.config import Config
from code_agent.workflow.planning import (Plan, PlanError, PlanStep, Planner,
                                          parse_plan)
from code_agent.retrieval import Hit
from tests.helpers import FakeLLM


def reply_with(*replies):
    """A model returning the given replies in order (the last one repeats)."""
    queue = list(replies)
    return FakeLLM(lambda prompt, json_mode:
                   queue.pop(0) if len(queue) > 1 else queue[0])


def plan_json(*files):
    return json.dumps({"files": list(files)})


# ---------- parse_plan ----------

def test_parse_plan_reads_steps_and_defaults_what_to_the_task():
    raw = plan_json({"path": "a.py", "action": "modify", "what": "do it"},
                    {"path": "b.py", "action": "create"})
    steps = parse_plan(raw, "the task")
    assert steps == [PlanStep("a.py", "modify", "do it"),
                     PlanStep("b.py", "create", "the task")]


def test_parse_plan_accepts_an_empty_plan():
    assert parse_plan('{"files": []}', "t") == []


@pytest.mark.parametrize("raw", [
    "not json at all",
    "[]",
    '{"other": 1}',
    '{"files": "a.py"}',
    '{"files": ["a.py"]}',
    '{"files": [{"action": "modify"}]}',
    '{"files": [{"path": 3}]}',
])
def test_parse_plan_rejects_malformed_replies(raw):
    with pytest.raises(PlanError):
        parse_plan(raw, "t")


def test_plan_serializes_for_display():
    plan = Plan([PlanStep("a.py", "modify", "x", warning="file not found in repo")])
    assert json.loads(plan.to_json()) == {"files": [
        {"path": "a.py", "action": "modify", "what": "x",
         "warning": "file not found in repo"}]}
    assert json.loads(Plan(error="boom").to_json()) == {"files": [], "error": "boom"}


# ---------- Planner ----------

def make_planner(repo, llm, hits=()):
    return Planner(repo, llm, lambda query, k: list(hits), Config())


def test_make_plan_returns_the_models_steps(make_repo):
    repo = make_repo({"a.py": "x = 1\n"})
    llm = reply_with(plan_json({"path": "a.py", "action": "modify", "what": "w"}))
    plan = make_planner(repo, llm).make_plan("task")
    assert [s.path for s in plan.steps] == ["a.py"] and plan.error is None


def test_make_plan_asks_the_model_for_json(make_repo):
    llm = reply_with(plan_json())
    seen = []
    llm._reply = lambda prompt, json_mode: seen.append(json_mode) or plan_json()
    make_planner(make_repo(), llm).make_plan("task")
    assert seen == [True]


def test_make_plan_retries_a_bad_reply_then_succeeds(make_repo, capsys):
    llm = reply_with("garbage", plan_json({"path": "new.py", "action": "create"}))
    plan = make_planner(make_repo(), llm).make_plan("task")
    assert [s.path for s in plan.steps] == ["new.py"]
    assert len(llm.prompts) == 2
    assert "bad plan format on attempt 1" in capsys.readouterr().out


def test_make_plan_gives_up_after_the_configured_retries(make_repo):
    llm = reply_with("garbage")
    plan = make_planner(make_repo(), llm).make_plan("task")
    assert plan.steps == [] and plan.error == "model did not return a valid plan"
    assert len(llm.prompts) == Config().plan_retries + 1


def test_make_plan_flags_modifying_a_file_that_does_not_exist(make_repo):
    llm = reply_with(plan_json({"path": "ghost.py", "action": "modify", "what": "w"},
                               {"path": "new.py", "action": "create", "what": "w"}))
    plan = make_planner(make_repo(), llm).make_plan("task")
    assert plan.steps[0].warning == "file not found in repo"
    assert plan.steps[1].warning is None


# ---------- context ----------

def test_context_has_named_files_in_full_then_search_hits(make_repo):
    repo = make_repo({"app/main.py": "print('main')\n"})
    hits = [Hit("app/other.py", 10, "other code", 0.9)]
    context = make_planner(repo, reply_with(""), hits).gather_context("edit main.py")
    assert context.index("### app/main.py (full file)\nprint('main')") < \
        context.index("### app/other.py (line 10)\nother code")


def test_context_does_not_repeat_a_named_file_found_by_search(make_repo):
    repo = make_repo({"app/main.py": "print('main')\n"})
    hits = [Hit("app/main.py", 1, "chunk of main", 0.9)]
    context = make_planner(repo, reply_with(""), hits).gather_context("edit main.py")
    assert "chunk of main" not in context


def test_context_caps_how_many_named_files_are_read_in_full(make_repo):
    names = [f"f{i}.py" for i in range(10)]
    repo = make_repo({n: "" for n in names})
    context = make_planner(repo, reply_with("")).gather_context(" ".join(names))
    assert context.count("(full file)") == Config().max_named_files
