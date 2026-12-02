import re
import sqlite3

METRIC_MAP = [
    ("revenue growth", ("financials", "revenue_growth_pct", "revenue growth", "percent")),
    ("net profit margin", ("financials", "net_margin", "net profit margin", "percent")),
    ("profit margin", ("financials", "net_margin", "net profit margin", "percent")),
    ("net margin", ("financials", "net_margin", "net profit margin", "percent")),
    ("gross margin", ("financials", "gross_margin", "gross margin", "percent")),
    ("gross profit", ("financials", "gross_profit", "gross profit", "currency")),
    ("ebitda margin", ("financials", "ebitda_margin", "EBITDA margin", "percent")),
    ("operating expenses", ("financials", "operating_expenses", "operating expenses", "currency")),
    ("profit before tax", ("financials", "pbt", "profit before tax", "currency")),
    ("interest expense", ("financials", "interest", "interest expense", "currency")),
    ("net profit", ("financials", "net_profit", "net profit", "currency")),
    ("revenue", ("financials", "revenue", "revenue", "currency")),
    ("turnover", ("financials", "revenue", "revenue", "currency")),
    ("cogs", ("financials", "cogs", "COGS", "currency")),
    ("ebitda", ("financials", "ebitda", "EBITDA", "currency")),
    ("depreciation", ("financials", "depreciation", "depreciation", "currency")),
    ("ebit", ("financials", "ebit", "EBIT", "currency")),
    ("pbt", ("financials", "pbt", "profit before tax", "currency")),
    ("tax", ("financials", "tax", "tax", "currency")),
    ("pat", ("financials", "net_profit", "net profit", "currency")),

    ("current assets", ("balance_sheet", "current_assets", "current assets", "currency")),
    ("total assets", ("balance_sheet", "total_assets", "total assets", "currency")),
    ("accounts payable", ("balance_sheet", "accounts_payable", "accounts payable", "currency")),
    ("short term debt", ("balance_sheet", "short_term_debt", "short-term debt", "currency")),
    ("short-term debt", ("balance_sheet", "short_term_debt", "short-term debt", "currency")),
    ("long term debt", ("balance_sheet", "long_term_debt", "long-term debt", "currency")),
    ("long-term debt", ("balance_sheet", "long_term_debt", "long-term debt", "currency")),
    ("total liabilities", ("balance_sheet", "total_liabilities", "total liabilities", "currency")),
    ("promoter capital", ("balance_sheet", "promoter_capital", "promoter capital", "currency")),
    ("retained earnings", ("balance_sheet", "retained_earnings", "retained earnings", "currency")),
    ("total equity", ("balance_sheet", "total_equity", "total equity", "currency")),
    ("receivables", ("balance_sheet", "receivables", "receivables", "currency")),
    ("inventory", ("balance_sheet", "inventory", "inventory", "currency")),
    ("cash", ("balance_sheet", "cash", "cash", "currency")),

    ("operating cash flow", ("cash_flow", "operating_cf", "operating cash flow", "currency")),
    ("cash flow from operations", ("cash_flow", "operating_cf", "operating cash flow", "currency")),
    ("investing cash flow", ("cash_flow", "investing_cf", "investing cash flow", "currency")),
    ("financing cash flow", ("cash_flow", "financing_cf", "financing cash flow", "currency")),
    ("net change in cash", ("cash_flow", "net_change_cash", "net change in cash", "currency")),

    ("current ratio", ("ratios", "current_ratio", "current ratio", "ratio")),
    ("quick ratio", ("ratios", "quick_ratio", "quick ratio", "ratio")),
    ("debt to equity", ("ratios", "debt_to_equity", "debt-to-equity ratio", "ratio")),
    ("debt-to-equity", ("ratios", "debt_to_equity", "debt-to-equity ratio", "ratio")),
    ("debt to ebitda", ("ratios", "debt_to_ebitda", "debt-to-EBITDA ratio", "ratio")),
    ("debt-to-ebitda", ("ratios", "debt_to_ebitda", "debt-to-EBITDA ratio", "ratio")),
    ("interest coverage", ("ratios", "interest_coverage", "interest coverage ratio", "ratio")),
    ("return on equity", ("ratios", "roe", "ROE", "percent")),
    ("roe", ("ratios", "roe", "ROE", "percent")),
    ("return on capital", ("ratios", "roce", "ROCE", "percent")),
    ("roce", ("ratios", "roce", "ROCE", "percent")),
    ("asset turnover", ("ratios", "asset_turnover", "asset turnover", "ratio")),
    ("working capital", ("ratios", "working_capital", "working capital", "currency")),

    ("employees", (None, "employees", "employee count", "count")),
    ("headcount", (None, "employees", "employee count", "count")),
    ("industry", (None, "industry", "industry", "text")),
    ("location", (None, "location", "location", "text")),
    ("incorporated", (None, "incorporated_year", "year of incorporation", "year")),
    ("founded", (None, "incorporated_year", "year of incorporation", "year")),
]

