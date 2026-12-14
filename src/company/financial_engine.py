"""Deterministic Python Financial Data Engine for Indian Listed Companies.

Computes multi-year growth trends, CAGRs, profitability margins, leverage &
liquidity ratios, cash-flow quality metrics, and banking-specific metrics strictly
from verified SQLite financial rows. Missing or zero-denominator inputs yield
None (never fabricated), and industrial ratios are never blindly applied to banks.
"""

from typing import List, Optional

from src.company.models import (
    CalculatedRatios,
    FinancialStatementRecord,
    MultiYearTrendSummary,
)


def _round_opt(val: Optional[float], digits: int = 2) -> Optional[float]:
    return round(val, digits) if val is not None else None


def compute_yoy_growth(previous: Optional[float], current: Optional[float]) -> Optional[float]:
    """Compute percentage year-over-year growth; returns None if prior value <= 0."""
    if previous is None or current is None or previous <= 0:
        return None
    return round(((current - previous) / previous) * 100.0, 2)


def compute_cagr(
    start_value: Optional[float],
    end_value: Optional[float],
    periods: int,
) -> Optional[float]:
    """Compute Compound Annual Growth Rate (%) across `periods` transitions."""
    if start_value is None or end_value is None or periods <= 0:
        return None
    if start_value <= 0 or end_value <= 0:
        return None
    cagr = ((end_value / start_value) ** (1.0 / periods) - 1.0) * 100.0
    return round(cagr, 2)


def _safe_ratio(numerator: Optional[float], denominator: Optional[float], scale: float = 1.0) -> Optional[float]:
    if numerator is None or denominator is None or denominator <= 0:
        return None
    return round((numerator / denominator) * scale, 2)


def _detect_banking_entity(
    records: List[FinancialStatementRecord],
    is_banking_entity: Optional[bool],
) -> bool:
    if is_banking_entity is not None:
        return is_banking_entity
    return any(
        r.total_deposits is not None
        or r.total_advances is not None
        or r.net_interest_income is not None
        or r.gross_npa_pct is not None
        or r.capital_adequacy_ratio_pct is not None
        for r in records
    )


