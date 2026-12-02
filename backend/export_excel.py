import re

import openpyxl

import config

INVALID_SHEET_CHARS = re.compile(r"[\\/*?:\[\]]")


def _sheet_title(name: str) -> str:
    cleaned = INVALID_SHEET_CHARS.sub(" ", name).strip()
    return cleaned[:31] or "Sheet"


def _autosize(ws) -> None:
    for col_cells in ws.columns:
        length = max((len(str(c.value)) if c.value is not None else 0) for c in col_cells)
        ws.column_dimensions[col_cells[0].column_letter].width = min(max(length + 2, 10), 60)


def _sheet_from_query(wb, sheet_name, conn, query, params=()) -> None:
    cur = conn.execute(query, params)
    columns = [d[0] for d in cur.description]
    rows = cur.fetchall()
    if not rows:
        return
    ws = wb.create_sheet(_sheet_title(sheet_name))
    ws.append(columns)
    for row in rows:
        ws.append(list(row))
    _autosize(ws)


def _company_names(conn) -> dict:
    return dict(conn.execute("SELECT msme_id, company_name FROM msme").fetchall())


def _pivot_entity_table(conn, table_name, names):
    rows = conn.execute(
        "SELECT msme_id, row_index, field_name, field_value FROM entity_fields "
        "WHERE table_name = ? ORDER BY msme_id, row_index",
        (table_name,),
    ).fetchall()

    field_names = []
    seen = set()
    records = {}
    for msme_id, row_index, field_name, field_value in rows:
        key = (msme_id, row_index)
        records.setdefault(key, {})[field_name] = field_value
        if field_name not in seen:
            seen.add(field_name)
            field_names.append(field_name)

    columns = ["msme_id", "company_name"] + field_names
    data_rows = []
    for (msme_id, row_index), fields in records.items():
        data_rows.append([msme_id, names.get(msme_id, "")] + [fields.get(fn) for fn in field_names])
    return columns, data_rows


def build_workbook(db_path=None):
    conn = config.connect_db(db_path)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    _sheet_from_query(wb, "Companies", conn, "SELECT * FROM msme ORDER BY company_name")

    for table in ["financials", "balance_sheet", "cash_flow", "ratios"]:
        _sheet_from_query(
            wb, table.replace("_", " ").title(), conn,
            f"SELECT m.company_name, t.* FROM {table} t JOIN msme m ON m.msme_id = t.msme_id "
            f"ORDER BY m.company_name, t.fiscal_year"
        )

    _sheet_from_query(
        wb, "Debt", conn,
        "SELECT m.company_name, d.* FROM debt d JOIN msme m ON m.msme_id = d.msme_id ORDER BY m.company_name"
    )

    names = _company_names(conn)
    table_names = [
        r[0] for r in conn.execute("SELECT DISTINCT table_name FROM entity_fields ORDER BY table_name").fetchall()
    ]
    for table_name in table_names:
        columns, data_rows = _pivot_entity_table(conn, table_name, names)
        if not data_rows:
            continue
        ws = wb.create_sheet(_sheet_title(table_name.replace("_", " ").title()))
        ws.append(columns)
        for row in data_rows:
            ws.append(row)
        _autosize(ws)

    conn.close()

    if not wb.sheetnames:
        wb.create_sheet("Companies")

    return wb


if __name__ == "__main__":
    workbook = build_workbook()
    out_path = config.DATA_DIR / "msme_dataset.xlsx"
    workbook.save(out_path)
    print(f"Wrote {out_path}")
