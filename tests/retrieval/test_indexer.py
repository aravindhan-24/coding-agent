"""Building the embedding index (the embedding model is faked: see conftest)."""
import json

from code_agent.retrieval import indexer


# ---------- chunking ----------

def test_chunk_lines_windows_overlap_and_report_start_lines():
    text = "\n".join(f"l{i}" for i in range(1, 11))      # l1..l10
    chunks = list(indexer.chunk_lines(text, size=4, overlap=1))
    assert [start for start, _ in chunks] == [1, 4, 7, 10]
    assert chunks[0][1] == "l1\nl2\nl3\nl4"
    assert chunks[-1][1] == "l10"


def test_chunk_lines_skips_blank_text():
    assert list(indexer.chunk_lines("")) == []
    assert list(indexer.chunk_lines("\n\n  \n")) == []


def test_collect_chunks_only_reads_source_files_outside_skipped_dirs(make_repo):
    repo = make_repo({"app/a.py": "x = 1\n", "README.md": "# hi\n",
                      "data.csv": "1,2\n", ".git/hooks.py": "x = 1\n",
                      "__pycache__/c.py": "x = 1\n"})
    (open(repo.safe_path("bin.py"), "wb")).write(b"\xff\xfe\x00")   # not UTF-8
    files = {c["file"] for c in indexer.collect_chunks(repo.root)}
    assert files == {"app/a.py", "README.md"}


# ---------- building ----------

def test_build_index_writes_embedded_chunks_and_creates_directories(
        make_repo, fake_embed):
    repo = make_repo({"a.py": "x = 1\n"})
    count = indexer.build_index(repo.root, repo.index_path, "embed-model")
    saved = json.load(open(repo.index_path))
    assert count == len(saved) == 1
    assert saved[0]["file"] == "a.py" and saved[0]["embedding"]
    model, text = fake_embed[0][0], fake_embed[0][1]
    assert model == "embed-model"
    assert text == ["search_document: a.py\nx = 1"]


def test_embeddings_are_requested_in_batches(make_repo, fake_embed):
    repo = make_repo({f"f{i}.py": "x = 1\n" for i in range(20)})
    indexer.build_index(repo.root, repo.index_path, "m")
    assert [len(batch) for _, batch in fake_embed] == [16, 4]
