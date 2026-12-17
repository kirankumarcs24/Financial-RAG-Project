"""Offline unit & API tests for Phase 5A Multi-Company Catalogue expansion."""

from pathlib import Path

from fastapi import HTTPException
import pytest

from src.api.company_router import (
    handle_company_financials,
    handle_company_profile,
    handle_company_search,
)
from src.company.database import CompanyDatabase
from src.company.models import CompanyProfile, FinancialStatementRecord
from src.company.seed_data import get_verified_company_profiles, seed_verified_companies


def test_catalogue_covers_all_requested_sectors_and_unique_identifiers() -> None:
    """Initial catalogue covers >=31 Indian listed companies across 7 sectors with verified IDs."""
    profiles = get_verified_company_profiles()
    assert len(profiles) >= 31

    symbols = [p.symbol for p in profiles]
    bse_codes = [p.bse_code for p in profiles if p.bse_code]
    isins = [p.isin for p in profiles if p.isin]

    assert len(symbols) == len(set(symbols))
    assert len(bse_codes) == len(set(bse_codes))
    assert len(isins) == len(set(isins))

    sectors = {p.sector for p in profiles}
    for expected_sector in (
        "Banking and Finance",
        "Information Technology",
        "Energy and Infrastructure",
        "Automobiles",
        "Pharmaceuticals and Healthcare",
        "FMCG and Consumer Goods",
        "Metals and Manufacturing",
    ):
        assert expected_sector in sectors

    # Requested representative tickers including special NSE characters (M&M, BAJAJ-AUTO)
    for expected_sym in (
        "HDFCBANK",
        "ICICIBANK",
        "SBIN",
        "AXISBANK",
        "KOTAKBANK",
        "BAJFINANCE",
        "INFY",
        "TCS",
        "WIPRO",
        "HCLTECH",
        "TECHM",
        "RELIANCE",
        "ONGC",
        "NTPC",
        "POWERGRID",
        "ADANIPORTS",
        "TATAMOTORS",
        "MARUTI",
        "M&M",
        "BAJAJ-AUTO",
        "SUNPHARMA",
        "DRREDDY",
        "CIPLA",
        "APOLLOHOSP",
        "ITC",
        "HINDUNILVR",
        "NESTLEIND",
        "ASIANPAINT",
        "TATASTEEL",
        "JSWSTEEL",
        "LT",
    ):
        assert expected_sym in symbols


def test_search_multiple_companies_by_symbol_bse_isin_and_pagination(tmp_path: Path) -> None:
    """Search works across the entire catalogue by name, NSE symbol, BSE code, ISIN, and sector."""
    db = CompanyDatabase(db_path=str(tmp_path / "catalogue.db"))
    try:
        seed_verified_companies(db)

        # Browse all paginated without query q=None
        page1 = handle_company_search(q=None, db=db, limit=12, offset=0)
        page2 = handle_company_search(q=None, db=db, limit=12, offset=12)
        page3 = handle_company_search(q=None, db=db, limit=12, offset=24)

        assert page1.total_matching >= 31
        assert page1.has_more is True
        assert len(page1.results) == 12
        combined_symbols = (
            [r.symbol for r in page1.results]
            + [r.symbol for r in page2.results]
            + [r.symbol for r in page3.results]
        )
        assert len(combined_symbols) == page1.total_matching
        assert len(set(combined_symbols)) == page1.total_matching

        # Multi-match query across Tata group companies
        tata_res = handle_company_search(q="Tata", db=db, limit=20)
        tata_symbols = {r.symbol for r in tata_res.results}
        assert {"TCS", "TATAMOTORS", "TATASTEEL"}.issubset(tata_symbols)

        # Multi-match query across Bank group
        bank_res = handle_company_search(q="Bank", db=db, limit=20)
        assert bank_res.total_matching >= 5
        assert "HDFCBANK" in {r.symbol for r in bank_res.results}

        # Exact search by NSE symbol (including M&M and BAJAJ-AUTO), BSE code, and ISIN
        assert handle_company_search(q="HDFCBANK", db=db).results[0].symbol == "HDFCBANK"
        assert handle_company_search(q="M&M", db=db).results[0].symbol == "M&M"
        assert handle_company_search(q="BAJAJ-AUTO", db=db).results[0].symbol == "BAJAJ-AUTO"
        assert handle_company_search(q="500180", db=db).results[0].symbol == "HDFCBANK"
        assert handle_company_search(q="532540", db=db).results[0].symbol == "TCS"
        assert handle_company_search(q="INE040A01034", db=db).results[0].symbol == "HDFCBANK"
        assert handle_company_search(q="INE467B01029", db=db).results[0].symbol == "TCS"
        assert handle_company_search(q="INE009A01021", db=db).results[0].symbol == "INFY"

        # Explicit whitespace query still returns 422
        with pytest.raises(HTTPException) as blank_exc:
            handle_company_search(q="   ", db=db)
        assert blank_exc.value.status_code == 422
    finally:
        db.close()


