# diffguard

**A local coding agent that never writes code you haven't seen, and checks every edit it makes.**

Describe a change in plain English. diffguard finds the relevant code, plans which
files to touch, shows you a diff for each one, writes only the ones you approve,
then **compiles and statically checks every changed file**. It can also run your
test suite and loop on failures until they pass.

Everything runs on your machine through [Ollama](https://ollama.com). No code
leaves your computer.

<!-- Add a demo recording here, e.g. an asciinema cast or GIF:
![demo](docs/demo.gif) -->

```text
What should I do? > add a GET /status endpoint to app/main.py
{ "files": [ { "path": "app/main.py", "action": "modify",
               "what": "add GET /status returning {'status': 'ok'}" } ] }

--- a/app/main.py
+++ b/app/main.py
@@ ...
+@app.get("/status")
+def status():
+    return {"status": "ok"}

Apply to app/main.py? [y/N] y
Written. Undo with: mv app/main.py.bak app/main.py

Checking changed files...
Check app/main.py: OK
All changed files compile and pass the error check.
```

## Features

- **Plan → diff → approve → write → check.** Every edit is shown as a unified
  diff and needs an explicit `y`. Anything else means no.
- **Static error check after each plan.** Changed Python files are compiled and
  then checked for imports that don't resolve and names that are never defined,
  without importing or running anything. Errors are reported as `file:line`, and
  you can send them back to the model to fix.
- **Test-fix loop.** `run the tests and fix the errors` runs pytest, sends the
  failure to the model, shows the proposed fix, and runs the tests again, for up
  to 3 rounds.
- **Semantic code search.** The repo is chunked and embedded
  (`nomic-embed-text`), so planning sees the relevant code even when you don't
  name the file.
- **Safe by construction.** Paths that resolve outside the repo are refused,
  large deletions trigger a warning, and each file is backed up to `.bak` before
  its first edit.
- **Offline test suite.** 115 tests run against a scripted fake model in a few
  seconds, with no Ollama needed.

## Quick start

Requirements: Python 3.10+ and [Ollama](https://ollama.com) running locally.

```bash
ollama pull qwen3-coder:30b       # planning + edits
ollama pull nomic-embed-text      # code search

python -m venv .venv && source .venv/bin/activate
pip install -e .                  # installs the `code-agent` command

python -m code_agent index examples/sample_fastapi    # build the search index (once)
python -m code_agent run   examples/sample_fastapi    # start the agent
```

At the prompt, try:

| You type | What happens |
|---|---|
| `add a GET /status endpoint to app/main.py` | plan → diff → confirm → write → check |
| `run the tests` | runs pytest, offers to fix if it fails |
| `run the tests for login` | only tests matching `login` (`-k login`) |
| `run test_users.py and fix the errors` | run → fix → re-run loop (up to 3 rounds) |

Other commands:

```bash
python -m code_agent run <repo> --model qwen2.5-coder:7b   # use a smaller model
python -m code_agent search "health check" --repo <repo>   # query the index directly
```

## How it works

```
task ─► route ─┬─ edit ──────► plan ─► diff ─► you confirm ─► write ─► check all ─► reindex
               ├─ run tests ─► pytest ─► (failed?) ─► offer fix loop
               └─ fix tests ─► pytest ─► plan from failure ─► diff ─► … ─► pytest
```

1. **Route.** Plain Python regexes decide whether the task is an edit, a test
   run, or a test fix ([`workflow/routing.py`](code_agent/workflow/routing.py)).
2. **Plan.** Files named in the task are read in full, the best semantic-search
   hits are added, and the model returns a JSON list of files to create or
   modify. Malformed plans are retried.
3. **Edit.** For each planned file, the model returns new content, which is
   shown to you as a diff.
4. **Check.** Once *all* approved edits are on disk, each `.py` file is
   `compile()`d and then analysed with `ast` and `symtable` for:
   - imports that don't resolve (missing module, or a name the target module in
     the repo doesn't define), with `try/except ImportError` guards respected;
   - names that are used but never defined in any scope.
5. **Refresh.** The search index is rebuilt so the next task sees the new code.

## Design decisions

- **The model never decides whether to run something.** Routing is
  deterministic code, so a prompt can't talk the agent into running a command.
- **Check after the whole plan, not after each file.** A plan that creates
  `status.py` and imports it from `main.py` would be wrongly flagged if
  `main.py` were checked first.
- **Back up once per session.** The `.bak` is taken before the *first* edit, so
  a failed fix attempt can't overwrite your original with broken code.
- **Static analysis instead of executing code.** Checking never imports the
  edited code, so a bad edit can't have side effects.
- **Dependencies are injected.** `Agent` takes its model, searcher and indexer
  as constructor arguments behind an `LLM` protocol. Tests swap in scripted fakes,
  and another backend could be added without touching the workflow.

## Limitations

- The model rewrites whole files rather than producing patches, so very large
  files are slow and limited by the context window.
- Names imported from *third-party* packages aren't verified, and names created
  dynamically (`globals()[…]`, `exec`) look undefined.
- Routing uses keyword matching, so unusual phrasings fall back to an edit.
- The prompts are tuned for Python and FastAPI-style projects.

## Project layout

```
code_agent/
  cli.py                 commands (run / index / search) and the interactive loop
  config.py              models, limits, ignored directories
  workflow/              what happens to a task
    agent.py               Agent: routes a task to the edit flow or the test-fix loop
    routing.py             task text -> intent (edit / run tests / fix tests)
    planning.py            task -> validated Plan (with retries)
    editing.py             model edit -> diff proposal; apply with .bak rollback
    verify.py              check a changed file, offer model-assisted fixes
    ui.py                  yes/no confirmation and prompts
  checks/                static error check: syntax, imports, undefined names
  workspace/             the repo being edited
    repo.py                path safety, file discovery, tree display
    pytest_runner.py       build + run the pytest command, interpret the exit code
  retrieval/             semantic code search
    indexer.py             build the embedding index
    searcher.py            query it
  llm/                   the model
    client.py              `LLM` protocol + Ollama implementation
    prompts.py             prompt templates
tests/                   mirrors the package layout (no Ollama needed)
examples/                sample FastAPI app to point the agent at
```

## Configuration

All tuning knobs are in the `Config` dataclass in
[`code_agent/config.py`](code_agent/config.py): models, context size, retry and
fix-round limits, how many files and search hits go into the prompt, and the
pytest timeout.

State lives in `<repo>/.code_agent/index.json`, which is rebuilt after each
successful task.

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The suite uses a scripted fake model and scripted answers, so it runs offline.
See [`tests/helpers.py`](tests/helpers.py) and
[`tests/conftest.py`](tests/conftest.py) for how the fakes are wired.
