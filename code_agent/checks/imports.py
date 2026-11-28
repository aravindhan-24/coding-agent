"""Find imports that won't resolve."""
import ast
import os

from .issue import Issue
from .resolver import LocalModules, is_installed

_TRY_NODES = (ast.Try, getattr(ast, "TryStar", ast.Try))
_OPTIONAL_IMPORT_EXC = frozenset({
    "ImportError", "ModuleNotFoundError", "Exception", "BaseException",
})


def find_import_errors(tree: ast.AST, path: str, modules: LocalModules) -> list[Issue]:
    optional = _optional_import_ids(tree)
    issues: list[Issue] = []
    for node in ast.walk(tree):
        if id(node) in optional:
            continue
        if isinstance(node, ast.Import):
            issues += _check_import(node, modules)
        elif isinstance(node, ast.ImportFrom):
            issues += _check_import_from(node, path, modules)
    return issues


# ---------- `import a.b.c` ----------

def _check_import(node: ast.Import, modules: LocalModules) -> list[Issue]:
    issues = []
    for alias in node.names:
        issue = _missing_module(node.lineno, alias.name, modules)
        if issue:
            issues.append(issue)
    return issues


def _missing_module(line: int, dotted: str, modules: LocalModules) -> Issue | None:
    """An Issue if module `dotted` is neither in the repo nor installed."""
    parts = dotted.split(".")
    if modules.resolve(parts[:1]):  # top level is in the repo: must fully exist
        if modules.resolve(parts):
            return None
        return Issue(line, f"no module '{dotted}' in the repo")
    if is_installed(parts[0]):
        return None
    return Issue(line, f"no module named '{parts[0]}' installed")


# ---------- `from x import y` ----------

def _check_import_from(node: ast.ImportFrom, path: str,
                       modules: LocalModules) -> list[Issue]:
    if node.level:
        return _check_relative(node, path, modules)
    return _check_absolute(node, modules)


def _check_absolute(node: ast.ImportFrom, modules: LocalModules) -> list[Issue]:
    target = modules.resolve(node.module.split("."))
    if target is not None:
        return _check_names(node, target, node.module, modules)
    issue = _missing_module(node.lineno, node.module, modules)
    return [issue] if issue else []


def _check_relative(node: ast.ImportFrom, path: str,
                    modules: LocalModules) -> list[Issue]:
    base = os.path.dirname(path)
    for _ in range(node.level - 1):
        base = os.path.dirname(base)
    label = "." * node.level + (node.module or "")
    parts = node.module.split(".") if node.module else []
    target = modules.resolve(parts, [base])
    if target is None:
        return [Issue(node.lineno, f"relative import '{label}' not found")]
    return _check_names(node, target, label, modules)


def _check_names(node: ast.ImportFrom, target: str, label: str,
                 modules: LocalModules) -> list[Issue]:
    """Issues for imported names the (repo-local) target doesn't define."""
    available = modules.importable_names(target)
    if available is None:
        return []
    return [Issue(node.lineno,
                  f"cannot import name '{alias.name}' from '{label}' "
                  f"(not defined in {os.path.basename(target)})")
            for alias in node.names
            if alias.name != "*" and alias.name not in available]


# ---------- optional imports ----------

def _optional_import_ids(tree: ast.AST) -> set[int]:
    """ids of import nodes guarded by `try: ... except ImportError`."""
    optional: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, _TRY_NODES) and _catches_import_error(node):
            optional.update(_import_ids(node.body))
    return optional


def _catches_import_error(node: ast.Try) -> bool:
    caught: set[str] = set()
    for handler in node.handlers:
        if handler.type is None:  # bare `except:`
            caught.add("Exception")
        else:
            caught.update(n.id for n in ast.walk(handler.type)
                          if isinstance(n, ast.Name))
    return bool(caught & _OPTIONAL_IMPORT_EXC)


def _import_ids(statements: list[ast.stmt]) -> set[int]:
    return {id(sub) for stmt in statements for sub in ast.walk(stmt)
            if isinstance(sub, (ast.Import, ast.ImportFrom))}