def analyze_financials(
    records: List[FinancialStatementRecord],
    *,
    is_banking_entity: Optional[bool] = None,
) -> MultiYearTrendSummary:
    """Calculate year-by-year ratios and multi-year trends from verified statements."""
    verified_records = [
        r for r in records if getattr(r, "validation_status", "verified") == "verified"
    ]
    if not verified_records:
        note = (
            "No verified financial statements available."
            if not records
            else "All supplied records require validation review or were rejected; none used in ratios."
        )
        return MultiYearTrendSummary(symbol="", data_provenance_notes=[note])

    ordered = sorted(verified_records, key=lambda r: r.fiscal_year_end)
    symbol = ordered[-1].symbol
    is_bank = _detect_banking_entity(ordered, is_banking_entity)
    yearly_ratios: List[CalculatedRatios] = []
    provenance_notes: List[str] = []

    for idx, rec in enumerate(ordered):
        prev = ordered[idx - 1] if idx > 0 else None
        missing: List[str] = []

        if is_bank:
            # Banks follow RBI banking accounting: omit inapplicable industrial ratios
            missing.append(
                "operating_margin_pct, debt_to_equity, interest_coverage, current_ratio omitted for banking entity (deposits & interest operations follow RBI banking accounting)."
            )
            opm = None
            debt_eq = None
            int_cov = None
            curr_ratio = None
            cfo_pat = None
            fcf = None

            npm = _safe_ratio(rec.net_profit, rec.revenue, scale=100.0)
            roe = _safe_ratio(rec.net_profit, rec.total_equity, scale=100.0)
            if roe is None:
                missing.append("return_on_equity_pct (requires net_profit and positive total_equity)")

            ldr = _safe_ratio(rec.total_advances, rec.total_deposits, scale=100.0)
            if ldr is None:
                missing.append("loan_to_deposit_ratio_pct (requires total_advances and positive total_deposits)")

            roa = _safe_ratio(rec.net_profit, rec.total_assets, scale=100.0)
            if roa is None:
                missing.append("roa_pct (requires net_profit and positive total_assets)")

            nii_assets = _safe_ratio(rec.net_interest_income, rec.total_assets, scale=100.0)
            if nii_assets is None:
                missing.append("nii_to_assets_pct (requires net_interest_income and positive total_assets)")
        else:
            ldr = None
            roa = None
            nii_assets = None

            opm = _safe_ratio(rec.operating_profit, rec.revenue, scale=100.0)
            if opm is None:
                missing.append("operating_margin_pct (requires operating_profit and positive revenue)")

            npm = _safe_ratio(rec.net_profit, rec.revenue, scale=100.0)
            if npm is None:
                missing.append("net_profit_margin_pct (requires net_profit and positive revenue)")

            roe = _safe_ratio(rec.net_profit, rec.total_equity, scale=100.0)
            if roe is None:
                missing.append("return_on_equity_pct (requires net_profit and positive total_equity)")

            debt_eq = _safe_ratio(rec.total_debt, rec.total_equity, scale=1.0)
            if debt_eq is None:
                missing.append("debt_to_equity (requires verified total_debt and positive total_equity)")

            int_cov = _safe_ratio(rec.operating_profit, rec.finance_cost, scale=1.0)
            if int_cov is None:
                missing.append("interest_coverage (requires operating_profit and positive finance_cost)")

            curr_ratio = _safe_ratio(rec.current_assets, rec.current_liabilities, scale=1.0)
            if curr_ratio is None:
                missing.append("current_ratio (requires current_assets and positive current_liabilities)")

            cfo_pat = _safe_ratio(rec.operating_cash_flow, rec.net_profit, scale=1.0)
            if cfo_pat is None:
                missing.append("cfo_to_pat_ratio (requires operating_cash_flow and positive net_profit)")

            fcf = None
            if rec.operating_cash_flow is not None and rec.capex is not None:
                fcf = round(rec.operating_cash_flow - abs(rec.capex), 2)
            else:
                missing.append("free_cash_flow (requires operating_cash_flow and verified capex)")

        rev_yoy = compute_yoy_growth(prev.revenue if prev else None, rec.revenue)
        pat_yoy = compute_yoy_growth(prev.net_profit if prev else None, rec.net_profit)

        yearly_ratios.append(
            CalculatedRatios(
                symbol=rec.symbol,
                fiscal_year=rec.fiscal_year,
                reporting_period=rec.reporting_period,
                statement_type=rec.statement_type,
                currency_unit=rec.currency_unit,
                is_banking_entity=is_bank,
                operating_margin_pct=opm,
                net_profit_margin_pct=npm,
                return_on_equity_pct=roe,
                debt_to_equity=debt_eq,
                interest_coverage=int_cov,
                current_ratio=curr_ratio,
                cfo_to_pat_ratio=cfo_pat,
                free_cash_flow=fcf,
                revenue_yoy_growth_pct=rev_yoy,
                net_profit_yoy_growth_pct=pat_yoy,
                loan_to_deposit_ratio_pct=ldr,
                nii_to_assets_pct=nii_assets,
                roa_pct=roa,
                reported_gross_npa_pct=rec.gross_npa_pct if is_bank else None,
                reported_net_npa_pct=rec.net_npa_pct if is_bank else None,
                reported_car_pct=rec.capital_adequacy_ratio_pct if is_bank else None,
                reported_nim_pct=rec.net_interest_margin_pct if is_bank else None,
                reported_casa_pct=rec.casa_ratio_pct if is_bank else None,
                missing_inputs=missing,
                source_name=rec.source_name,
                document_reference=rec.document_reference,
                source_url=rec.source_url,
            )
        )

        unit_note = f" [{rec.unit_conversion_note}]" if rec.unit_conversion_note else ""
        page_note = f" (p. {rec.source_page})" if rec.source_page else ""
        provenance_notes.append(
            f"{rec.fiscal_year} ({rec.reporting_period}): {rec.source_name} — {rec.document_reference}{page_note}{unit_note}"
        )

    periods = len(ordered) - 1
    rev_cagr = compute_cagr(ordered[0].revenue, ordered[-1].revenue, periods) if periods > 0 else None
    op_cagr = compute_cagr(ordered[0].operating_profit, ordered[-1].operating_profit, periods) if periods > 0 else None
    pat_cagr = compute_cagr(ordered[0].net_profit, ordered[-1].net_profit, periods) if periods > 0 else None

    return MultiYearTrendSummary(
        symbol=symbol,
        years_covered=[r.fiscal_year for r in ordered],
        latest_fiscal_year=ordered[-1].fiscal_year,
        revenue_cagr_pct=rev_cagr,
        operating_profit_cagr_pct=op_cagr,
        net_profit_cagr_pct=pat_cagr,
        yearly_ratios=yearly_ratios,
        data_provenance_notes=provenance_notes,
    )
