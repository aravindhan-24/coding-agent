"""Helpers over `symtable` scopes and the AST."""
import ast
import symtable
from collections.abc import Iterator


def iter_scopes(table: symtable.SymbolTable) -> Iterator[symtable.SymbolTable]:
    """The table itself, then every nested function/class/lambda scope."""
    yield table
    for child in table.get_children():
        yield from iter_scopes(child)


def module_bindings(top: symtable.SymbolTable) -> set[str]:
    """Names bound at module level (incl. `global x` assigned in a function)."""
    names: set[str] = set()
    for scope in iter_scopes(top):
        for symbol in scope.get_symbols():
            if _binds_at_module_level(scope is top, symbol):
                names.add(symbol.get_name())
    return names


def _binds_at_module_level(is_module_scope: bool, symbol: symtable.Symbol) -> bool:
    if is_module_scope:
        return (symbol.is_assigned() or symbol.is_imported()
                or symbol.is_namespace())
    return symbol.is_declared_global() and symbol.is_assigned()


def has_star_import(tree: ast.AST) -> bool:
    """True if the file has `from x import *` (its names are then unknowable)."""
    return any(isinstance(node, ast.ImportFrom)
               and any(alias.name == "*" for alias in node.names)
               for node in ast.walk(tree))
