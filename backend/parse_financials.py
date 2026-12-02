import re
import sqlite3
import sys
from pathlib import Path

import fitz

import config

INCOME_FIELDS = [
    "revenue", "revenue_growth_pct", "cogs", "gross_profit", "gross_margin",
    "_employee_exp", "_admin_exp", "_selling_exp", "_other_opex",
    "ebitda", "ebitda_margin", "depreciation", "ebit", "interest",
    "pbt", "tax", "net_profit", "net_margin",
]
BALANCE_SHEET_FIELDS = [
    "cash", "receivables", "inventory", "_other_ca", "ppe", "_intangible",
    "_other_nca", "total_assets", "accounts_payable",
    "_st_borrow", "_cur_lt_debt", "_other_cl", "long_term_debt", "_other_ncl",
    "promoter_capital", "retained_earnings", "_other_equity", "_total_le",
]
CASH_FLOW_FIELDS = [
    "_net_profit", "_add_depreciation", "_wc_changes", "_other_adj",
    "operating_cf", "_capex", "investing_cf", "_new_loans", "_loan_repay",
    "_equity_infusion", "_dividends", "financing_cf",
    "net_change_cash", "_opening_cash", "_closing_cash",
]
RATIO_FIELDS = [
    "current_ratio", "quick_ratio", "debt_to_equity", "debt_to_ebitda",
    "interest_coverage", "roe", "roce", "asset_turnover", "working_capital",
]

FINANCIALS_COLUMNS = [
    "revenue", "cogs", "gross_profit", "operating_expenses", "ebitda", "depreciation",
    "ebit", "interest", "pbt", "tax", "net_profit", "revenue_growth_pct",
    "gross_margin", "ebitda_margin", "net_margin",
]
BALANCE_SHEET_COLUMNS = [
    "cash", "receivables", "inventory", "current_assets", "ppe", "total_assets",
    "accounts_payable", "short_term_debt", "long_term_debt", "total_liabilities",
    "promoter_capital", "retained_earnings", "total_equity",
]
CASH_FLOW_COLUMNS = ["operating_cf", "investing_cf", "financing_cf", "net_change_cash"]
RATIO_COLUMNS = RATIO_FIELDS

def _num(cell):
    s = (cell or "").strip().replace(",", "").replace("%", "")
    if not re.search(r"\d", s):
        return None
    try:
        return float(s)
    except ValueError:
        return None

def _tables(doc):
    return [t.extract() for page in doc for t in page.find_tables().tables]

def parse_company_details(path) -> dict:
    doc = fitz.open(path)
    kv = {row[0]: row[1] for t in _tables(doc) if t for row in t if len(row) == 2}
    incorporated = (kv.get("Date of Incorporation") or "")[:4]
    return {
        "company_name": doc[0].get_text().split("\n", 1)[0].strip(),
        "industry": kv.get("Industry"),
        "location": kv.get("Registered Office"),
        "employees": int(_num(kv.get("Total Employees"))) if _num(kv.get("Total Employees")) is not None else None,
        "incorporated_year": int(incorporated) if incorporated.isdigit() else None,
    }

def parse_financial_history(path) -> dict:
    doc = fitz.open(path)
    tables = _tables(doc)

    fy_tables = [t for t in tables if t and t[0][:1] == ["Particulars"]]
    ratio_tables = [t for t in tables if t and t[0][:1] == ["Ratio"]]
    debt_tables = [t for t in tables if t and t[0][:1] == ["Loan"]]

    rows = [row for t in fy_tables for row in t[1:]]
    fiscal_years = fy_tables[0][0][1:6] if fy_tables else []

    income = dict(zip(INCOME_FIELDS, rows[0:18]))
    balance = dict(zip(BALANCE_SHEET_FIELDS, rows[18:36]))
    cashflow = dict(zip(CASH_FLOW_FIELDS, rows[36:51]))
    ratios = dict(zip(RATIO_FIELDS, [row for t in ratio_tables for row in t[1:]]))

    debt = []
    for t in debt_tables:
        for row in t[1:]:
            if len(row) < 10:
                continue
            debt.append({
                "purpose": (row[2] or "").replace("\n", " "),
                "amount": _num(row[3]),
                "interest_rate": _num(row[5]),
                "tenure_years": _num(row[6]),
                "outstanding_balance": _num(row[7]),
                "collateral": (row[9] or "").replace("\n", " "),
            })

    def v(section: dict, key: str, i: int):
        row = section.get(key)
        return _num(row[i + 1]) if row else None

    per_year = []
    for i, fy in enumerate(fiscal_years):
        employee_exp = v(income, "_employee_exp", i) or 0
        admin_exp = v(income, "_admin_exp", i) or 0
        selling_exp = v(income, "_selling_exp", i) or 0
        other_opex = v(income, "_other_opex", i) or 0
        st_borrow = v(balance, "_st_borrow", i) or 0
        cur_lt_debt = v(balance, "_cur_lt_debt", i) or 0
        other_ca = v(balance, "_other_ca", i) or 0
        other_cl = v(balance, "_other_cl", i) or 0
        other_ncl = v(balance, "_other_ncl", i) or 0
        other_equity = v(balance, "_other_equity", i) or 0
        cash = v(balance, "cash", i) or 0
        receivables = v(balance, "receivables", i) or 0
        inventory = v(balance, "inventory", i) or 0
        accounts_payable = v(balance, "accounts_payable", i) or 0
        long_term_debt = v(balance, "long_term_debt", i) or 0
        promoter_capital = v(balance, "promoter_capital", i) or 0
        retained_earnings = v(balance, "retained_earnings", i) or 0

        per_year.append({
            "fiscal_year": fy,
            "financials": {
                "revenue": v(income, "revenue", i),
                "cogs": v(income, "cogs", i),
                "gross_profit": v(income, "gross_profit", i),
                "operating_expenses": employee_exp + admin_exp + selling_exp + other_opex,
                "ebitda": v(income, "ebitda", i),
                "depreciation": v(income, "depreciation", i),
                "ebit": v(income, "ebit", i),
                "interest": v(income, "interest", i),
                "pbt": v(income, "pbt", i),
                "tax": v(income, "tax", i),
                "net_profit": v(income, "net_profit", i),
                "revenue_growth_pct": v(income, "revenue_growth_pct", i),
                "gross_margin": v(income, "gross_margin", i),
                "ebitda_margin": v(income, "ebitda_margin", i),
                "net_margin": v(income, "net_margin", i),
            },
            "balance_sheet": {
                "cash": cash,
                "receivables": receivables,
                "inventory": inventory,
                "current_assets": cash + receivables + inventory + other_ca,
                "ppe": v(balance, "ppe", i),
                "total_assets": v(balance, "total_assets", i),
                "accounts_payable": accounts_payable,
                "short_term_debt": st_borrow + cur_lt_debt,
                "long_term_debt": long_term_debt,
                "total_liabilities": accounts_payable + st_borrow + cur_lt_debt + other_cl
                                      + long_term_debt + other_ncl,
                "promoter_capital": promoter_capital,
                "retained_earnings": retained_earnings,
                "total_equity": promoter_capital + retained_earnings + other_equity,
            },
            "cash_flow": {
                "operating_cf": v(cashflow, "operating_cf", i),
                "investing_cf": v(cashflow, "investing_cf", i),
                "financing_cf": v(cashflow, "financing_cf", i),
                "net_change_cash": v(cashflow, "net_change_cash", i),
            },
            "ratios": {col: v(ratios, col, i) for col in RATIO_COLUMNS},
        })

    return {"per_year": per_year, "debt": debt}

