"""Step 1: turn a task into a list of files to create or modify."""
import json
from collections.abc import Callable
from dataclasses import dataclass, field

from ..config import Config
from ..llm import LLM
from ..llm.prompts import PLAN_PROMPT
from ..retrieval import Hit
from ..workspace import Repo

Searcher = Callable[[str, int], list[Hit]]   # (query, k) -> hits


class PlanError(ValueError):
    """The model's reply isn't a usable plan."""


@dataclass
class PlanStep:
    path: str
    action: str = ""
    what: str = ""
    warning: str | None = None

    def to_dict(self) -> dict:
        data = {"path": self.path, "action": self.action, "what": self.what}
        if self.warning:
            data["warning"] = self.warning
        return data


@dataclass
class Plan:
    steps: list[PlanStep] = field(default_factory=list)
    error: str | None = None

    def to_json(self) -> str:
        payload: dict = {"files": [step.to_dict() for step in self.steps]}
        if self.error:
            payload["error"] = self.error
        return json.dumps(payload, indent=2)


def parse_plan(raw: str, task: str) -> list[PlanStep]:
    """Validate the model's JSON reply; raises PlanError if it's malformed."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PlanError(f"not valid JSON: {exc}") from exc
    entries = data.get("files") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        raise PlanError("reply has no 'files' list")
    return [_parse_step(entry, task) for entry in entries]


def _parse_step(entry: object, task: str) -> PlanStep:
    if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
        raise PlanError(f"bad plan entry: {entry!r}")
    return PlanStep(
        path=entry["path"],
        action=str(entry.get("action", "")),
        what=str(entry.get("what") or task),
    )


class Planner:
    def __init__(self, repo: Repo, llm: LLM, searcher: Searcher,
                 config: Config) -> None:
        self._repo = repo
        self._llm = llm
        self._searcher = searcher
        self._config = config

    def make_plan(self, task: str) -> Plan:
        prompt = PLAN_PROMPT.format(task=task, context=self.gather_context(task))
        for attempt in range(1, self._config.plan_retries + 2):
            steps = self._request_steps(prompt, task)
            if steps is not None:
                return Plan(self._flag_missing_files(steps))
            print(f"  (bad plan format on attempt {attempt}, retrying)")
        return Plan(error="model did not return a valid plan")

    def gather_context(self, task: str) -> str:
        """Files the task names (read in full) plus the best search hits."""
        named = self._repo.find_mentioned(task)[:self._config.max_named_files]
        parts = [f"### {rel} (full file)\n{self._repo.read(rel)}" for rel in named]
        for hit in self._searcher(task, self._config.search_hits):
            if hit.file not in named:
                parts.append(f"### {hit.file} (line {hit.line})\n{hit.text}")
        return "\n\n".join(parts)

    def _request_steps(self, prompt: str, task: str) -> list[PlanStep] | None:
        reply = self._llm.complete(prompt, json_mode=True)
        try:
            return parse_plan(reply, task)
        except PlanError:
            return None

    def _flag_missing_files(self, steps: list[PlanStep]) -> list[PlanStep]:
        for step in steps:
            if step.action == "modify" and not self._repo.exists(step.path):
                step.warning = "file not found in repo"
        return steps
