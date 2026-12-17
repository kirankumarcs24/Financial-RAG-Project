"""SQLite persistence repository for Deep Company Analysis.

Isolated strictly under data/company/company_financials.db (never touches
existing regulatory data/, bm25_index/, or qdrant_db/). Designed with standard
relational SQL tables so future migration to PostgreSQL remains straightforward.
"""

import json
from pathlib import Path
import sqlite3
from typing import List, Optional

from config import settings
from src.company.models import (
    AcquisitionRecord,
    CompanyAnnouncement,
    CompanyDataAvailability,
    CompanyDocumentRecord,
    CompanyProfile,
    FinancialStatementRecord,
)
from src.company.validation import ValidationOutcome, validate_financial_statement


class CompanyDatabase:
    """Thread-safe per-operation SQLite repository for Indian listed company data."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path if db_path is not None else settings.company_db_path
        self._memory_conn: Optional[sqlite3.Connection] = None

        if self.db_path == ":memory:":
            self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._memory_conn.row_factory = sqlite3.Row
        else:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        self.init_schema()

    def _get_conn(self) -> tuple[sqlite3.Connection, bool]:
        if self._memory_conn is not None:
            return self._memory_conn, False
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn, True

    def close(self) -> None:
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None

    def init_schema(self) -> None:
        """Create normalized company tables if they do not exist."""
        conn, should_close = self._get_conn()
        try:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS companies (
                    symbol TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    bse_code TEXT,
                    isin TEXT,
                    cin TEXT,
                    sector TEXT NOT NULL DEFAULT '',
                    industry TEXT NOT NULL DEFAULT '',
                    headquarters TEXT NOT NULL DEFAULT '',
                    ir_website TEXT,
                    overview TEXT NOT NULL DEFAULT '',
                    source_name TEXT NOT NULL,
                    document_reference TEXT NOT NULL,
                    source_url TEXT
                );

                CREATE TABLE IF NOT EXISTS financial_statements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    fiscal_year TEXT NOT NULL,
                    fiscal_year_end TEXT NOT NULL,
                    reporting_period TEXT NOT NULL,
                    statement_type TEXT NOT NULL,
                    accounting_standard TEXT NOT NULL,
                    currency_unit TEXT NOT NULL,
                    revenue REAL,
                    operating_profit REAL,
                    finance_cost REAL,
                    profit_before_tax REAL,
                    net_profit REAL,
                    total_assets REAL,
                    total_equity REAL,
                    current_assets REAL,
                    current_liabilities REAL,
                    non_current_liabilities REAL,
                    total_debt REAL,
                    operating_cash_flow REAL,
                    capex REAL,
                    notes TEXT,
                    source_name TEXT NOT NULL,
                    document_reference TEXT NOT NULL,
                    source_url TEXT,
                    UNIQUE(symbol, fiscal_year, statement_type),
                    FOREIGN KEY(symbol) REFERENCES companies(symbol) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS announcements (
                    announcement_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    announced_date TEXT NOT NULL,
                    category TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    fiscal_year TEXT,
                    source_name TEXT NOT NULL,
                    document_reference TEXT NOT NULL,
                    source_url TEXT,
                    FOREIGN KEY(symbol) REFERENCES companies(symbol) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS company_documents (
                    doc_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    title TEXT NOT NULL,
                    doc_type TEXT NOT NULL,
                    fiscal_year TEXT NOT NULL,
                    reporting_period TEXT NOT NULL,
                    file_path TEXT,
                    source_name TEXT NOT NULL,
                    document_reference TEXT NOT NULL,
                    source_url TEXT,
                    publication_date TEXT,
                    download_date TEXT,
                    ingestion_status TEXT NOT NULL DEFAULT 'registered',
                    download_note TEXT,
                    file_sha256 TEXT,
                    page_count INTEGER,
                    FOREIGN KEY(symbol) REFERENCES companies(symbol) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS acquisition_logs (
                    acquisition_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    fiscal_year TEXT NOT NULL,
                    report_title TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    publication_date TEXT,
                    download_date TEXT NOT NULL,
                    status TEXT NOT NULL,
                    local_path TEXT,
                    file_sha256 TEXT,
                    reason TEXT,
                    FOREIGN KEY(symbol) REFERENCES companies(symbol) ON DELETE CASCADE
                );
                """
            )
            self._ensure_columns(
                conn,
                "financial_statements",
                {
                    "net_interest_income": "REAL",
                    "total_deposits": "REAL",
                    "total_advances": "REAL",
                    "gross_npa_pct": "REAL",
                    "net_npa_pct": "REAL",
                    "capital_adequacy_ratio_pct": "REAL",
                    "casa_ratio_pct": "REAL",
                    "net_interest_margin_pct": "REAL",
                    "source_page": "INTEGER",
                    "original_unit": "TEXT",
                    "unit_conversion_note": "TEXT",
                    "original_values_json": "TEXT DEFAULT '{}'",
                    "validation_status": "TEXT NOT NULL DEFAULT 'verified'",
                    "validation_notes": "TEXT",
                },
            )
            self._ensure_columns(
                conn,
                "company_documents",
                {
                    "publication_date": "TEXT",
                    "download_date": "TEXT",
                    "ingestion_status": "TEXT NOT NULL DEFAULT 'registered'",
                    "download_note": "TEXT",
                    "file_sha256": "TEXT",
                    "page_count": "INTEGER",
                    "bm25_pages_indexed": "INTEGER",
                    "dense_pages_indexed": "INTEGER",
                    "coverage_type": "TEXT",
                },
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    @staticmethod
    def _ensure_columns(
        conn: sqlite3.Connection,
        table: str,
        columns: dict[str, str],
    ) -> None:
        existing = {
            str(r["name"])
            for r in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        for col_name, col_def in columns.items():
            if col_name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

    def upsert_company(self, profile: CompanyProfile) -> None:
        conn, should_close = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO companies (
                    symbol, name, exchange, bse_code, isin, cin,
                    sector, industry, headquarters, ir_website, overview,
                    source_name, document_reference, source_url
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol) DO UPDATE SET
                    name = excluded.name,
                    exchange = excluded.exchange,
                    bse_code = excluded.bse_code,
                    isin = excluded.isin,
                    cin = excluded.cin,
                    sector = excluded.sector,
                    industry = excluded.industry,
                    headquarters = excluded.headquarters,
                    ir_website = excluded.ir_website,
                    overview = excluded.overview,
                    source_name = excluded.source_name,
                    document_reference = excluded.document_reference,
                    source_url = excluded.source_url
                """,
                (
                    profile.symbol.strip().upper(),
                    profile.name,
                    profile.exchange,
                    profile.bse_code,
                    profile.isin,
                    profile.cin,
                    profile.sector,
                    profile.industry,
                    profile.headquarters,
                    profile.ir_website,
                    profile.overview,
                    profile.source_name,
                    profile.document_reference,
                    profile.source_url,
                ),
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    def _attach_availability(
        self,
        conn: sqlite3.Connection,
        profiles: List[CompanyProfile],
    ) -> List[CompanyProfile]:
        """Compute live data-availability flags from ingested tables (never hardcoded)."""
        if not profiles:
            return profiles

        symbols = [p.symbol.upper() for p in profiles]
        placeholders = ",".join("?" for _ in symbols)

        fin_rows = conn.execute(
            f"""
            SELECT symbol,
                   COUNT(DISTINCT fiscal_year) AS fin_count,
                   MAX(fiscal_year_end) AS max_end
            FROM financial_statements
            WHERE symbol IN ({placeholders})
              AND COALESCE(validation_status, 'verified') = 'verified'
            GROUP BY symbol
            """,
            symbols,
        ).fetchall()

        review_rows = conn.execute(
            f"""
            SELECT symbol, COUNT(*) AS review_count
            FROM financial_statements
            WHERE symbol IN ({placeholders})
              AND validation_status = 'needs_review'
            GROUP BY symbol
            """,
            symbols,
        ).fetchall()
        review_count_map = {str(r["symbol"]).upper(): int(r["review_count"]) for r in review_rows}

        latest_fy_by_symbol: dict[str, str] = {}
        if fin_rows:
            fy_rows = conn.execute(
                f"""
                SELECT symbol, fiscal_year
                FROM financial_statements
                WHERE symbol IN ({placeholders})
                  AND COALESCE(validation_status, 'verified') = 'verified'
                ORDER BY fiscal_year_end DESC
                """,
                symbols,
            ).fetchall()
            for r in fy_rows:
                sym = str(r["symbol"]).upper()
                if sym not in latest_fy_by_symbol:
                    latest_fy_by_symbol[sym] = str(r["fiscal_year"])

        fin_count_map = {str(r["symbol"]).upper(): int(r["fin_count"]) for r in fin_rows}

        doc_rows = conn.execute(
            f"""
            SELECT symbol,
                   COUNT(*) AS doc_count,
                   SUM(COALESCE(bm25_pages_indexed, CASE WHEN ingestion_status = 'downloaded_and_indexed' THEN COALESCE(page_count, 0) ELSE 0 END)) AS bm25_pages,
                   SUM(COALESCE(dense_pages_indexed, CASE WHEN ingestion_status = 'downloaded_and_indexed' THEN COALESCE(page_count, 0) ELSE 0 END)) AS dense_pages,
                   SUM(COALESCE(page_count, 0)) AS total_pages,
                   SUM(
                       CASE
                           WHEN coverage_type IN ('selective_priority', 'partial', 'bm25_only')
                             OR (
                               page_count IS NOT NULL AND page_count > 0 AND (
                                 (bm25_pages_indexed IS NOT NULL AND bm25_pages_indexed < page_count)
                                 OR (dense_pages_indexed IS NOT NULL AND dense_pages_indexed < page_count)
                               )
                             )
                           THEN 1 ELSE 0
                       END
                   ) AS partial_count
            FROM company_documents
            WHERE symbol IN ({placeholders})
              AND COALESCE(ingestion_status, 'registered') IN ('registered', 'downloaded_and_indexed')
            GROUP BY symbol
            """,
            symbols,
        ).fetchall()
        doc_count_map = {str(r["symbol"]).upper(): int(r["doc_count"]) for r in doc_rows}
        bm25_pages_map = {str(r["symbol"]).upper(): int(r["bm25_pages"] or 0) for r in doc_rows}
        dense_pages_map = {str(r["symbol"]).upper(): int(r["dense_pages"] or 0) for r in doc_rows}
        total_pages_map = {str(r["symbol"]).upper(): int(r["total_pages"] or 0) for r in doc_rows}
        partial_map = {str(r["symbol"]).upper(): bool(int(r["partial_count"] or 0) > 0) for r in doc_rows}

        pending_rows = conn.execute(
            f"""
            SELECT symbol, COUNT(*) AS pending_count
            FROM company_documents
            WHERE symbol IN ({placeholders})
              AND COALESCE(ingestion_status, 'registered') IN ('manual_upload_required', 'download_failed')
            GROUP BY symbol
            """,
            symbols,
        ).fetchall()
        pending_count_map = {str(r["symbol"]).upper(): int(r["pending_count"]) for r in pending_rows}

        ann_rows = conn.execute(
            f"""
            SELECT symbol, COUNT(*) AS ann_count
            FROM announcements
            WHERE symbol IN ({placeholders})
            GROUP BY symbol
            """,
            symbols,
        ).fetchall()
        ann_count_map = {str(r["symbol"]).upper(): int(r["ann_count"]) for r in ann_rows}

        enriched: List[CompanyProfile] = []
        for prof in profiles:
            sym = prof.symbol.upper()
            fin_cnt = fin_count_map.get(sym, 0)
            review_cnt = review_count_map.get(sym, 0)
            doc_cnt = doc_count_map.get(sym, 0)
            ann_cnt = ann_count_map.get(sym, 0)
            pending_cnt = pending_count_map.get(sym, 0)
            is_partial = partial_map.get(sym, False)
            proc_req = doc_cnt == 0 and (pending_cnt > 0 or fin_cnt == 0)
            if doc_cnt > 0 and is_partial:
                stage = "partial_coverage"
            elif doc_cnt > 0:
                stage = "indexed"
            elif fin_cnt > 0:
                stage = "financials_only"
            elif pending_cnt > 0:
                stage = "processing_required"
            else:
                stage = "profile_only"

            avail = CompanyDataAvailability(
                profile_available=True,
                financial_data_available=fin_cnt > 0,
                annual_reports_indexed=doc_cnt > 0,
                announcements_available=ann_cnt > 0,
                partial_report_coverage=is_partial,
                processing_required=proc_req,
                last_available_fiscal_year=latest_fy_by_symbol.get(sym),
                financial_years_count=fin_cnt,
                needs_review_count=review_cnt,
                indexed_documents_count=doc_cnt,
                announcements_count=ann_cnt,
                bm25_pages_indexed=bm25_pages_map.get(sym, 0),
                dense_pages_indexed=dense_pages_map.get(sym, 0),
                total_report_pages=total_pages_map.get(sym, 0),
                availability_stage=stage,
            )
            enriched.append(prof.model_copy(update={"data_availability": avail}))
        return enriched

    def get_company_availability(self, symbol: str) -> CompanyDataAvailability:
        """Return live availability status for a single company symbol."""
        prof = self.get_company(symbol)
        if prof is not None and prof.data_availability is not None:
            return prof.data_availability
        return CompanyDataAvailability(profile_available=prof is not None)

    def get_company(self, symbol: str) -> Optional[CompanyProfile]:
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM companies WHERE symbol = ?",
                (norm,),
            ).fetchone()
            if not row:
                return None
            enriched = self._attach_availability(conn, [CompanyProfile(**dict(row))])
            return enriched[0]
        finally:
            if should_close:
                conn.close()

    def search_catalogue(
        self,
        query: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
        sector: Optional[str] = None,
    ) -> tuple[List[CompanyProfile], int]:
        """Search or browse all catalogue companies with pagination and sector filtering."""
        cleaned = (query or "").strip()
        sector_cleaned = (sector or "").strip()
        bounded_limit = min(100, max(1, int(limit)))
        bounded_offset = max(0, int(offset))

        where_clauses: List[str] = []
        params: List[object] = []

        if cleaned:
            like_pat = f"%{cleaned.lower()}%"
            where_clauses.append(
                "("
                "LOWER(symbol) LIKE ? "
                "OR LOWER(name) LIKE ? "
                "OR LOWER(COALESCE(bse_code, '')) LIKE ? "
                "OR LOWER(COALESCE(isin, '')) LIKE ? "
                "OR LOWER(sector) LIKE ? "
                "OR LOWER(industry) LIKE ?"
                ")"
            )
            params.extend([like_pat, like_pat, like_pat, like_pat, like_pat, like_pat])

        if sector_cleaned and sector_cleaned.upper() != "ALL":
            where_clauses.append("LOWER(sector) = ?")
            params.append(sector_cleaned.lower())

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        if cleaned:
            exact_upper = cleaned.upper()
            order_sql = """
                ORDER BY
                    CASE
                        WHEN UPPER(symbol) = ? THEN 0
                        WHEN UPPER(COALESCE(bse_code, '')) = ? THEN 1
                        WHEN UPPER(COALESCE(isin, '')) = ? THEN 2
                        WHEN LOWER(name) LIKE ? THEN 3
                        ELSE 4
                    END,
                    name ASC
            """
            order_params: List[object] = [
                exact_upper,
                exact_upper,
                exact_upper,
                f"{cleaned.lower()}%",
            ]
        else:
            order_sql = "ORDER BY name ASC"
            order_params = []

        conn, should_close = self._get_conn()
        try:
            count_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM companies {where_sql}",
                params,
            ).fetchone()
            total_matching = int(count_row["cnt"]) if count_row else 0

            rows = conn.execute(
                f"""
                SELECT * FROM companies
                {where_sql}
                {order_sql}
                LIMIT ? OFFSET ?
                """,
                [*params, *order_params, bounded_limit, bounded_offset],
            ).fetchall()

            profiles = self._attach_availability(
                conn,
                [CompanyProfile(**dict(r)) for r in rows],
            )
            return profiles, total_matching
        finally:
            if should_close:
                conn.close()

    def search_companies(self, query: str, limit: int = 10) -> List[CompanyProfile]:
        """Search listed companies by symbol, name, BSE code, ISIN, sector, or industry."""
        cleaned = (query or "").strip()
        if not cleaned:
            return []
        matches, _ = self.search_catalogue(query=cleaned, limit=limit, offset=0)
        return matches

    def list_sectors(self) -> List[str]:
        """Return distinct sorted sectors present in the company catalogue."""
        conn, should_close = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT DISTINCT sector FROM companies WHERE sector != '' ORDER BY sector ASC"
            ).fetchall()
            return [str(r["sector"]) for r in rows]
        finally:
            if should_close:
                conn.close()

    def list_companies(self) -> List[CompanyProfile]:
        conn, should_close = self._get_conn()
        try:
            rows = conn.execute("SELECT * FROM companies ORDER BY name ASC").fetchall()
            return self._attach_availability(
                conn,
                [CompanyProfile(**dict(r)) for r in rows],
            )
        finally:
            if should_close:
                conn.close()

    def _row_to_financial_record(self, r: sqlite3.Row) -> FinancialStatementRecord:
        d = dict(r)
        d.pop("id", None)
        raw_json = d.pop("original_values_json", None)
        if raw_json:
            try:
                d["original_values"] = json.loads(raw_json)
            except Exception:
                d["original_values"] = {}
        else:
            d["original_values"] = {}
        if d.get("validation_status") is None:
            d["validation_status"] = "verified"
        return FinancialStatementRecord(**d)

    def get_financial_statement_one(
        self,
        symbol: str,
        fiscal_year: str,
        statement_type: str = "consolidated",
    ) -> Optional[FinancialStatementRecord]:
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            row = conn.execute(
                """
                SELECT * FROM financial_statements
                WHERE symbol = ? AND fiscal_year = ? AND statement_type = ?
                """,
                (norm, fiscal_year.strip(), statement_type),
            ).fetchone()
            return self._row_to_financial_record(row) if row else None
        finally:
            if should_close:
                conn.close()

    def upsert_financial_statement(self, record: FinancialStatementRecord) -> None:
        conn, should_close = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO financial_statements (
                    symbol, fiscal_year, fiscal_year_end, reporting_period,
                    statement_type, accounting_standard, currency_unit,
                    revenue, operating_profit, finance_cost, profit_before_tax, net_profit,
                    total_assets, total_equity, current_assets, current_liabilities,
                    non_current_liabilities, total_debt, operating_cash_flow, capex,
                    net_interest_income, total_deposits, total_advances,
                    gross_npa_pct, net_npa_pct, capital_adequacy_ratio_pct,
                    casa_ratio_pct, net_interest_margin_pct,
                    notes, source_name, document_reference, source_url,
                    source_page, original_unit, unit_conversion_note,
                    original_values_json, validation_status, validation_notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, fiscal_year, statement_type) DO UPDATE SET
                    fiscal_year_end = excluded.fiscal_year_end,
                    reporting_period = excluded.reporting_period,
                    accounting_standard = excluded.accounting_standard,
                    currency_unit = excluded.currency_unit,
                    revenue = excluded.revenue,
                    operating_profit = excluded.operating_profit,
                    finance_cost = excluded.finance_cost,
                    profit_before_tax = excluded.profit_before_tax,
                    net_profit = excluded.net_profit,
                    total_assets = excluded.total_assets,
                    total_equity = excluded.total_equity,
                    current_assets = excluded.current_assets,
                    current_liabilities = excluded.current_liabilities,
                    non_current_liabilities = excluded.non_current_liabilities,
                    total_debt = excluded.total_debt,
                    operating_cash_flow = excluded.operating_cash_flow,
                    capex = excluded.capex,
                    net_interest_income = excluded.net_interest_income,
                    total_deposits = excluded.total_deposits,
                    total_advances = excluded.total_advances,
                    gross_npa_pct = excluded.gross_npa_pct,
                    net_npa_pct = excluded.net_npa_pct,
                    capital_adequacy_ratio_pct = excluded.capital_adequacy_ratio_pct,
                    casa_ratio_pct = excluded.casa_ratio_pct,
                    net_interest_margin_pct = excluded.net_interest_margin_pct,
                    notes = excluded.notes,
                    source_name = excluded.source_name,
                    document_reference = excluded.document_reference,
                    source_url = excluded.source_url,
                    source_page = excluded.source_page,
                    original_unit = excluded.original_unit,
                    unit_conversion_note = excluded.unit_conversion_note,
                    original_values_json = excluded.original_values_json,
                    validation_status = excluded.validation_status,
                    validation_notes = excluded.validation_notes
                """,
                (
                    record.symbol.strip().upper(),
                    record.fiscal_year.strip(),
                    record.fiscal_year_end,
                    record.reporting_period,
                    record.statement_type,
                    record.accounting_standard,
                    record.currency_unit,
                    record.revenue,
                    record.operating_profit,
                    record.finance_cost,
                    record.profit_before_tax,
                    record.net_profit,
                    record.total_assets,
                    record.total_equity,
                    record.current_assets,
                    record.current_liabilities,
                    record.non_current_liabilities,
                    record.total_debt,
                    record.operating_cash_flow,
                    record.capex,
                    record.net_interest_income,
                    record.total_deposits,
                    record.total_advances,
                    record.gross_npa_pct,
                    record.net_npa_pct,
                    record.capital_adequacy_ratio_pct,
                    record.casa_ratio_pct,
                    record.net_interest_margin_pct,
                    record.notes,
                    record.source_name,
                    record.document_reference,
                    record.source_url,
                    record.source_page,
                    record.original_unit,
                    record.unit_conversion_note,
                    json.dumps(record.original_values or {}),
                    record.validation_status,
                    record.validation_notes,
                ),
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    def ingest_financial_statement_validated(
        self,
        record: FinancialStatementRecord,
        *,
        is_banking_entity: Optional[bool] = None,
        source_unit: Optional[str] = None,
    ) -> ValidationOutcome:
        """Validate unit/arithmetic/conflicts before persisting; never silently overwrite verified rows."""
        norm_sym = record.symbol.strip().upper()
        if is_banking_entity is None:
            prof = self.get_company(norm_sym)
            is_banking_entity = bool(
                prof and "bank" in (prof.sector + " " + prof.industry).lower()
            )
        existing = self.get_financial_statement_one(
            norm_sym, record.fiscal_year, record.statement_type
        )
        outcome = validate_financial_statement(
            record,
            existing_verified=existing if (existing and existing.validation_status == "verified") else None,
            is_banking_entity=is_banking_entity,
            source_unit=source_unit,
        )
        if outcome.status == "rejected":
            return outcome
        if outcome.conflict_with_existing and existing is not None:
            # Preserve existing verified row untouched; flag conflict transparently in outcome
            return outcome
        self.upsert_financial_statement(outcome.record)
        return outcome

    def get_financial_statements(
        self,
        symbol: str,
        statement_type: str = "consolidated",
        limit_years: int = 5,
        include_unverified: bool = False,
    ) -> List[FinancialStatementRecord]:
        """Return chronological multi-year financial records (only verified by default)."""
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            status_clause = (
                ""
                if include_unverified
                else "AND COALESCE(validation_status, 'verified') = 'verified'"
            )
            rows = conn.execute(
                f"""
                SELECT * FROM (
                    SELECT * FROM financial_statements
                    WHERE symbol = ? AND statement_type = ? {status_clause}
                    ORDER BY fiscal_year_end DESC
                    LIMIT ?
                )
                ORDER BY fiscal_year_end ASC
                """,
                (norm, statement_type, max(1, int(limit_years))),
            ).fetchall()
            return [self._row_to_financial_record(r) for r in rows]
        finally:
            if should_close:
                conn.close()

    def upsert_announcement(self, item: CompanyAnnouncement) -> None:
        conn, should_close = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO announcements (
                    announcement_id, symbol, announced_date, category, title,
                    summary, fiscal_year, source_name, document_reference, source_url
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(announcement_id) DO UPDATE SET
                    announced_date = excluded.announced_date,
                    category = excluded.category,
                    title = excluded.title,
                    summary = excluded.summary,
                    fiscal_year = excluded.fiscal_year,
                    source_name = excluded.source_name,
                    document_reference = excluded.document_reference,
                    source_url = excluded.source_url
                """,
                (
                    item.announcement_id,
                    item.symbol.strip().upper(),
                    item.announced_date,
                    item.category,
                    item.title,
                    item.summary,
                    item.fiscal_year,
                    item.source_name,
                    item.document_reference,
                    item.source_url,
                ),
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    def get_announcements(self, symbol: str, limit: int = 20) -> List[CompanyAnnouncement]:
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT * FROM announcements
                WHERE symbol = ?
                ORDER BY announced_date DESC
                LIMIT ?
                """,
                (norm, max(1, int(limit))),
            ).fetchall()
            return [CompanyAnnouncement(**dict(r)) for r in rows]
        finally:
            if should_close:
                conn.close()

    def upsert_document(self, doc: CompanyDocumentRecord) -> None:
        conn, should_close = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO company_documents (
                    doc_id, symbol, title, doc_type, fiscal_year, reporting_period,
                    file_path, source_name, document_reference, source_url,
                    publication_date, download_date, ingestion_status, download_note,
                    file_sha256, page_count, bm25_pages_indexed, dense_pages_indexed, coverage_type
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    title = excluded.title,
                    doc_type = excluded.doc_type,
                    fiscal_year = excluded.fiscal_year,
                    reporting_period = excluded.reporting_period,
                    file_path = excluded.file_path,
                    source_name = excluded.source_name,
                    document_reference = excluded.document_reference,
                    source_url = excluded.source_url,
                    publication_date = excluded.publication_date,
                    download_date = excluded.download_date,
                    ingestion_status = excluded.ingestion_status,
                    download_note = excluded.download_note,
                    file_sha256 = excluded.file_sha256,
                    page_count = excluded.page_count,
                    bm25_pages_indexed = excluded.bm25_pages_indexed,
                    dense_pages_indexed = excluded.dense_pages_indexed,
                    coverage_type = excluded.coverage_type
                """,
                (
                    doc.doc_id,
                    doc.symbol.strip().upper(),
                    doc.title,
                    doc.doc_type,
                    doc.fiscal_year,
                    doc.reporting_period,
                    doc.file_path,
                    doc.source_name,
                    doc.document_reference,
                    doc.source_url,
                    doc.publication_date,
                    doc.download_date,
                    doc.ingestion_status,
                    doc.download_note,
                    doc.file_sha256,
                    doc.page_count,
                    doc.bm25_pages_indexed,
                    doc.dense_pages_indexed,
                    doc.coverage_type,
                ),
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    def get_document(self, doc_id: str) -> Optional[CompanyDocumentRecord]:
        """Look up a single registered company document by doc_id."""
        cleaned = (doc_id or "").strip()
        if not cleaned:
            return None
        conn, should_close = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM company_documents WHERE doc_id = ? LIMIT 1",
                (cleaned,),
            ).fetchone()
            if row is None:
                return None
            d = dict(row)
            if d.get("ingestion_status") is None:
                d["ingestion_status"] = "registered"
            return CompanyDocumentRecord(**d)
        finally:
            if should_close:
                conn.close()

    def get_documents(self, symbol: str) -> List[CompanyDocumentRecord]:
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT * FROM company_documents
                WHERE symbol = ?
                ORDER BY fiscal_year DESC, title ASC
                """,
                (norm,),
            ).fetchall()
            out: List[CompanyDocumentRecord] = []
            for r in rows:
                d = dict(r)
                if d.get("ingestion_status") is None:
                    d["ingestion_status"] = "registered"
                out.append(CompanyDocumentRecord(**d))
            return out
        finally:
            if should_close:
                conn.close()

    def upsert_acquisition_log(self, log: AcquisitionRecord) -> None:
        conn, should_close = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO acquisition_logs (
                    acquisition_id, symbol, fiscal_year, report_title, source_url,
                    publication_date, download_date, status, local_path, file_sha256, reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(acquisition_id) DO UPDATE SET
                    report_title = excluded.report_title,
                    source_url = excluded.source_url,
                    publication_date = excluded.publication_date,
                    download_date = excluded.download_date,
                    status = excluded.status,
                    local_path = excluded.local_path,
                    file_sha256 = excluded.file_sha256,
                    reason = excluded.reason
                """,
                (
                    log.acquisition_id,
                    log.symbol.strip().upper(),
                    log.fiscal_year,
                    log.report_title,
                    log.source_url,
                    log.publication_date,
                    log.download_date,
                    log.status,
                    log.local_path,
                    log.file_sha256,
                    log.reason,
                ),
            )
            conn.commit()
        finally:
            if should_close:
                conn.close()

    def get_acquisition_logs(self, symbol: str) -> List[AcquisitionRecord]:
        norm = symbol.strip().upper()
        conn, should_close = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT * FROM acquisition_logs
                WHERE symbol = ?
                ORDER BY fiscal_year DESC, download_date DESC
                """,
                (norm,),
            ).fetchall()
            return [AcquisitionRecord(**dict(r)) for r in rows]
        finally:
            if should_close:
                conn.close()
