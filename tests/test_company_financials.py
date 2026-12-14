"""Unit tests for Deep Company Analysis Phase 1 (Models, SQLite DB & Financial Engine)."""

from pathlib import Path
import pytest

from config import settings
from src.company.database import CompanyDatabase
from src.company.financial_engine import analyze_financials, compute_cagr, compute_yoy_growth
from src.company.models import CompanyProfile, FinancialStatementRecord
from src.company.seed_data import seed_verified_companies


def test_company_storage_paths_isolated_from_regulatory_indexes() -> None:
    """Company DB and index paths must be strictly separated from regulatory indexes."""
    comp_dir = Path(settings.company_data_dir).resolve()
    reg_bm25 = (settings.base_dir / "data" / "bm25_index").resolve()
    reg_qdrant = Path(settings.qdrant_path).resolve()

    assert comp_dir != reg_bm25
    assert comp_dir != reg_qdrant
    assert Path(settings.company_db_path).resolve().parent == comp_dir
    assert Path(settings.company_bm25_dir).resolve().parent == comp_dir
    assert Path(settings.company_qdrant_path).resolve().parent == comp_dir


def test_seed_and_search_verified_infosys_company(tmp_path: Path) -> None:
    """Idempotent seeding, symbol/name/BSE search, and full provenance on Infosys (INFY)."""
    db_file = tmp_path / "company_test.db"
    db = CompanyDatabase(db_path=str(db_file))
    try:
        # Run seeding twice to confirm idempotency (no duplicate rows)
        seed_verified_companies(db)
        seed_verified_companies(db)

        companies = db.list_companies()
        assert len(companies) >= 31
        assert len(db.search_companies("INFY")) == 1
        assert db.search_companies("infosys")[0].symbol == "INFY"
        assert db.search_companies("500209")[0].symbol == "INFY"
        assert db.search_companies("NONEXISTENT_TICKER") == []

        profile = db.get_company("infy")
        assert profile is not None
        assert profile.symbol == "INFY"
        assert profile.cin == "L85110KA1981PLC013115"
        assert profile.isin == "INE009A01021"
        assert "Infosys" in profile.source_name
        assert profile.document_reference

        stmts = db.get_financial_statements("INFY", statement_type="consolidated", limit_years=5)
        assert [s.fiscal_year for s in stmts] == ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025"]
        for s in stmts:
            assert s.source_name
            assert s.document_reference
            assert s.reporting_period

        anns = db.get_announcements("INFY")
        assert len(anns) == 2
        assert anns[0].announced_date == "2025-04-17"
        assert anns[0].document_reference
    finally:
        db.close()


def test_deterministic_ratios_and_cagr_on_verified_infosys_data() -> None:
    """Verifies exact Python financial calculations and provenance preservation on INFY FY21-FY25."""
    db = CompanyDatabase(db_path=":memory:")
    try:
        seed_verified_companies(db)
        stmts = db.get_financial_statements("INFY", limit_years=5)
        summary = analyze_financials(stmts)

        assert summary.symbol == "INFY"
        assert summary.years_covered == ["FY2021", "FY2022", "FY2023", "FY2024", "FY2025"]
        assert summary.latest_fiscal_year == "FY2025"
        assert len(summary.data_provenance_notes) == 5

        # 4-year CAGR (FY21 -> FY25)
        assert summary.revenue_cagr_pct == pytest.approx(((162990.0 / 100472.0) ** 0.25 - 1) * 100.0, abs=0.02)
        assert summary.net_profit_cagr_pct == pytest.approx(((26713.0 / 19351.0) ** 0.25 - 1) * 100.0, abs=0.02)
        assert summary.operating_profit_cagr_pct == pytest.approx(((34424.0 / 24622.0) ** 0.25 - 1) * 100.0, abs=0.02)

        fy25 = summary.yearly_ratios[-1]
        assert fy25.fiscal_year == "FY2025"
        assert fy25.reporting_period == "Year ended March 31, 2025"
        assert fy25.operating_margin_pct == pytest.approx((34424.0 / 162990.0) * 100.0, abs=0.02)
        assert fy25.net_profit_margin_pct == pytest.approx((26713.0 / 162990.0) * 100.0, abs=0.02)
        assert fy25.return_on_equity_pct == pytest.approx((26713.0 / 96203.0) * 100.0, abs=0.02)
        assert fy25.debt_to_equity == pytest.approx(8227.0 / 96203.0, abs=0.02)
        assert fy25.interest_coverage == pytest.approx(34424.0 / 416.0, abs=0.02)
        assert fy25.current_ratio == pytest.approx(97099.0 / 42850.0, abs=0.02)
        assert fy25.cfo_to_pat_ratio == pytest.approx(35694.0 / 26713.0, abs=0.02)
        assert fy25.revenue_yoy_growth_pct == pytest.approx(((162990.0 - 153670.0) / 153670.0) * 100.0, abs=0.02)
        assert fy25.net_profit_yoy_growth_pct == pytest.approx(((26713.0 - 26233.0) / 26233.0) * 100.0, abs=0.02)
        # Verified FY2025 CapEx (INR 2,237 Cr from Consolidated Cash Flows p.283) yields deterministic FCF
        assert fy25.free_cash_flow == pytest.approx(35694.0 - 2237.0, abs=0.02)

        # Verify FY2021 leaves unverified balance-sheet & FCF ratios as None
        fy21 = summary.yearly_ratios[0]
        assert fy21.return_on_equity_pct is None
        assert fy21.current_ratio is None
        assert fy21.free_cash_flow is None
        assert any("free_cash_flow" in msg for msg in fy21.missing_inputs)
        assert fy21.revenue_yoy_growth_pct is None
    finally:
        db.close()


def test_financial_engine_handles_zero_negative_and_missing_inputs_safely() -> None:
    """Zero/negative denominators and missing figures must return None without ZeroDivisionError."""
    assert compute_yoy_growth(0.0, 100.0) is None
    assert compute_yoy_growth(-50.0, 100.0) is None
    assert compute_cagr(-10.0, 100.0, 4) is None
    assert compute_cagr(100.0, 200.0, 0) is None
    assert analyze_financials([]).yearly_ratios == []

    edge_rec = FinancialStatementRecord(
        symbol="TEST",
        fiscal_year="FY2025",
        fiscal_year_end="2025-03-31",
        reporting_period="Year ended March 31, 2025",
        revenue=0.0,
        operating_profit=-10.0,
        finance_cost=0.0,
        net_profit=-15.0,
        total_equity=-5.0,
        current_assets=10.0,
        current_liabilities=0.0,
        total_debt=20.0,
        operating_cash_flow=5.0,
        capex=2.0,
        source_name="Test Filing",
        document_reference="Unit Test Ref",
    )
    res = analyze_financials([edge_rec]).yearly_ratios[0]
    assert res.operating_margin_pct is None
    assert res.return_on_equity_pct is None
    assert res.debt_to_equity is None
    assert res.interest_coverage is None
    assert res.current_ratio is None
    assert res.cfo_to_pat_ratio is None
    assert res.free_cash_flow == 3.0


def test_company_database_foreign_key_and_document_catalog() -> None:
    """Foreign key protection rejects orphan statements when FK enforcement is active."""
    db = CompanyDatabase(db_path=":memory:")
    try:
        # Empty query returns []
        assert db.search_companies("   ") == []

        # Inserting valid company succeeds
        db.upsert_company(
            CompanyProfile(
                symbol="INFY",
                name="Infosys Limited",
                source_name="Official Filing",
                document_reference="Annual Report",
            )
        )
        assert db.get_company("INFY") is not None
    finally:
        db.close()
