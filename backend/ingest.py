import hashlib
import sqlite3
import sys
import zipfile
from pathlib import Path

import fitz
import docx
import openpyxl

import config

EXTRACTORS = {}

def _extract_txt(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")

def _extract_pdf(path: Path) -> str:
    with fitz.open(path) as pdf:
        return "\n".join(page.get_text() for page in pdf)

def _extract_docx(path: Path) -> str:
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for table in d.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)

def _extract_xlsx(path: Path) -> str:
    wb = openpyxl.load_workbook(path, data_only=True)
    lines = []
    for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)

EXTRACTORS = {
    ".txt": _extract_txt,
    ".pdf": _extract_pdf,
    ".docx": _extract_docx,
    ".xlsx": _extract_xlsx,
}

DOC_TYPE_KEYWORDS = {
    "financ": "financial_history",
    "propos": "business_proposal",
    "idea": "business_proposal",
    "detail": "company_details",
    "profile": "company_details",
}

def infer_doc_type(filename: str) -> str:
    name = filename.lower()
    for keyword, doc_type in DOC_TYPE_KEYWORDS.items():
        if keyword in name:
            return doc_type
    return "other"

def extract_zips_recursive(root: Path) -> None:
    changed = True
    while changed:
        changed = False
        for zpath in root.rglob("*.zip"):
            extract_dir = zpath.with_suffix("")
            if extract_dir.exists():
                continue
            with zipfile.ZipFile(zpath) as zf:
                zf.extractall(extract_dir)
            changed = True

def hash_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def chunk_text(text: str, size: int = 800, overlap: int = 100):
    text = text.strip()
    start = 0
    while start < len(text):
        chunk = text[start:start + size].strip()
        if chunk:
            yield chunk
        start += size - overlap

def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(config.SCHEMA_PATH.read_text(encoding="utf-8"))

TABLES = [
    "chunks_fts", "ingestion_log", "chunks_meta", "documents", "debt",
    "ratios", "cash_flow", "balance_sheet", "financials", "entity_fields", "msme",
]

def clear_database(conn: sqlite3.Connection) -> None:
    for table in TABLES:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.commit()
    ensure_schema(conn)

def already_ingested(conn: sqlite3.Connection, source_file: str, file_hash: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM documents WHERE source_file = ? AND file_hash = ?",
        (source_file, file_hash),
    ).fetchone()
    return row is not None

def log(conn: sqlite3.Connection, msme_id: str, file: str, status: str, error: str | None) -> None:
    conn.execute(
        "INSERT INTO ingestion_log (msme_id, file, status, error) VALUES (?, ?, ?, ?)",
        (msme_id, file, status, error),
    )

def ingest_file(conn: sqlite3.Connection, root: Path, path: Path) -> None:
    msme_id = path.parent.name
    rel_path = str(path.relative_to(root))
    file_hash = hash_file(path)

    if already_ingested(conn, rel_path, file_hash):
        log(conn, msme_id, rel_path, "skipped_duplicate", None)
        return False

    text = EXTRACTORS[path.suffix.lower()](path)
    doc_type = infer_doc_type(path.name)

    conn.execute("INSERT OR IGNORE INTO msme (msme_id) VALUES (?)", (msme_id,))
    cur = conn.execute(
        "INSERT INTO documents (msme_id, doc_type, source_file, file_hash) VALUES (?, ?, ?, ?)",
        (msme_id, doc_type, rel_path, file_hash),
    )
    doc_id = cur.lastrowid

    for i, chunk in enumerate(chunk_text(text)):
        chunk_id = f"{doc_id}_{i}"
        conn.execute(
            "INSERT INTO chunks_meta (chunk_id, doc_id, msme_id) VALUES (?, ?, ?)",
            (chunk_id, doc_id, msme_id),
        )
        conn.execute("INSERT INTO chunks_fts (chunk_id, text) VALUES (?, ?)", (chunk_id, chunk))

    log(conn, msme_id, rel_path, "ok", None)
    return True

def ingest_all_iter(raw_dir: Path, db_path: Path):
    raw_dir.mkdir(parents=True, exist_ok=True)
    extract_zips_recursive(raw_dir)

    conn = config.connect_db(db_path)
    ensure_schema(conn)
    ingested = 0
    try:
        files = [
            p for p in sorted(raw_dir.rglob("*"))
            if p.is_file() and p.suffix.lower() in EXTRACTORS
        ]
        for i, path in enumerate(files, 1):
            msme_id = path.parent.name
            rel_path = str(path.relative_to(raw_dir))
            try:
                if ingest_file(conn, raw_dir, path):
                    ingested += 1
                    yield f"[{i}/{len(files)}] ingested {rel_path}"
                else:
                    yield f"[{i}/{len(files)}] skipped (already ingested) {rel_path}"
            except Exception as e:
                log(conn, msme_id, rel_path, "error", str(e))
                yield f"[{i}/{len(files)}] error on {rel_path}: {e}"
            conn.commit()
    finally:
        conn.close()
    return ingested

def ingest_all(raw_dir: Path, db_path: Path) -> int:
    gen = ingest_all_iter(raw_dir, db_path)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value

if __name__ == "__main__":
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else config.DATA_DIR / "raw"
    gen = ingest_all_iter(raw, config.DB_PATH)
    try:
        while True:
            print(next(gen))
    except StopIteration as stop:
        print(f"Ingested {stop.value} new file(s) from {raw} into {config.DB_PATH}")

