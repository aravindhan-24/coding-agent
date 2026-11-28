"""Resolve imports to files inside the repo, without importing anything."""
import ast
import importlib.util
import os
import symtable

from .scopes import has_star_import, module_bindings


def is_installed(top_level: str) -> bool:
    """Is a top-level module/package findable by this interpreter?"""
    try:
        return importlib.util.find_spec(top_level) is not None
    except (ImportError, ValueError, AttributeError):
        return True  # can't tell; don't raise a false alarm


class LocalModules:
    """Looks up repo-local modules and what they define (cached per file)."""

    def __init__(self, roots: list[str]) -> None:
        self.roots = roots
        self._names: dict[str, set[str] | None] = {}

    def resolve(self, parts: list[str], roots: list[str] | None = None) -> str | None:
        """Path of module a.b.c: a .py file or a package directory, else None."""
        for root in roots or self.roots:
            if not parts:
                return root if os.path.isdir(root) else None
            base = os.path.join(root, *parts)
            if os.path.isfile(base + ".py"):
                return base + ".py"
            if os.path.isdir(base):
                return base
        return None

    def importable_names(self, target: str) -> set[str] | None:
        """Names `from <target> import name` can pull in; None if unknowable."""
        if os.path.isfile(target):
            return self._module_names(target)
        return self._package_names(target)

    def _package_names(self, target: str) -> set[str] | None:
        names: set[str] = set()
        init = os.path.join(target, "__init__.py")
        if os.path.isfile(init):
            defined = self._module_names(init)
            if defined is None:
                return None
            names |= defined
        return names | _submodule_names(target)

    def _module_names(self, path: str) -> set[str] | None:
        if path not in self._names:
            self._names[path] = _read_module_names(path)
        return self._names[path]


def _submodule_names(package_dir: str) -> set[str]:
    names = set()
    for entry in os.listdir(package_dir):
        if entry.endswith(".py"):
            names.add(entry[:-3])
        elif os.path.isdir(os.path.join(package_dir, entry)):
            names.add(entry)
    return names


def _read_module_names(path: str) -> set[str] | None:
    """Top-level names a file defines, or None if they can't be known
    (unparsable, `import *`, or a module-level __getattr__)."""
    try:
        with open(path, encoding="utf-8") as fh:
            source = fh.read()
        tree = ast.parse(source, path)
        if has_star_import(tree):
            return None
        names = module_bindings(symtable.symtable(source, path, "exec"))
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return None
    return None if "__getattr__" in names else names
