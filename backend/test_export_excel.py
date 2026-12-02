import shutil
import sqlite3
import tempfile
from pathlib import Path

import config
from export_excel import build_workbook
from ingest import ensure_schema

def seed_sample_data(db_path):
    conn = sqlite3.connect(db_path)
    ensure_schema(conn)
    conn.execute(
        "INSERT INTO msme (msme_id, company_name, industry) VALUES ('MSME_001', 'Erode Industries', 'Textile')"
    )
    conn.execute(
        "INSERT INTO financials (msme_id, fiscal_year, revenue) VALUES ('MSME_001', 'FY 2025-26', 1961.01)"
    )
    conn.executemany(
        "INSERT INTO entity_fields (msme_id, table_name, row_index, field_name, field_value, extracted_by) "
        "VALUES (?, ?, ?, ?, ?, 'llm')",
        [
            ("MSME_001", "company_profile", 0, "cin", "Not Applicable"),
            ("MSME_001", "company_profile", 0, "legal_name", "M/s. Erode Industries"),
            ("MSME_001", "promoters", 0, "name", "Priya Naidu"),
            ("MSME_001", "promoters", 0, "age", "55"),
            ("MSME_001", "promoters", 1, "name", "Second Promoter"),
        ],
    )
    conn.commit()
    conn.close()

def test_export_includes_typed_and_dynamic_sheets():
    tmp = Path(tempfile.mkdtemp())
    try:
        db_path = tmp / "test.db"
        seed_sample_data(db_path)

        wb = build_workbook(db_path)
        assert "Companies" in wb.sheetnames
        assert "Financials" in wb.sheetnames
        assert "Company Profile" in wb.sheetnames
        assert "Promoters" in wb.sheetnames

        promoters_ws = wb["Promoters"]
        rows = list(promoters_ws.iter_rows(values_only=True))
        header = rows[0]
        assert "name" in header and "age" in header
        name_idx = header.index("name")
        names = {row[name_idx] for row in rows[1:]}
        assert names == {"Priya Naidu", "Second Promoter"}

        profile_ws = wb["Company Profile"]
        prows = list(profile_ws.iter_rows(values_only=True))
        pheader = prows[0]
        assert "cin" in pheader and "legal_name" in pheader
        assert len(prows) == 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    test_export_includes_typed_and_dynamic_sheets()
    print("Excel export self-check passed.")
