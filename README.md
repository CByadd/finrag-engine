# FinRAG Engine

Offline Retrieval-Augmented Generation (RAG), structured financial document extraction, and hybrid SQL routing powered by local LLMs.

## Architecture

- **`backend/ingest.py` & `backend/parse_financials.py`**: Document ingestion and structured financial parsing.
- **`backend/embed.py` & `backend/retrieve.py`**: Local vector embedding and semantic retrieval pipeline.
- **`backend/llm_extract.py` & `backend/generate.py`**: Local LLM extraction and response generation.
- **`backend/sql_router.py`**: Hybrid query router directing structured queries to SQL and unstructured queries to RAG.
- **`backend/export_excel.py`**: Exports extracted financial summaries to Excel.
- **`frontend/`**: Web interface for document upload, querying, and inspection.

## Testing

The backend includes unit tests covering each stage of the pipeline (`test_ingest.py`, `test_parse_financials.py`, `test_retrieve.py`, `test_llm_extract.py`, `test_sql_router.py`, `test_export_excel.py`, `test_main.py`).

```bash
cd backend
pip install -r requirements.txt
pytest
```
