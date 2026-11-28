"""Step 3: compile + error-check an edited file, offering model-assisted fixes."""
from dataclasses import dataclass

from .. import checks
from ..config import Config
from ..llm.prompts import FIX_ERRORS_INSTRUCTION
from ..workspace import PathEscapeError, Repo
from . import ui
from .editing import Editor

SKIPPED_NON_PYTHON = "skipped (not a .py file)"


@dataclass(frozen=True)
class CheckResult:
    ok: bool
    message: str = "OK"


def check_file(repo: Repo, path: str) -> CheckResult:
    """Compile the file, then look for errors compile can't see (unresolved
    imports, undefined names)."""
    if not path.endswith(".py"):
        return CheckResult(True, SKIPPED_NON_PYTHON)
    try:
        errors = checks.find_errors(repo.safe_path(path), repo.root)
    except PathEscapeError as exc:
        return CheckResult(False, str(exc))
    except Exception as exc:  # a checker bug must never block an edit
        return CheckResult(True, f"error check skipped ({type(exc).__name__}: {exc})")
    return CheckResult(False, "\n".join(errors)) if errors else CheckResult(True)


class Verifier:
    def __init__(self, repo: Repo, editor: Editor, config: Config) -> None:
        self._repo = repo
        self._editor = editor
        self._config = config

    def verify_and_fix(self, path: str, task: str) -> bool:
        """Check `path`; on failure, offer model-assisted fixes.
        Returns True if the file ends up clean."""
        result = self._check_and_report(path)
        attempts = self._config.max_fix_attempts
        for attempt in range(1, attempts + 1):
            if result.ok:
                break
            print(result.message)
            if not ui.confirm(f"Ask model to fix? (attempt {attempt}/{attempts})"):
                break
            if not self._try_fix(path, task, result.message):
                break
            result = self._check_and_report(path)
        if result.ok:
            return True
        print(f"{path} still has errors. Undo with: mv {path}.bak {path}\n")
        return False

    def _check_and_report(self, path: str) -> CheckResult:
        result = check_file(self._repo, path)
        status = "OK" if result.ok else "FAILED"
        detail = f" - {result.message}" if result.ok and result.message != "OK" else ""
        print(f"Check {path}: {status}{detail}")
        return result

    def _try_fix(self, path: str, task: str, errors: str) -> bool:
        """Propose a fix, confirm it, apply it. False if nothing was applied."""
        try:
            proposal = self._editor.propose(path, FIX_ERRORS_INSTRUCTION + errors, task)
        except ValueError as exc:
            print(f"Cannot fix {path}: {exc}")
            return False
        if proposal.is_noop:
            print("Model returned no changes.")
            return False
        print(proposal.diff)
        if proposal.warning:
            print(proposal.warning)
        if not ui.confirm(f"Apply fix to {path}?"):
            return False
        self._editor.apply(path, proposal.new)
        return True
