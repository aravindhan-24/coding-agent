"""Build the embedding index the planner searches for relevant code."""
import json
import os
from collections.abc import Iterator

import ollama

from ..config import INDEXED_EXTENSIONS, SKIP_DIRS

EMBED_BATCH_SIZE = 16
CHUNK_LINES = 60
CHUNK_OVERLAP = 10

Chunk = dict  # {"file": str, "line": int, "text": str, "embedding": list[float]}


def chunk_lines(text: str, size: int = CHUNK_LINES,
                overlap: int = CHUNK_OVERLAP) -> Iterator[tuple[int, str]]:
    """Yield (1-based start line, text) windows over `text`."""
    lines = text.splitlines()
    step = size - overlap
    for start in range(0, max(len(lines), 1), step):
        piece = "\n".join(lines[start:start + size])
        if piece.strip():
            yield start + 1, piece


def iter_source_files(root: str) -> Iterator[str]:
    """Absolute paths of indexable files under root."""
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if os.path.splitext(name)[1] in INDEXED_EXTENSIONS:
                yield os.path.join(dirpath, name)


def read_text(path: str) -> str | None:
    """File contents, or None if it isn't valid UTF-8."""
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except UnicodeDecodeError:
        return None


def collect_chunks(root: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in iter_source_files(root):
        text = read_text(path)
        if text is None:
            continue
        rel = os.path.relpath(path, root)
        chunks.extend({"file": rel, "line": line, "text": piece}
                      for line, piece in chunk_lines(text))
    return chunks


def attach_embeddings(chunks: list[Chunk], model: str) -> None:
    """Add an "embedding" to every chunk, embedding in batches."""
    inputs = [f"search_document: {c['file']}\n{c['text']}" for c in chunks]
    for start in range(0, len(inputs), EMBED_BATCH_SIZE):
        batch = slice(start, start + EMBED_BATCH_SIZE)
        response = ollama.embed(model=model, input=inputs[batch])
        for chunk, embedding in zip(chunks[batch], response["embeddings"]):
            chunk["embedding"] = embedding


def save_index(chunks: list[Chunk], out: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(chunks, fh)


def build_index(root: str, out: str, embed_model: str) -> int:
    """Index every source file under root into `out`. Returns the chunk count."""
    chunks = collect_chunks(root)
    attach_embeddings(chunks, embed_model)
    save_index(chunks, out)
    return len(chunks)
