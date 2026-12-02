import json

import requests

import config

SYSTEM_PROMPT = (
    "You are an assistant answering questions about MSME (small business) "
    "companies using only the provided context. If the context doesn't "
    "contain the answer, say so plainly instead of guessing."
)

def build_prompt(question: str, chunks: list[dict], facts: str = None) -> str:
    parts = []
    if facts:
        parts.append(f"Known facts (from structured financial records):\n{facts}")
    if chunks:
        context = "\n\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks)
        parts.append(f"Context:\n{context}")
    else:
        parts.append("Context: (none available)")
    parts.append(f"Question: {question}")
    return "\n\n".join(parts)

def stream_answer(question: str, chunks: list[dict], facts: str = None):
    payload = {
        "model": config.MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(question, chunks, facts)},
        ],
        "options": {"num_ctx": config.NUM_CTX_DEFAULT},
        "keep_alive": config.KEEP_ALIVE,
        "stream": True,
    }
    with requests.post(f"{config.OLLAMA_HOST}/api/chat", json=payload, stream=True, timeout=600) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            content = data.get("message", {}).get("content", "")
            if content:
                yield content
            if data.get("done"):
                break

