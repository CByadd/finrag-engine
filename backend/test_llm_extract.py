import shutil
import sqlite3
import tempfile
from pathlib import Path

import config
from ingest import ensure_schema
from llm_extract import flatten_to_rows, store_fields

def test_flatten_flat_object():
    data = {"company_profile": {"legal_name": "Erode Industries", "cin": "Not Applicable"}}
    rows = flatten_to_rows(data)
    assert ("company_profile", 0, "legal_name", "Erode Industries") in rows
    assert ("company_profile", 0, "cin", "Not Applicable") in rows

def test_flatten_repeating_array():
    data = {"promoters": [
        {"name": "Priya Naidu", "age": 55},
        {"name": "Second Promoter", "age": 40},
    ]}
    rows = flatten_to_rows(data)
    assert ("promoters", 0, "name", "Priya Naidu") in rows
    assert ("promoters", 1, "name", "Second Promoter") in rows
    assert ("promoters", 0, "age", "55") in rows

def test_flatten_scalar_top_level():
    data = {"industry": "Textile & Garments"}
    rows = flatten_to_rows(data)
    assert ("summary", 0, "industry", "Textile & Garments") in rows

def test_flatten_handles_none_and_nested():
    data = {"company_profile": {"cin": None, "tags": ["a", "b"]}}
    rows = flatten_to_rows(data)
    assert ("company_profile", 0, "cin", None) in rows
    assert ("company_profile", 0, "tags", '["a", "b"]') in rows

def test_store_fields_writes_and_replaces():
    tmp = Path(tempfile.mkdtemp())
    try:
        db_path = tmp / "test.db"
        conn = sqlite3.connect(db_path)
        ensure_schema(conn)

        rows = [("company_profile", 0, "legal_name", "Erode Industries")]
        store_fields(conn, "MSME_001", rows)
        conn.commit()

        value = conn.execute(
            "SELECT field_value FROM entity_fields WHERE msme_id='MSME_001' AND field_name='legal_name'"
        ).fetchone()[0]
        assert value == "Erode Industries"

        store_fields(conn, "MSME_001", [("company_profile", 0, "legal_name", "Updated Name")])
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM entity_fields WHERE msme_id='MSME_001'").fetchone()[0]
        value = conn.execute(
            "SELECT field_value FROM entity_fields WHERE msme_id='MSME_001' AND field_name='legal_name'"
        ).fetchone()[0]
        assert count == 1
        assert value == "Updated Name"

        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    test_flatten_flat_object()
    test_flatten_repeating_array()
    test_flatten_scalar_top_level()
    test_flatten_handles_none_and_nested()
    test_store_fields_writes_and_replaces()
    print("LLM extraction flattening self-check passed.")
