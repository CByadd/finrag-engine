import io
import logging
import shutil
import threading

import requests
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import config
import sql_router
from embed import clear_collection, embed_pending_iter, get_client
from export_excel import build_workbook
from generate import stream_answer
from ingest import clear_database, ensure_schema, ingest_all_iter
from llm_extract import llm_extract_all_iter
from parse_financials import extract_all_iter
from retrieve import retrieve

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("msme_rag")

app = FastAPI(title="MSME RAG Backend")

config.DATA_DIR.mkdir(parents=True, exist_ok=True)
with config.connect_db() as _conn:
    ensure_schema(_conn)

qdrant_client = get_client()

_pipeline_lock = threading.Lock()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AskRequest(BaseModel):
    question: str

def _ollama_error_message(e: Exception) -> str:
    if isinstance(e, requests.exceptions.Timeout):
        return (
            "Ollama didn't respond in time. This usually means the model is still loading "
            "under memory pressure (check how much RAM is free) rather than a real failure -- "
            "try again once other apps are closed."
        )
    if isinstance(e, requests.exceptions.ConnectionError):
        return f"Could not reach Ollama at {config.OLLAMA_HOST} -- is it running?"
    return str(e)

def _safe_stream(gen):
    try:
        yield from gen
    except Exception as e:
        logger.exception("Streaming response failed")
        yield f"\n[Error] {_ollama_error_message(e)}\n"

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/status")
def status():
    conn = config.connect_db()
    try:
        msme_count = conn.execute("SELECT COUNT(*) FROM msme").fetchone()[0]
        document_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        chunk_count = conn.execute("SELECT COUNT(*) FROM chunks_meta").fetchone()[0]
        financials_count = conn.execute("SELECT COUNT(DISTINCT msme_id) FROM financials").fetchone()[0]
        companies = conn.execute(
            "SELECT msme_id, company_name, industry FROM msme ORDER BY company_name"
        ).fetchall()
    finally:
        conn.close()
    return {
        "msme_count": msme_count,
        "document_count": document_count,
        "chunk_count": chunk_count,
        "companies_with_financials": financials_count,
        "companies": [
            {"msme_id": mid, "company_name": name, "industry": industry}
            for mid, name, industry in companies
        ],
    }

@app.get("/fields")
def fields():
    conn = config.connect_db()
    try:
        rows = conn.execute(
            "SELECT DISTINCT table_name, field_name FROM entity_fields ORDER BY table_name, field_name"
        ).fetchall()
    finally:
        conn.close()
    return {"fields": [{"table_name": t, "field_name": f} for t, f in rows]}

@app.get("/export")
def export():
    wb = build_workbook(config.DB_PATH)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    headers = {"Content-Disposition": 'attachment; filename="msme_dataset.xlsx"'}
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )

@app.post("/ask")
async def ask(req: AskRequest):
    logger.info("Question received: %s", req.question)
    conn = config.connect_db()
    try:
        plan = sql_router.route(conn, req.question)
        if plan:
            logger.info("Answered via SQL router: %s", plan)
            text = sql_router.answer(conn, plan)
            return StreamingResponse(iter([text]), media_type="text/plain")

        msme_ids = sql_router.find_relevant_companies(conn, req.question)
        facts = "\n\n".join(sql_router.company_summary(conn, mid) for mid in msme_ids) if msme_ids else None

        try:
            chunks = retrieve(req.question, conn, qdrant_client, msme_ids=msme_ids or None)
        except Exception as e:
            logger.exception("retrieve() failed")
            return StreamingResponse(iter([_ollama_error_message(e)]), media_type="text/plain")
    finally:
        conn.close()
    return StreamingResponse(
        _safe_stream(stream_answer(req.question, chunks, facts=facts)), media_type="text/plain"
    )

RAW_DIR = config.DATA_DIR / "raw"

def _drain_with_progress(gen):
    try:
        while True:
            yield next(gen) + "\n"
    except StopIteration as stop:
        return stop.value

def _with_pipeline_lock(gen):
    try:
        yield from gen
    finally:
        _pipeline_lock.release()

def _upload_progress(filename: str):
    yield f"Saved {filename}\n"

    yield "Ingesting documents...\n"
    new_docs = yield from _drain_with_progress(ingest_all_iter(RAW_DIR, config.DB_PATH))

    yield "Embedding new chunks...\n"
    new_chunks = yield from _drain_with_progress(embed_pending_iter(config.DB_PATH, qdrant_client))

    yield "Extracting structured financials...\n"
    structured = yield from _drain_with_progress(extract_all_iter(RAW_DIR, config.DB_PATH))

    logger.info(
        "Upload processed: %d new document(s), %d new chunk(s) embedded, %d MSME(s) with structured financials",
        new_docs, new_chunks, structured,
    )
    yield (
        f"Done: {new_docs} new document(s), {new_chunks} new chunk(s) embedded, "
        f"{structured} MSME(s) with structured financials.\n"
    )

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".zip"):
        raise HTTPException(400, "Only .zip files are accepted")

    if not _pipeline_lock.acquire(blocking=False):
        raise HTTPException(409, "Another ingestion or clear operation is already in progress.")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dest = RAW_DIR / file.filename
    with dest.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            out.write(chunk)

    logger.info("Ingesting uploaded file: %s", file.filename)
    return StreamingResponse(
        _with_pipeline_lock(_safe_stream(_upload_progress(file.filename))), media_type="text/plain"
    )

def _extract_fields_progress():
    yield "Extracting fields with the local LLM (slow -- one model call per document)...\n"
    count = yield from _drain_with_progress(llm_extract_all_iter(RAW_DIR, config.DB_PATH))
    yield f"Done: LLM-extracted fields for {count} document(s).\n"

@app.post("/extract-fields")
async def extract_fields_endpoint():
    if not _pipeline_lock.acquire(blocking=False):
        raise HTTPException(409, "Another ingestion or clear operation is already in progress.")
    return StreamingResponse(
        _with_pipeline_lock(_safe_stream(_extract_fields_progress())), media_type="text/plain"
    )

@app.post("/clear")
def clear():
    if not _pipeline_lock.acquire(blocking=False):
        raise HTTPException(409, "An ingestion is currently in progress. Wait for it to finish before clearing.")
    try:
        conn = config.connect_db()
        try:
            clear_database(conn)
        finally:
            conn.close()

        clear_collection(qdrant_client)

        if RAW_DIR.exists():
            shutil.rmtree(RAW_DIR)

        logger.info("Cleared all ingested data")
        return {"status": "cleared"}
    finally:
        _pipeline_lock.release()

