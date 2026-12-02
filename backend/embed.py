import sqlite3
import uuid

import requests
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, Filter, FilterSelector, PointStruct, VectorParams

import config

COLLECTION = "chunks"
VECTOR_SIZE = 1024

def embed_texts(texts: list[str]) -> list[list[float]]:
    r = requests.post(
        f"{config.OLLAMA_HOST}/api/embed",
        json={"model": config.EMBED_MODEL, "input": texts},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["embeddings"]

def point_id(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_OID, chunk_id))

def get_client(path=None) -> QdrantClient:
    client = QdrantClient(path=str(path or config.QDRANT_PATH))
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
    return client

def clear_collection(client: QdrantClient) -> None:
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        return
    client.delete(COLLECTION, points_selector=FilterSelector(filter=Filter()))

def already_embedded_ids(client: QdrantClient) -> set[str]:
    ids = set()
    offset = None
    while True:
        points, offset = client.scroll(
            COLLECTION, with_payload=True, with_vectors=False, limit=256, offset=offset
        )
        ids.update(p.payload["chunk_id"] for p in points)
        if offset is None:
            break
    return ids

def embed_pending_iter(db_path, client: QdrantClient, batch_size: int = 32):
    conn = config.connect_db(db_path)
    rows = conn.execute("SELECT chunk_id, text FROM chunks_fts").fetchall()
    conn.close()

    done_ids = already_embedded_ids(client)
    pending = [(cid, text) for cid, text in rows if cid not in done_ids]
    total = len(pending)

    for i in range(0, total, batch_size):
        batch = pending[i:i + batch_size]
        vectors = embed_texts([text for _, text in batch])
        points = [
            PointStruct(id=point_id(cid), vector=vec, payload={"chunk_id": cid})
            for (cid, _), vec in zip(batch, vectors)
        ]
        client.upsert(COLLECTION, points=points)
        done = min(i + batch_size, total)
        yield f"embedded {done}/{total} chunk(s)"

    return total

def embed_pending(db_path, client: QdrantClient, batch_size: int = 32) -> int:
    gen = embed_pending_iter(db_path, client, batch_size)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value

if __name__ == "__main__":
    qclient = get_client()
    gen = embed_pending_iter(config.DB_PATH, qclient)
    try:
        while True:
            print(next(gen))
    except StopIteration as stop:
        print(f"Embedded {stop.value} new chunk(s) into Qdrant at {config.QDRANT_PATH}")