FY_RE = re.compile(r"fy\s?(\d{4})-(\d{2,4})", re.I)
YEAR_RE = re.compile(r"\b(20\d{2})\b")
NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)")

NOT_SQL_SHAPED = (
    "trend", "over the years", "over time", "each year", "every year",
    "why", "explain", "describe", "how did", "how has",
)

GT_WORDS = ("above", "over", "greater than", "more than", "higher than", "exceeding")
LT_WORDS = ("below", "under", "less than", "lower than", "smaller than")

def _find_metrics(q: str):
    matched_keys = [key for key, _ in METRIC_MAP if key in q]
    maximal = [k for k in matched_keys if not any(k != other and k in other for other in matched_keys)]

    key_to_spec = dict(METRIC_MAP)
    seen = set()
    specs = []
    for k in maximal:
        spec = key_to_spec[k]
        ident = (spec[0], spec[1])
        if ident not in seen:
            seen.add(ident)
            specs.append(spec)
    return specs

def _find_company(conn: sqlite3.Connection, q: str):
    for msme_id, name in conn.execute("SELECT msme_id, company_name FROM msme").fetchall():
        if name and name.lower() in q:
            return msme_id
    m = re.search(r"msme[_\s]?0*(\d+)", q, re.I)
    if m:
        candidate = f"MSME_{int(m.group(1)):03d}"
        if conn.execute("SELECT 1 FROM msme WHERE msme_id = ?", (candidate,)).fetchone():
            return candidate
    return None

def _find_fiscal_year(q: str):
    m = FY_RE.search(q)
    if m:
        return f"FY {m.group(1)}-{m.group(2)[-2:]}"
    m = YEAR_RE.search(q)
    if m:
        yr = int(m.group(1))
        return f"FY {yr}-{str(yr + 1)[-2:]}"
    return None

def _find_threshold(q: str):
    m = NUMBER_RE.search(q)
    if not m:
        return None
    value = float(m.group(1))
    if any(w in q for w in GT_WORDS):
        return (">", value)
    if any(w in q for w in LT_WORDS):
        return ("<", value)
    return None

def _find_aggregation(q: str):
    if any(w in q for w in ("highest", "most ", "best ", "top ", "maximum", "strongest", "largest")):
        return "max"
    if any(w in q for w in ("lowest", "least ", "worst ", "bottom ", "minimum", "weakest", "smallest")):
        return "min"
    if "average" in q or "mean " in q:
        return "avg"
    if "which compan" in q or "which msme" in q:
        return "max"
    return None

def route(conn: sqlite3.Connection, question: str):
    q = question.lower()

    if any(phrase in q for phrase in NOT_SQL_SHAPED):
        return None

    metrics = _find_metrics(q)
    if len(metrics) != 1:
        return None
    table, column, label, kind = metrics[0]

    company = _find_company(conn, q)
    fiscal_year = _find_fiscal_year(q)

    if company:
        return {
            "mode": "lookup", "table": table, "column": column, "label": label, "kind": kind,
            "msme_id": company, "fiscal_year": fiscal_year,
        }

    if kind == "text":
        return None

    threshold = _find_threshold(q)
    if threshold:
        op, value = threshold
        return {
            "mode": "filter", "table": table, "column": column, "label": label, "kind": kind,
            "op": op, "value": value, "fiscal_year": fiscal_year,
        }

    agg = _find_aggregation(q)
    if agg:
        return {
            "mode": "aggregate", "table": table, "column": column, "label": label, "kind": kind,
            "agg": agg, "fiscal_year": fiscal_year,
        }

    return None

def find_relevant_companies(conn: sqlite3.Connection, question: str):
    company = _find_company(conn, question.lower())
    return [company] if company else []

