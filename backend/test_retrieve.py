import shutil
import sqlite3
import tempfile
from pathlib import Path

import config
from embed import already_embedded_ids, clear_collection, embed_pending, get_client
from retrieve import retrieve

CHUNK_A = ("doc1_0", "Acme Corp revenue grew 20 percent in fiscal year 2024.")
CHUNK_B = ("doc2_0", "Beta Industries reported a net loss from supply chain disruption.")

def seed_chunks(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.execute("INSERT INTO documents (doc_id, msme_id, source_file) VALUES (1, 'ACME', 'a.txt')")
    conn.execute("INSERT INTO documents (doc_id, msme_id, source_file) VALUES (2, 'BETA', 'b.txt')")
    for chunk_id, text in (CHUNK_A, CHUNK_B):
        conn.execute("INSERT INTO chunks_fts (chunk_id, text) VALUES (?, ?)", (chunk_id, text))
    conn.execute("INSERT INTO chunks_meta (chunk_id, doc_id, msme_id) VALUES (?, 1, 'ACME')", (CHUNK_A[0],))
    conn.execute("INSERT INTO chunks_meta (chunk_id, doc_id, msme_id) VALUES (?, 2, 'BETA')", (CHUNK_B[0],))
    conn.commit()
    conn.close()

def test_hybrid_retrieval_finds_right_chunk():
    tmp = Path(tempfile.mkdtemp())
    try:
        db_path = tmp / "test.db"
        qdrant_path = tmp / "qdrant"
        seed_chunks(db_path)

        client = get_client(path=qdrant_path)
        embedded = embed_pending(db_path, client)
        assert embedded == 2

        conn = sqlite3.connect(db_path)

        kw_results = retrieve("Beta Industries supply chain", conn, client, top_k=2)
        assert kw_results[0]["chunk_id"] == CHUNK_B[0]

        semantic_results = retrieve("which company's sales increased this year", conn, client, top_k=2)
        assert semantic_results[0]["chunk_id"] == CHUNK_A[0]

        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_msme_ids_narrows_results():
    tmp = Path(tempfile.mkdtemp())
    try:
        db_path = tmp / "test.db"
        qdrant_path = tmp / "qdrant"
        seed_chunks(db_path)

        client = get_client(path=qdrant_path)
        embed_pending(db_path, client)

        conn = sqlite3.connect(db_path)

        both = retrieve("company", conn, client, top_k=5)
        assert {r["chunk_id"] for r in both} == {CHUNK_A[0], CHUNK_B[0]}

        narrowed = retrieve("company", conn, client, top_k=5, msme_ids=["ACME"])
        assert [r["chunk_id"] for r in narrowed] == [CHUNK_A[0]]

        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_clear_collection_empties_qdrant():
    tmp = Path(tempfile.mkdtemp())
    try:
        db_path = tmp / "test.db"
        qdrant_path = tmp / "qdrant"
        seed_chunks(db_path)

        client = get_client(path=qdrant_path)
        embed_pending(db_path, client)
        assert len(already_embedded_ids(client)) == 2

        clear_collection(client)
        assert already_embedded_ids(client) == set()

        embedded_again = embed_pending(db_path, client)
        assert embedded_again == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    test_hybrid_retrieval_finds_right_chunk()
    test_msme_ids_narrows_results()
    test_clear_collection_empties_qdrant()
    print("Phase 1 retrieval self-check passed.")

