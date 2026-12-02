import sqlite3

import config
import sql_router as router

def connect():
    return sqlite3.connect(config.DB_PATH)

def test_company_lookup():
    conn = connect()
    plan = router.route(conn, "What was Erode Industries' revenue in FY 2021-22?")
    assert plan == {
        "mode": "lookup", "table": "financials", "column": "revenue", "label": "revenue",
        "kind": "currency", "msme_id": "MSME_001", "fiscal_year": "FY 2021-22",
    }
    text = router.answer(conn, plan)
    assert "1,297.80" in text
    assert "Erode Industries" in text
    conn.close()

def test_company_lookup_defaults_to_latest_year():
    conn = connect()
    plan = router.route(conn, "What is Erode Industries' EBITDA margin?")
    assert plan["fiscal_year"] is None
    text = router.answer(conn, plan)
    assert "FY 2025-26" in text
    conn.close()

def test_text_field_lookup():
    conn = connect()
    plan = router.route(conn, "What industry is Erode Industries in?")
    text = router.answer(conn, plan)
    assert text == "Erode Industries's industry is Textile & Garments."
    conn.close()

def test_employee_count_lookup():
    conn = connect()
    plan = router.route(conn, "How many employees does Erode Industries have?")
    text = router.answer(conn, plan)
    assert "96" in text
    conn.close()

def test_aggregate_ranking():
    conn = connect()
    plan = router.route(conn, "Which company had the highest revenue in FY 2021-22?")
    assert plan["mode"] == "aggregate" and plan["agg"] == "max"
    text = router.answer(conn, plan)
    assert "FY 2021-22" in text
    conn.close()

def test_aggregate_average():
    conn = connect()
    plan = router.route(conn, "What is the average revenue growth in FY 2022-23?")
    text = router.answer(conn, plan)
    assert "average revenue growth" in text and "FY 2022-23" in text
    conn.close()

def test_narrative_question_falls_through():
    conn = connect()
    plan = router.route(conn, "Why did the company launch a new product line?")
    assert plan is None
    conn.close()

def test_compound_question_falls_through():
    conn = connect()

    plan = router.route(conn, "What is Erode Industries' industry and what was its revenue growth?")
    assert plan is None

    plan = router.route(conn, "What was Erode Industries' revenue growth trend?")
    assert plan is None
    conn.close()

def test_single_metric_with_overlapping_substring_still_routes():
    conn = connect()
    plan = router.route(conn, "What is Erode Industries' EBITDA margin?")
    assert plan is not None and plan["column"] == "ebitda_margin"
    conn.close()

def test_filter_mode_lists_matching_companies():
    conn = connect()
    plan = router.route(conn, "Which MSMEs have a Debt-to-Equity ratio above 0.5?")
    assert plan == {
        "mode": "filter", "table": "ratios", "column": "debt_to_equity",
        "label": "debt-to-equity ratio", "kind": "ratio", "op": ">", "value": 0.5,
        "fiscal_year": None,
    }
    text = router.answer(conn, plan)
    assert text.startswith("4 MSME(s) have debt-to-equity ratio above 0.5 in FY 2025-26:")
    conn.close()

def test_filter_mode_no_matches():
    conn = connect()
    plan = router.route(conn, "Which MSMEs have a current ratio above 999?")
    text = router.answer(conn, plan)
    assert text == "No MSMEs have current ratio above 999.0 in FY 2025-26."
    conn.close()

def test_find_relevant_companies():
    conn = connect()
    assert router.find_relevant_companies(conn, "Tell me about Erode Industries") == ["MSME_001"]
    assert router.find_relevant_companies(conn, "Summarize the dataset") == []
    conn.close()

def test_company_summary_contains_key_facts():
    conn = connect()
    summary = router.company_summary(conn, "MSME_001")
    assert "Erode Industries" in summary
    assert "Textile & Garments" in summary
    assert "FY 2025-26" in summary
    assert "debt-to-equity" in summary
    conn.close()

if __name__ == "__main__":
    test_company_lookup()
    test_company_lookup_defaults_to_latest_year()
    test_text_field_lookup()
    test_employee_count_lookup()
    test_aggregate_ranking()
    test_aggregate_average()
    test_narrative_question_falls_through()
    test_compound_question_falls_through()
    test_single_metric_with_overlapping_substring_still_routes()
    test_filter_mode_lists_matching_companies()
    test_filter_mode_no_matches()
    test_find_relevant_companies()
    test_company_summary_contains_key_facts()
    print("SQL router self-check passed.")

