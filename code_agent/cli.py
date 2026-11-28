"""Command line: `python -m code_agent {run,index,search} ...`."""
import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace

from .config import Config
from .retrieval import IndexNotFoundError, build_index, search
from .workflow import Agent
from .workspace import Repo

EXIT_WORDS = frozenset({"exit", "quit", "q"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="code_agent", description="Local Ollama-powered coding agent.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="start the interactive agent on a repo")
    run.add_argument("repo", nargs="?", default=".")
    run.add_argument("--model", help="Ollama model for planning and edits")
    run.set_defaults(handler=_cmd_run)

    index = sub.add_parser("index", help="(re)build a repo's search index")
    index.add_argument("repo", nargs="?", default=".")
    index.set_defaults(handler=_cmd_index)

    find = sub.add_parser("search", help="search a repo's index")
    find.add_argument("query", nargs="+")
    find.add_argument("--repo", default=".")
    find.set_defaults(handler=_cmd_search)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.handler(args)
    except IndexNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


# ---------- commands ----------

def _cmd_run(args: argparse.Namespace) -> None:
    config = Config()
    if args.model:
        config = replace(config, code_model=args.model)
    run_repl(Agent(Repo(args.repo), config))


def _cmd_index(args: argparse.Namespace) -> None:
    repo, config = Repo(args.repo), Config()
    print("Indexing:", repo.root)
    count = build_index(repo.root, repo.index_path, config.embed_model)
    print(f"Indexed {count} chunks -> {repo.index_path}")


def _cmd_search(args: argparse.Namespace) -> None:
    repo, config = Repo(args.repo), Config()
    for hit in search(" ".join(args.query), repo.index_path, config.embed_model):
        print(f"{hit.score:.3f}  {hit.file}:{hit.line}")


# ---------- interactive loop ----------

def run_repl(agent: Agent) -> None:
    print(f"Repo: {agent.repo.root}")
    print("Describe a task, or type 'exit' to quit.\n")
    while (task := _read_task()) is not None:
        if not task:
            continue
        if task.lower() in EXIT_WORDS:
            break
        _handle_safely(agent, task)


def _read_task() -> str | None:
    """The next task, or None on Ctrl-D / Ctrl-C."""
    try:
        return input("What should I do? > ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def _handle_safely(agent: Agent, task: str) -> None:
    try:
        agent.handle(task)
    except Exception as exc:  # Ollama down, missing index, etc.
        print(f"Error: {type(exc).__name__}: {exc}\n")
