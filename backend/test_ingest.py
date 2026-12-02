import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import openpyxl

from ingest import clear_database, ingest_all

def build_sample_data(build_dir: Path, raw_dir: Path) -> None:
    company_a = build_dir / "company_a"
    company_a.mkdir(parents=True)
    (company_a / "profile.txt").write_text("Acme Corp profile, textile manufacturer.")
    wb = openpyxl.Workbook()
    wb.active.append(["fiscal_year", "revenue"])
    wb.active.append(["2024", "1000000"])
    wb.save(company_a / "financials.xlsx")

    inner_zip = build_dir / "company_a.zip"
    with zipfile.ZipFile(inner_zip, "w") as zf:
        for f in company_a.iterdir():
            zf.write(f, f.name)

    outer_zip = raw_dir / "outer.zip"
    with zipfile.ZipFile(outer_zip, "w") as zf:
        zf.write(inner_zip, inner_zip.name)

    company_b = raw_dir / "company_b"
    company_b.mkdir(parents=True)
    (company_b / "details.pdf").write_bytes(b"not a real pdf")

def test_ingest_handles_mixed_input():
    tmp = Path(tempfile.mkdtemp())
    try:
        build_dir = tmp / "build"
        raw_dir = tmp / "raw"
        raw_dir.mkdir(parents=True)
        build_sample_data(build_dir, raw_dir)

        db_path = tmp / "test.db"
        ingest_all(raw_dir, db_path)

        conn = sqlite3.connect(db_path)
        docs = conn.execute("SELECT msme_id, doc_type, source_file FROM documents ORDER BY source_file").fetchall()
        assert any(d[0] == "company_a" and d[1] == "company_details" and "profile.txt" in d[2] for d in docs)
        assert any(d[0] == "company_a" and "financials.xlsx" in d[2] for d in docs)

        fts_hit = conn.execute("SELECT text FROM chunks_fts WHERE chunks_fts MATCH 'Acme'").fetchall()
        assert len(fts_hit) == 1 and "Acme" in fts_hit[0][0]

        errors = conn.execute("SELECT msme_id, file, error FROM ingestion_log WHERE status = 'error'").fetchall()
        assert any(e[0] == "company_b" for e in errors)

        doc_count_before = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        conn.close()

        ingest_all(raw_dir, db_path)
        conn = sqlite3.connect(db_path)
        doc_count_after = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        skipped = conn.execute(
            "SELECT COUNT(*) FROM ingestion_log WHERE status = 'skipped_duplicate'"
        ).fetchone()[0]
        conn.close()

        assert doc_count_after == doc_count_before
        assert skipped >= 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_clear_database_wipes_and_resets_schema():
    tmp = Path(tempfile.mkdtemp())
    try:
        build_dir = tmp / "build"
        raw_dir = tmp / "raw"
        raw_dir.mkdir(parents=True)
        build_sample_data(build_dir, raw_dir)

        db_path = tmp / "test.db"
        ingest_all(raw_dir, db_path)

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] > 0

        clear_database(conn)
        assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM chunks_fts").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM msme").fetchone()[0] == 0

        conn.execute("INSERT INTO msme (msme_id) VALUES ('X')")
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM msme").fetchone()[0] == 1
        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    test_ingest_handles_mixed_input()
    test_clear_database_wipes_and_resets_schema()
    print("Phase 1 ingestion self-check passed.")

