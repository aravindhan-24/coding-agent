"""Static error checks run on a Python file right after the agent edits it.

`compile()` alone only catches syntax errors. These checks also catch the
mistakes LLM edits commonly make, without importing or executing repo code:

  - imports that don't resolve: a module that doesn't exist, or a name the
    target module (inside the repo) doesn't define
  - names that are used but never defined anywhere in the file

Known limits: only repo-local modules get their imported *names* verified
(third-party packages are only checked to be installed), and names created
dynamically (globals()[...], exec) look undefined.
"""
import ast
import os

from .imports import find_import_errors
from .issue import Issue
from .resolver import LocalModules
from .undefined import find_undefined_names

__all__ = ["Issue", "find_errors"]


def find_errors(path: str, repo_root: str) -> list[str]:
    """Return a sorted list of 'file:line: message' strings ([] if clean).

    path: absolute path of the edited file. Non-.py files are not checked."""
    if not path.endswith(".py"):
        return []
    rel = os.path.relpath(path, repo_root)
    try:
        source, tree = _parse(path)
    except SyntaxError as exc:
        return [f"{rel}:{exc.lineno or 0}: syntax error: {exc.msg}"]
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return [f"{rel}: cannot read: {exc}"]

    modules = LocalModules(_search_roots(path, repo_root))
    issues = find_import_errors(tree, path, modules)
    issues += find_undefined_names(source, path, tree)
    return [f"{rel}:{issue.line}: {issue.message}" for issue in sorted(set(issues))]


def _parse(path: str) -> tuple[str, ast.AST]:
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    # compile() also reports errors ast.parse misses (e.g. `return` outside a
    # function, `nonlocal` with no binding).
    compile(source, path, "exec", dont_inherit=True)
    return source, ast.parse(source, path)


def _search_roots(path: str, repo_root: str) -> list[str]:
    """Where absolute imports are looked up: the repo root, then the file's dir."""
    return list(dict.fromkeys([repo_root, os.path.dirname(path)]))
