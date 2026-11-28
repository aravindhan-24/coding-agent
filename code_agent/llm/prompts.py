"""Prompt templates sent to the model."""

PLAN_PROMPT = """You are a coding assistant working on a FastAPI repo.
Given the task and code from the repo, return a plan as JSON only:
{{"files": [{{"path": "relative/path.py", "action": "create|modify", "what": "one-line description"}}]}}
Rules:
- Only list files that need to change.
- If the task does not require changing any file, return {{"files": []}}.
- For "modify", the path must be a file that appears below.
- Paths are relative to the repo root.

TASK:
{task}

REPO CODE:
{context}
"""

EDIT_PROMPT = """You are editing one file in a FastAPI repo.
TASK: {task}
FILE: {path}
CHANGE NEEDED: {what}

CURRENT CONTENT:
{current}

Return the COMPLETE new content of the file only.
No explanations, no markdown fences.
Keep all existing code unless the change requires removing it."""

FIX_ERRORS_INSTRUCTION = (
    "Fix these errors found in the file without changing unrelated behavior. "
    "Do not delete code just to silence an error:\n"
)

FIX_TESTS_INSTRUCTION = (
    "Make the tests pass. Fix the root cause in the source code; "
    "do not weaken or delete tests. Pytest output:\n"
)
