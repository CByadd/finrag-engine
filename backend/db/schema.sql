CREATE TABLE IF NOT EXISTS msme (
    msme_id TEXT PRIMARY KEY,
    company_name TEXT,
    industry TEXT,
    location TEXT,
    employees INTEGER,
    incorporated_year INTEGER
);

CREATE TABLE IF NOT EXISTS financials (
    msme_id TEXT,
    fiscal_year TEXT,
    revenue REAL,
    cogs REAL,
    gross_profit REAL,
    operating_expenses REAL,
    ebitda REAL,
    depreciation REAL,
    ebit REAL,
    interest REAL,
    pbt REAL,
    tax REAL,
    net_profit REAL,
    revenue_growth_pct REAL,
    gross_margin REAL,
    ebitda_margin REAL,
    net_margin REAL,
    PRIMARY KEY (msme_id, fiscal_year),
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS balance_sheet (
    msme_id TEXT,
    fiscal_year TEXT,
    cash REAL,
    receivables REAL,
    inventory REAL,
    current_assets REAL,
    ppe REAL,
    total_assets REAL,
    accounts_payable REAL,
    short_term_debt REAL,
    long_term_debt REAL,
    total_liabilities REAL,
    promoter_capital REAL,
    retained_earnings REAL,
    total_equity REAL,
    PRIMARY KEY (msme_id, fiscal_year),
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS cash_flow (
    msme_id TEXT,
    fiscal_year TEXT,
    operating_cf REAL,
    investing_cf REAL,
    financing_cf REAL,
    net_change_cash REAL,
    PRIMARY KEY (msme_id, fiscal_year),
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS ratios (
    msme_id TEXT,
    fiscal_year TEXT,
    current_ratio REAL,
    quick_ratio REAL,
    debt_to_equity REAL,
    debt_to_ebitda REAL,
    interest_coverage REAL,
    roe REAL,
    roce REAL,
    asset_turnover REAL,
    working_capital REAL,
    PRIMARY KEY (msme_id, fiscal_year),
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS debt (
    loan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    msme_id TEXT,
    amount REAL,
    interest_rate REAL,
    outstanding_balance REAL,
    tenure_years REAL,
    purpose TEXT,
    collateral TEXT,
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS documents (
    doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
    msme_id TEXT,
    doc_type TEXT,
    source_file TEXT,
    file_hash TEXT,
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);

CREATE TABLE IF NOT EXISTS chunks_meta (
    chunk_id TEXT PRIMARY KEY,
    doc_id INTEGER,
    msme_id TEXT,
    fiscal_year TEXT,
    section TEXT,
    FOREIGN KEY (doc_id) REFERENCES documents(doc_id)
);

CREATE TABLE IF NOT EXISTS ingestion_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    msme_id TEXT,
    file TEXT,
    status TEXT,
    error TEXT,
    timestamp TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    chunk_id UNINDEXED,
    text
);

CREATE TABLE IF NOT EXISTS entity_fields (
    msme_id TEXT,
    table_name TEXT,
    row_index INTEGER,
    field_name TEXT,
    field_value TEXT,
    extracted_by TEXT,
    PRIMARY KEY (msme_id, table_name, row_index, field_name),
    FOREIGN KEY (msme_id) REFERENCES msme(msme_id)
);