def _upsert_year(conn, table, columns, msme_id, fiscal_year, values):
    cols = ["msme_id", "fiscal_year"] + columns
    vals = [msme_id, fiscal_year] + [values.get(c) for c in columns]
    conn.execute(
        f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals
    )

def extract_structured(conn: sqlite3.Connection, msme_id: str, company_details_path, financial_history_path):
    details = parse_company_details(company_details_path)
    conn.execute(
        "INSERT INTO msme (msme_id, company_name, industry, location, employees, incorporated_year) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(msme_id) DO UPDATE SET company_name=excluded.company_name, industry=excluded.industry, "
        "location=excluded.location, employees=excluded.employees, incorporated_year=excluded.incorporated_year",
        (msme_id, details["company_name"], details["industry"], details["location"],
         details["employees"], details["incorporated_year"]),
    )

    parsed = parse_financial_history(financial_history_path)
    for year in parsed["per_year"]:
        fy = year["fiscal_year"]
        _upsert_year(conn, "financials", FINANCIALS_COLUMNS, msme_id, fy, year["financials"])
        _upsert_year(conn, "balance_sheet", BALANCE_SHEET_COLUMNS, msme_id, fy, year["balance_sheet"])
        _upsert_year(conn, "cash_flow", CASH_FLOW_COLUMNS, msme_id, fy, year["cash_flow"])
        _upsert_year(conn, "ratios", RATIO_COLUMNS, msme_id, fy, year["ratios"])

    conn.execute("DELETE FROM debt WHERE msme_id = ?", (msme_id,))
    for loan in parsed["debt"]:
        conn.execute(
            "INSERT INTO debt (msme_id, amount, interest_rate, outstanding_balance, tenure_years, purpose, collateral) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (msme_id, loan["amount"], loan["interest_rate"], loan["outstanding_balance"],
             loan["tenure_years"], loan["purpose"], loan["collateral"]),
        )

def extract_all_iter(raw_dir: Path, db_path):
    conn = config.connect_db(db_path)
    rows = conn.execute(
        "SELECT msme_id, doc_type, source_file FROM documents "
        "WHERE doc_type IN ('company_details', 'financial_history')"
    ).fetchall()

    by_msme = {}
    for msme_id, doc_type, source_file in rows:
        by_msme.setdefault(msme_id, {})[doc_type] = raw_dir / source_file

    eligible = [
        (msme_id, paths) for msme_id, paths in by_msme.items()
        if "company_details" in paths and "financial_history" in paths
    ]

    for i, (msme_id, paths) in enumerate(eligible, 1):
        extract_structured(conn, msme_id, paths["company_details"], paths["financial_history"])
        conn.commit()
        yield f"[{i}/{len(eligible)}] extracted financials for {msme_id}"

    conn.close()
    return len(eligible)

def extract_all(raw_dir: Path, db_path) -> int:
    gen = extract_all_iter(raw_dir, db_path)
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value

if __name__ == "__main__":
    raw = Path(sys.argv[1]) if len(sys.argv) > 1 else config.DATA_DIR / "raw"
    gen = extract_all_iter(raw, config.DB_PATH)
    try:
        while True:
            print(next(gen))
    except StopIteration as stop:
        print(f"Extracted structured financials for {stop.value} MSME(s) into {config.DB_PATH}")

