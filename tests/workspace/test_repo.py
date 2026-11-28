import os

import pytest

from code_agent.workspace import PathEscapeError


def test_safe_path_resolves_inside_the_repo(make_repo):
    repo = make_repo({"app/main.py": "x = 1\n"})
    assert repo.safe_path("app/main.py") == os.path.join(repo.root, "app", "main.py")


@pytest.mark.parametrize("rel", ["../outside.py", "app/../../outside.py", "/etc/passwd"])
def test_safe_path_refuses_paths_outside_the_repo(make_repo, rel):
    repo = make_repo()
    with pytest.raises(PathEscapeError):
        repo.safe_path(rel)


def test_safe_path_refuses_symlinks_that_leave_the_repo(make_repo, tmp_path_factory):
    repo = make_repo()
    outside = tmp_path_factory.mktemp("outside")
    os.symlink(outside, os.path.join(repo.root, "link"))
    with pytest.raises(PathEscapeError):
        repo.safe_path("link/secret.py")


def test_path_escape_is_a_value_error(make_repo):
    """Callers catch ValueError, so the specific type must stay compatible."""
    assert issubclass(PathEscapeError, ValueError)


def test_find_mentioned_by_relative_path_and_by_basename(make_repo):
    repo = make_repo({"app/main.py": "", "app/routers/users.py": "", "other.py": ""})
    assert repo.find_mentioned("edit app/main.py") == ["app/main.py"]
    assert repo.find_mentioned("look at users.py please") == ["app/routers/users.py"]


def test_find_mentioned_ignores_missing_files_and_escapes(make_repo):
    repo = make_repo({"a.py": ""})
    assert repo.find_mentioned("see ghost.py and ../../etc/passwd.txt") == []


def test_find_mentioned_normalizes_and_deduplicates(make_repo):
    repo = make_repo({"app/main.py": ""})
    assert repo.find_mentioned("./app/main.py and main.py") == ["app/main.py"]


def test_iter_files_skips_cache_and_vcs_directories(make_repo):
    repo = make_repo({"a.py": "", ".git/config": "", "__pycache__/a.pyc": "",
                      ".venv/lib.py": "", "node_modules/x.js": "",
                      ".code_agent/index.json": "", "pkg/b.py": ""})
    assert list(repo.iter_files()) == ["a.py", os.path.join("pkg", "b.py")]


def test_render_tree_marks_changed_files_and_hides_backups(make_repo):
    repo = make_repo({"a.py": "", "a.py.bak": "", "b.py": ""})
    tree = repo.render_tree({"b.py"})
    assert "  * b.py" in tree
    assert "    a.py" in tree
    assert ".bak" not in tree


def test_index_lives_in_the_repo_state_dir(make_repo):
    repo = make_repo()
    assert repo.index_path == os.path.join(repo.root, ".code_agent", "index.json")