def test_company_without_financials_opens_honestly_and_never_inherits_infosys(tmp_path: Path) -> None:
    """Catalogue-only companies open their profile cleanly while reporting financial data unavailable."""
    db = CompanyDatabase(db_path=str(tmp_path / "isolation.db"))
    try:
        seed_verified_companies(db)

        # Seeded extended companies have verified financials only (annual reports not yet indexed)
        for sym in ("WIPRO", "TCS", "ICICIBANK", "M&M"):
            prof = handle_company_profile(sym, db)
            assert prof.profile.symbol == sym
            assert prof.data_availability.profile_available is True
            assert prof.data_availability.financial_data_available is True
            assert prof.data_availability.annual_reports_indexed is False
            assert prof.data_availability.availability_stage == "financials_only"

        # Profile-only companies without financial statements report unavailability and never inherit INFY
        for sym, name in (("PROFILEA", "Profile Only Alpha Ltd"), ("PROFILEB", "Profile Only Beta Ltd")):
            db.upsert_company(
                CompanyProfile(
                    symbol=sym,
                    name=name,
                    exchange="NSE",
                    sector="Information Technology",
                    industry="IT Services",
                    source_name="NSE Directory",
                    document_reference="Unit Test Fixture",
                )
            )
            prof = handle_company_profile(sym, db)
            assert prof.profile.symbol == sym
            assert prof.data_availability.profile_available is True
            assert prof.data_availability.financial_data_available is False
            assert prof.data_availability.annual_reports_indexed is False
            assert prof.data_availability.announcements_available is False
            assert prof.data_availability.last_available_fiscal_year is None
            assert prof.announcements == []
            assert prof.available_documents == []

            fin = handle_company_financials(sym, db)
            assert fin.symbol == sym
            assert fin.statements == []
            assert fin.trends.years_covered == []
            assert fin.trends.yearly_ratios == []
            assert any("No verified consolidated financial statements" in w for w in fin.missing_data_warnings)

        # Infosys preserves its 5-year verified financial statements and 2 announcements
        infy_prof = handle_company_profile("INFY", db)
        assert infy_prof.data_availability.profile_available is True
        assert infy_prof.data_availability.financial_data_available is True
        assert infy_prof.data_availability.financial_years_count == 5
        assert infy_prof.data_availability.last_available_fiscal_year == "FY2025"
        assert infy_prof.data_availability.announcements_available is True
        assert infy_prof.data_availability.announcements_count == 2
        assert infy_prof.data_availability.annual_reports_indexed is False

        infy_fin = handle_company_financials("INFY", db)
        assert [s.fiscal_year for s in infy_fin.statements] == [
            "FY2021",
            "FY2022",
            "FY2023",
            "FY2024",
            "FY2025",
        ]

        # Inserting a record for PROFILEA must never leak into PROFILEB
        db.upsert_financial_statement(
            FinancialStatementRecord(
                symbol="PROFILEA",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                revenue=255324.0,
                source_name="Test Verification Record",
                document_reference="Unit Isolation Check",
            )
        )
        assert db.get_company_availability("PROFILEA").financial_data_available is True
        assert db.get_company_availability("PROFILEB").financial_data_available is False
        assert handle_company_financials("PROFILEB", db).statements == []
    finally:
        db.close()
