"""Find names that are read but never defined anywhere in the file."""
import ast
import builtins
import symtable

from .issue import Issue
from .scopes import has_star_import, iter_scopes, module_bindings

_BUILTINS = frozenset(dir(builtins))
# Exist without being assigned anywhere in the file.
_IMPLICIT = frozenset({
    "__name__", "__file__", "__doc__", "__package__", "__spec__",
    "__loader__", "__builtins__", "__path__", "__cached__",
    "__class__", "__annotations__", "__module__", "__qualname__",
})


def find_undefined_names(source: str, filename: str, tree: ast.AST) -> list[Issue]:
    if has_star_import(tree):
        return []  # can't know what `from x import *` provides
    top = symtable.symtable(source, filename, "exec")
    missing = _unresolved_globals(top)
    return [Issue(line, f"undefined name '{name}'")
            for name, line in _first_use_lines(tree, missing).items()]


def _unresolved_globals(top: symtable.SymbolTable) -> set[str]:
    defined = module_bindings(top)
    missing = set()
    for scope in iter_scopes(top):
        for symbol in scope.get_symbols():
            name = symbol.get_name()
            if (symbol.is_global() and symbol.is_referenced()
                    and name not in defined
                    and name not in _BUILTINS and name not in _IMPLICIT):
                missing.add(name)
    return missing


def _first_use_lines(tree: ast.AST, names: set[str]) -> dict[str, int]:
    first: dict[str, int] = {}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                and node.id in names):
            first[node.id] = min(node.lineno, first.get(node.id, node.lineno))
    return first