def company_summary(conn: sqlite3.Connection, msme_id: str) -> str:
    row = conn.execute(
        "SELECT company_name, industry, location, employees FROM msme WHERE msme_id = ?", (msme_id,)
    ).fetchone()
    if not row:
        return ""
    name, industry, location, employees = row

    years = conn.execute(
        "SELECT fiscal_year, revenue, revenue_growth_pct, net_margin, ebitda_margin "
        "FROM financials WHERE msme_id = ? ORDER BY fiscal_year DESC LIMIT 2", (msme_id,)
    ).fetchall()
    ratio_row = conn.execute(
        "SELECT fiscal_year, current_ratio, debt_to_equity, roe FROM ratios "
        "WHERE msme_id = ? ORDER BY fiscal_year DESC LIMIT 1", (msme_id,)
    ).fetchone()

    lines = [f"{name} ({industry}, {location}, {employees} employees)"]
    for fy, revenue, growth, net_margin, ebitda_margin in years:
        lines.append(
            f"{fy}: revenue {_format(revenue, 'currency')}, growth {_format(growth, 'percent')}, "
            f"net margin {_format(net_margin, 'percent')}, EBITDA margin {_format(ebitda_margin, 'percent')}"
        )
    if ratio_row:
        fy, current_ratio, debt_to_equity, roe = ratio_row
        lines.append(
            f"{fy} ratios: current ratio {_format(current_ratio, 'ratio')}, "
            f"debt-to-equity {_format(debt_to_equity, 'ratio')}, ROE {_format(roe, 'percent')}"
        )
    return "\n".join(lines)

def _format(value, kind):
    if value is None:
        return "not available"
    if kind == "currency":
        return f"₹{value:,.2f} lakh"
    if kind == "percent":
        return f"{value:.1f}%"
    if kind == "ratio":
        return f"{value:.2f}"
    if kind in ("count", "year"):
        return f"{int(value)}"
    return str(value)

def _latest_fiscal_year(conn: sqlite3.Connection, table: str):
    return conn.execute(f"SELECT MAX(fiscal_year) FROM {table}").fetchone()[0]

def answer(conn: sqlite3.Connection, plan: dict) -> str:
    table, column, label, kind = plan["table"], plan["column"], plan["label"], plan["kind"]

    if plan["mode"] == "lookup":
        msme_id = plan["msme_id"]
        row = conn.execute("SELECT company_name FROM msme WHERE msme_id = ?", (msme_id,)).fetchone()
        company_name = row[0] if row else msme_id

        if table is None:
            row = conn.execute(f"SELECT {column} FROM msme WHERE msme_id = ?", (msme_id,)).fetchone()
            value = row[0] if row else None
            return f"{company_name}'s {label} is {_format(value, kind)}."

        fiscal_year = plan["fiscal_year"] or _latest_fiscal_year(conn, table)
        row = conn.execute(
            f"SELECT {column} FROM {table} WHERE msme_id = ? AND fiscal_year = ?", (msme_id, fiscal_year)
        ).fetchone()
        value = row[0] if row else None
        return f"{company_name}'s {label} in {fiscal_year} was {_format(value, kind)}."

    if plan["mode"] == "filter":
        fiscal_year = plan["fiscal_year"] or _latest_fiscal_year(conn, table)
        rows = conn.execute(
            f"SELECT m.company_name, t.{column} FROM {table} t JOIN msme m ON m.msme_id = t.msme_id "
            f"WHERE t.fiscal_year = ? AND t.{column} {plan['op']} ? ORDER BY t.{column} DESC",
            (fiscal_year, plan["value"]),
        ).fetchall()
        op_word = "above" if plan["op"] == ">" else "below"
        if not rows:
            return f"No MSMEs have {label} {op_word} {plan['value']} in {fiscal_year}."
        listed = ", ".join(f"{name} ({_format(val, kind)})" for name, val in rows)
        return f"{len(rows)} MSME(s) have {label} {op_word} {plan['value']} in {fiscal_year}: {listed}."

    fiscal_year = plan["fiscal_year"] or _latest_fiscal_year(conn, table)
    if plan["agg"] == "avg":
        value = conn.execute(
            f"SELECT AVG({column}) FROM {table} WHERE fiscal_year = ?", (fiscal_year,)
        ).fetchone()[0]
        return f"The average {label} across all MSMEs in {fiscal_year} was {_format(value, kind)}."

    order = "DESC" if plan["agg"] == "max" else "ASC"
    row = conn.execute(
        f"SELECT m.company_name, t.{column} FROM {table} t JOIN msme m ON m.msme_id = t.msme_id "
        f"WHERE t.fiscal_year = ? AND t.{column} IS NOT NULL ORDER BY t.{column} {order} LIMIT 1",
        (fiscal_year,),
    ).fetchone()
    if not row:
        return f"No data available for {label} in {fiscal_year}."
    company_name, value = row
    superlative = "highest" if plan["agg"] == "max" else "lowest"
    return f"{company_name} had the {superlative} {label} in {fiscal_year}, at {_format(value, kind)}."

