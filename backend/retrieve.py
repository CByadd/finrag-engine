import re
import sqlite3

from qdrant_client import QdrantClient

import config
from embed import COLLECTION, embed_texts

RRF_K = 60

def _fts_query(question: str) -> str:
    words = re.findall(r"\w+", question)
    return " OR ".join(f'"{w}"' for w in words)

def keyword_search(conn: sqlite3.Connection, question: str, limit: int) -> list[str]:
    fts_query = _fts_query(question)
    if not fts_query:
        return []
    rows = conn.execute(
        "SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY rank LIMIT ?",
        (fts_query, limit),
    ).fetchall()
    return [r[0] for r in rows]

def vector_search(client: QdrantClient, question: str, limit: int) -> list[str]:
    vector = embed_texts([question])[0]
    hits = client.query_points(COLLECTION, query=vector, limit=limit).points
    return [h.payload["chunk_id"] for h in hits]

def rrf_fuse(*ranked_lists: list[str], k: int = RRF_K) -> list[str]:
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank + 1)
    return sorted(scores, key=scores.get, reverse=True)

def _filter_by_msme(conn: sqlite3.Connection, chunk_ids: list[str], msme_ids: list[str]) -> list[str]:
    if not chunk_ids or not msme_ids:
        return chunk_ids
    chunk_placeholders = ",".join("?" * len(chunk_ids))
    msme_placeholders = ",".join("?" * len(msme_ids))
    rows = conn.execute(
        f"SELECT chunk_id FROM chunks_meta WHERE chunk_id IN ({chunk_placeholders}) "
        f"AND msme_id IN ({msme_placeholders})",
        list(chunk_ids) + list(msme_ids),
    ).fetchall()
    allowed = {r[0] for r in rows}
    return [c for c in chunk_ids if c in allowed]

def retrieve(
    question: str,
    conn: sqlite3.Connection,
    client: QdrantClient,
    top_k: int = None,
    msme_ids: list[str] = None,
) -> list[dict]:
    top_k = top_k or config.TOP_K_FINAL
    fetch_k = top_k * (6 if msme_ids else 2)
    kw_ids = keyword_search(conn, question, fetch_k)
    vec_ids = vector_search(client, question, fetch_k)
    if msme_ids:
        kw_ids = _filter_by_msme(conn, kw_ids, msme_ids)
        vec_ids = _filter_by_msme(conn, vec_ids, msme_ids)
    fused = rrf_fuse(kw_ids, vec_ids)[:top_k]

    if not fused:
        return []
    placeholders = ",".join("?" * len(fused))
    rows = conn.execute(
        f"SELECT chunk_id, text FROM chunks_fts WHERE chunk_id IN ({placeholders})", fused
    ).fetchall()
    text_by_id = dict(rows)
    return [{"chunk_id": cid, "text": text_by_id[cid]} for cid in fused if cid in text_by_id]

if __name__ == "__main__":
    import sys

    from embed import get_client

    question = " ".join(sys.argv[1:]) or "What is the average revenue growth?"
    qclient = get_client()
    dbconn = config.connect_db()
    for r in retrieve(question, dbconn, qclient):
        print(r["chunk_id"], "-", r["text"][:120])

