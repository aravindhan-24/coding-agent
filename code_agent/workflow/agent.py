"""The agent: routes a task to the edit flow or the run-tests/fix flow."""
from collections.abc import Callable

from ..config import Config
from ..llm import LLM, OllamaLLM
from ..llm.prompts import FIX_TESTS_INSTRUCTION
from ..retrieval import IndexSearcher, build_index
from ..workspace import Repo, pytest_runner
from ..workspace.pytest_runner import RunResult
from . import ui
from .editing import Editor
from .planning import PlanStep, Planner, Searcher
from .routing import Intent, classify
from .verify import Verifier


class Agent:
    """Dependencies are injectable so the whole flow can run without Ollama."""

    def __init__(self, repo: Repo, config: Config | None = None,
                 llm: LLM | None = None, searcher: Searcher | None = None,
                 indexer: Callable[[], int] | None = None) -> None:
        self.repo = repo
        self.config = config or Config()
        self._llm = llm or OllamaLLM(self.config)
        self._indexer = indexer or self._default_indexer
        self._editor = Editor(repo, self._llm)
        self._planner = Planner(
            repo, self._llm,
            searcher or IndexSearcher(repo.index_path, self.config.embed_model),
            self.config)
        self._verifier = Verifier(repo, self._editor, self.config)

    # ---------- entry point ----------

    def handle(self, task: str) -> None:
        intent = classify(task)
        if intent is Intent.FIX_TESTS:
            self.fix_loop(task)
        elif intent is Intent.RUN_TESTS:
            self._run_tests_and_offer_fix(task)
        else:
            self._edit(task)

    # ---------- edit flow: plan -> diff -> confirm -> apply -> check ----------

    def _edit(self, task: str) -> None:
        changed, failed = self.apply_plan(task)
        if not changed:
            return
        self.refresh(set(changed))
        if failed:
            print(f"Files with errors: {', '.join(failed)}\n")
        else:
            print("All changed files compile and pass the error check.\n")

    def apply_plan(self, task: str) -> tuple[list[str], list[str]]:
        """Plan, review each edit with the user, apply, then compile- and
        error-check every changed file. Returns (changed, failed) paths."""
        plan = self._planner.make_plan(task)
        print(plan.to_json(), "\n")
        changed = [step.path for step in plan.steps if self._review(step, task)]
        return changed, self._check_all(changed, task)

    def _review(self, step: PlanStep, task: str) -> bool:
        """Propose one edit; True if the user approved and it was written."""
        try:
            proposal = self._editor.propose(step.path, step.what, task)
        except ValueError as exc:
            print(f"Skipping {step.path}: {exc}\n")
            return False
        if proposal.is_noop:
            print(f"{step.path}: no changes\n")
            return False
        print(proposal.diff)
        if proposal.warning:
            print(proposal.warning)
        if not ui.confirm(f"Apply to {step.path}?"):
            print("Skipped.\n")
            return False
        self._editor.apply(step.path, proposal.new)
        print(f"Written. Undo with: mv {step.path}.bak {step.path}\n")
        return True

    def _check_all(self, changed: list[str], task: str) -> list[str]:
        """Check only once every edit in the plan is on disk, so a file that
        imports something created later in the same plan isn't flagged early."""
        if changed:
            print("Checking changed files...")
        failed = []
        for path in changed:
            if not self._verifier.verify_and_fix(path, task):
                failed.append(path)
            print()
        return failed

    # ---------- run tests / fix loop ----------

    def _run_tests_and_offer_fix(self, task: str) -> None:
        result = self._run_pytest(task)
        print(result.output)
        print(f"\nexit code: {result.code}\n")
        if result.failed and ui.confirm("Tests failed. Try to fix?"):
            hint = ui.prompt("Hint for the model (optional): ")
            self.fix_loop(task, hint=hint, first=result)

    def fix_loop(self, task: str, hint: str = "",
                 first: RunResult | None = None) -> None:
        """Run pytest -> feed the failure to the model -> confirm diff -> rerun.

        task:  the user's request; also decides which tests pytest runs.
        hint:  extra guidance for the model only (never used to pick tests).
        first: a run that already happened, so round 1 doesn't repeat it.
        Bounded by max_fix_rounds; stops if nothing is applied."""
        rounds = self.config.max_fix_rounds
        for rnd in range(1, rounds + 1):
            reuse_first = rnd == 1 and first is not None
            result = first if reuse_first else self._run_and_show(task)
            if result.passed:
                print("Tests pass.\n")
                return
            if result.nothing_to_fix:
                print("Stopping: nothing useful to fix from this result.\n")
                return
            print(f"--- fix round {rnd}/{rounds} ---")
            if not self._apply_test_fix(task, hint, result):
                return
        print("Max rounds reached; tests still failing.\n")

    def _apply_test_fix(self, task: str, hint: str, result: RunResult) -> bool:
        """Plan and apply edits for a failing run. False if none were applied."""
        tail = result.output[-self.config.output_tail:]
        fix_task = f"{task}\n{hint}\n\n{FIX_TESTS_INSTRUCTION}{tail}"
        changed, _ = self.apply_plan(fix_task)
        if not changed:
            print("No changes applied; stopping.\n")
            return False
        self.refresh(set(changed))
        return True

    def _run_pytest(self, task: str) -> RunResult:
        cmd = pytest_runner.build_command(self.repo, task)
        print(f"$ {' '.join(cmd)}\n")
        return pytest_runner.run(cmd, self.repo.root, self.config.pytest_timeout)

    def _run_and_show(self, task: str) -> RunResult:
        result = self._run_pytest(task)
        print(result.output[-self.config.output_tail:])
        print(f"\nexit code: {result.code}\n")
        return result

    # ---------- refresh ----------

    def refresh(self, changed: set[str]) -> None:
        """Rebuild the search index and show the file tree."""
        try:
            print(f"  index refreshed ({self._indexer()} chunks)")
        except Exception as exc:  # Ollama down, embed model missing, etc.
            print(f"  reindex failed: {type(exc).__name__}: {exc}")
        print(self.repo.render_tree(changed))

    def _default_indexer(self) -> int:
        return build_index(self.repo.root, self.repo.index_path,
                           self.config.embed_model)
