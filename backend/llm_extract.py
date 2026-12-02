import json
import sqlite3
from pathlib import Path

import requests

import config
from ingest import EXTRACTORS

EXTRACT_PROMPT = (
    "You are extracting structured data from a business document. "
    "Read the text below and extract every meaningful fact as JSON. "
    "Return a JSON object where each top-level key is a category name "
    '(e.g. "company_profile", "promoters"). Each category value is EITHER '
    "a single object of field:value pairs (one instance), OR an array of objects "
    "(multiple instances, like multiple promoters or multiple risks). Use field "
    "names based on how the document itself labels things. Do not invent facts "
    "that are not in the text. Return ONLY the JSON object, nothing else.\n\n"
    "Document:\n{text}"
)

EXTRACTABLE_DOC_TYPES = ("company_details", "business_proposal")


def extract_fields(text: str) -> dict:
    payload = {
        "model": config.MODEL,
        "messages": [{"role": "user", "content": EXTRACT_PROMPT.format(text=text)}],
        "format": "json",
        "options": {"num_ctx": config.NUM_CTX_HEAVY},
        "keep_alive": config.KEEP_ALIVE,
        "stream": False,
    }
    r = requests.post(f"{config.OLLAMA_HOST}/api/chat", json=payload, timeout=900)
    r.raise_for_status()
    content = r.json()["message"]["content"]
    return json.loads(content)


def _stringify(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    return str(value)


def flatten_to_rows(data: dict) -> list[tuple[str, int, str, str]]:
    rows = []
    for table_name, value in data.items():
        if isinstance(value, list):
            for i, item in enumerate(value):
                if isinstance(item, dict):
                    for field_name, field_value in item.items():
                        rows.append((table_name, i, field_name, _stringify(field_value)))
                else:
                    rows.append((table_name, i, "value", _stringify(item)))
        elif isinstance(value, dict):
            for field_name, field_value in value.items():
                rows.append((table_name, 0, field_name, _stringify(field_value)))
        else:
            rows.append(("summary", 0, table_name, _stringify(value)))
    return rows


def store_fields(conn: sqlite3.Connection, msme_id: str, rows, extracted_by: str = "llm") -> None:
    for table_name, row_index, field_name, field_value in rows:
        conn.execute(
            "INSERT OR REPLACE INTO entity_fields "
            "(msme_id, table_name, row_index, field_name, field_value, extracted_by) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (msme_id, table_name, row_index, field_name, field_value, extracted_by),
        )


def llm_extract_all_iter(raw_dir: Path, db_path, msme_ids: list[str] = None):
    conn = config.connect_db(db_path)
    if msme_ids:
        placeholders = ",".join("?" * len(msme_ids))
        rows = conn.execute(
            f"SELECT msme_id, doc_type, source_file FROM documents "
            f"WHERE doc_type IN (?, ?) AND msme_id IN ({placeholders})",
            (*EXTRACTABLE_DOC_TYPES, *msme_ids),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT msme_id, doc_type, source_file FROM documents WHERE doc_type IN (?, ?)",
            EXTRACTABLE_DOC_TYPES,
        ).fetchall()

    extracted = 0
    for i, (msme_id, doc_type, source_file) in enumerate(rows, 1):
        path = raw_dir / source_file
        try:
            text = EXTRACTORS[path.suffix.lower()](path)
            data = extract_fields(text)
            flat_rows = flatten_to_rows(data)
            store_fields(conn, msme_id, flat_rows)
            conn.commit()
            extracted += 1
            yield f"[{i}/{len(rows)}] extracted {len(flat_rows)} field(s) for {msme_id} ({doc_type})"
        except Exception as e:
            yield f"[{i}/{len(rows)}] error extracting {msme_id} ({doc_type}): {e}"

    conn.close()
    return extracted


def llm_extract_all(raw_dir: Path, db_path) -> int:
    gen = llm_extract_all_iter(raw_dir, db_path)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value


if __name__ == "__main__":
    import sys

    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else config.DATA_DIR / "raw"
    gen = llm_extract_all_iter(raw, config.DB_PATH)
    try:
        while True:
            print(next(gen))
    except StopIteration as stop:
        print(f"LLM-extracted fields for {stop.value} document(s) into {config.DB_PATH}")
