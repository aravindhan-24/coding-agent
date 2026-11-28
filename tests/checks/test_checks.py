"""The post-edit error check: unresolved imports, undefined names, syntax."""
import sys

import pytest

from code_agent.checks import find_errors


@pytest.fixture
def repo(make_repo):
    return make_repo({
        "pkg/__init__.py": "from .core import helper\n",
        "pkg/core.py": "def helper(): return 1\nclass Thing: pass\nCONST = 2\n",
        "pkg/star.py": "from os.path import *\n",
        "pkg/ok_sibling.py": "",
        "pkg/sub/__init__.py": "",
        "pkg/sub/leaf.py": "x = 1\n",
    })


@pytest.fixture
def errors_in(repo):
    """errors_in(source) -> findings for `source` saved as pkg/case.py."""
    def _check(source, name="pkg/case.py"):
        path = repo.safe_path(name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(source)
        return find_errors(path, repo.root)
    return _check


CLEAN = """
import os, json
from pkg import helper
from pkg.core import Thing, CONST
from pkg.sub import leaf
from pkg.sub.leaf import x
from . import ok_sibling

def f(a, *r, **k):
    global G
    G = 1
    return [i for i in r if i] + [helper(), Thing, CONST, leaf, x, os, json, len(k)]

class C:
    y = CONST
    def m(self):
        return __class__, self.y, __name__, __file__

lam = lambda q: q + G

try:
    import ujson_not_installed
except ImportError:
    ujson_not_installed = None

with open('x') as fh, open('y') as gh:
    print(fh, gh)
for idx, (a, b) in enumerate([(1, 2)]):
    print(idx, a, b)
match 1:
    case n if n:
        print(n)
if (m := 3):
    print(m)
"""


def test_valid_code_is_clean(errors_in):
    assert errors_in(CLEAN) == []


@pytest.mark.skipif(sys.version_info < (3, 12), reason="PEP 695 syntax")
def test_type_parameter_syntax_is_understood(errors_in):
    assert errors_in("def g[T](v: T) -> T:\n    return v\n") == []


@pytest.mark.parametrize("source, expected", [
    ("from pkg.nope import thing\n", "no module 'pkg.nope' in the repo"),
    ("from pkg.core import helper, ghost\n", "cannot import name 'ghost' from 'pkg.core'"),
    ("import pkg.nothere\n", "no module 'pkg.nothere' in the repo"),
    ("import definitely_not_a_real_pkg_xyz\n", "no module named 'definitely_not_a_real_pkg_xyz'"),
    ("from definitely_not_a_real_pkg_xyz import a\n", "no module named 'definitely_not_a_real_pkg_xyz'"),
    ("from .nothere import x\n", "relative import '.nothere' not found"),
    ("from . import nothere\n", "cannot import name 'nothere' from '.'"),
    ("print(undefined_thing)\n", "undefined name 'undefined_thing'"),
    ("def f():\n    return missing_in_func + 1\n", "undefined name 'missing_in_func'"),
    ("class C:\n    y = missing_in_class\n", "undefined name 'missing_in_class'"),
    ("class D(MissingBase): pass\n", "undefined name 'MissingBase'"),
    ("lam = lambda q: q + missing4\n", "undefined name 'missing4'"),
    ("def f(:\n    pass\n", "syntax error"),
    ("def f():\n    nonlocal zz\n", "syntax error"),
    ("return 1\n", "syntax error"),   # only compile() catches this, not ast.parse
], ids=lambda value: value[:30] if isinstance(value, str) else None)
def test_detects_errors(errors_in, source, expected):
    found = errors_in(source)
    assert found, "expected an error"
    assert any(expected in line for line in found), found


def test_messages_name_file_and_line(errors_in):
    found = errors_in("import os\n\nprint(os)\nprint(nope)\n")
    assert found == ["pkg/case.py:4: undefined name 'nope'"]


def test_each_undefined_name_is_reported_once_at_first_use(errors_in):
    found = errors_in("print(nope)\nprint(nope)\n")
    assert found == ["pkg/case.py:1: undefined name 'nope'"]


def test_star_import_disables_the_undefined_name_check(errors_in):
    assert errors_in("from pkg.star import *\nprint(join)\n") == []


def test_optional_import_guarded_by_except_importerror_is_allowed(errors_in):
    source = "try:\n    import nope_pkg_xyz\nexcept ImportError:\n    nope_pkg_xyz = None\n"
    assert errors_in(source) == []


def test_unguarded_try_import_is_still_checked(errors_in):
    source = "try:\n    import nope_pkg_xyz\nexcept KeyError:\n    pass\n"
    assert errors_in(source)


def test_package_submodule_can_be_imported_by_name(errors_in):
    assert errors_in("from pkg import core, sub\n") == []


def test_non_python_files_are_skipped(repo):
    path = repo.safe_path("notes.md")
    open(path, "w").write("import nonsense")
    assert find_errors(path, repo.root) == []


def test_undecodable_file_is_reported_not_raised(repo):
    path = repo.safe_path("pkg/binary.py")
    open(path, "wb").write(b"\xff\xfe\x00bad")
    [message] = find_errors(path, repo.root)
    assert message.startswith("pkg/binary.py: cannot read")
