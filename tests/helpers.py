"""Test doubles shared across the suite (import with `from tests.helpers import ...`)."""
import json


class FakeLLM:
    """Stand-in for the model: replies come from `reply(prompt, json_mode)`."""

    def __init__(self, reply):
        self._reply = reply
        self.prompts = []

    def complete(self, prompt, *, json_mode=False):
        self.prompts.append(prompt)
        return self._reply(prompt, json_mode)


def scripted_llm(plan_files, edits):
    """A model that always returns `plan_files` as its plan and, for each
    edit request, the next content scripted for that file in `edits`
    ({path: content or [content, ...]}; the last one repeats)."""
    queues = {p: list(c) if isinstance(c, list) else [c] for p, c in edits.items()}

    def reply(prompt, json_mode):
        if json_mode:
            return json.dumps({"files": plan_files})
        path = prompt.split("FILE: ")[1].split("\n")[0]
        queue = queues[path]
        return queue.pop(0) if len(queue) > 1 else queue[0]

    return FakeLLM(reply)
