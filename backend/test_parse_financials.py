import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import config
from ingest import ensure_schema
from parse_financials import extract_structured, parse_company_details, parse_financial_history

MASTER_ZIP = config.DATA_DIR / "raw" / "MSME_Master.zip"

def extract_msme_001(tmp: Path) -> tuple[Path, Path]:
    with zipfile.ZipFile(MASTER_ZIP) as z:
        z.extract("MSME_001.zip", tmp)
    with zipfile.ZipFile(tmp / "MSME_001.zip") as z:
        z.extractall(tmp / "MSME_001")
    folder = tmp / "MSME_001"
    return folder / "01_Company_Details.pdf", folder / "02_Financial_History.pdf"

def test_company_details():
    tmp = Path(tempfile.mkdtemp())
    try:
        details_pdf, _ = extract_msme_001(tmp)
        details = parse_company_details(details_pdf)
        assert details["company_name"] == "Erode Industries"
        assert details["industry"] == "Textile & Garments"
        assert details["employees"] == 96
        assert details["incorporated_year"] == 2005
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_financial_history_values_and_balance_sheet_identity():
    tmp = Path(tempfile.mkdtemp())
    try:
        _, financials_pdf = extract_msme_001(tmp)
        parsed = parse_financial_history(financials_pdf)
        years = parsed["per_year"]
        assert [y["fiscal_year"] for y in years] == [
            "FY 2021-22", "FY 2022-23", "FY 2023-24", "FY 2024-25", "FY 2025-26",
        ]

        y0 = years[0]
        assert y0["financials"]["revenue"] == 1297.80
        assert y0["financials"]["revenue_growth_pct"] is None
        assert y0["financials"]["net_profit"] == -51.33
        assert y0["balance_sheet"]["total_assets"] == 1223.85

        for y in years:
            bs = y["balance_sheet"]
            assert round(bs["total_liabilities"] + bs["total_equity"], 1) == round(bs["total_assets"], 1)

        assert len(parsed["debt"]) == 1
        assert parsed["debt"][0]["amount"] == 727.64
        assert parsed["debt"][0]["outstanding_balance"] == 0.00
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def test_extract_structured_writes_db():
    tmp = Path(tempfile.mkdtemp())
    try:
        details_pdf, financials_pdf = extract_msme_001(tmp)
        db_path = tmp / "test.db"
        conn = sqlite3.connect(db_path)
        ensure_schema(conn)
        extract_structured(conn, "MSME_001", details_pdf, financials_pdf)
        conn.commit()

        row = conn.execute("SELECT company_name, industry FROM msme WHERE msme_id = 'MSME_001'").fetchone()
        assert row == ("Erode Industries", "Textile & Garments")

        rev = conn.execute(
            "SELECT revenue FROM financials WHERE msme_id = 'MSME_001' AND fiscal_year = 'FY 2021-22'"
        ).fetchone()[0]
        assert rev == 1297.80

        debt_count = conn.execute("SELECT COUNT(*) FROM debt WHERE msme_id = 'MSME_001'").fetchone()[0]
        assert debt_count == 1

        extract_structured(conn, "MSME_001", details_pdf, financials_pdf)
        conn.commit()
        debt_count_after = conn.execute("SELECT COUNT(*) FROM debt WHERE msme_id = 'MSME_001'").fetchone()[0]
        fin_count_after = conn.execute(
            "SELECT COUNT(*) FROM financials WHERE msme_id = 'MSME_001'"
        ).fetchone()[0]
        assert debt_count_after == 1
        assert fin_count_after == 5

        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    test_company_details()
    test_financial_history_values_and_balance_sheet_identity()
    test_extract_structured_writes_db()
    print("Structured financials self-check passed.")

