"""Intelligence Report Builder for Deep Company Analysis (Phase 3).

Combines verified SQLite financial statements, deterministic Python ratios/trends,
corporate announcements, and isolated CompanyRAG document evidence into a
structured CompanyIntelligenceReport that cleanly separates:
- Verified financial facts
- Calculated financial metrics (Python only)
- Explanatory AI-generated observations (optional Gemini layer)
- Missing or unavailable information
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.financial_engine import analyze_financials
from src.company.models import (
    AnalysisSection,
    CompanyAnswerCitation,
    CompanyIntelligenceReport,
    CompanyRetrievedChunk,
    FinancialStatementRecord,
    MultiYearTrendSummary,
)
from src.generation.generator import sanitize_error_message

logger = logging.getLogger(__name__)

_SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9.&_-]{0,19}$")
_FISCAL_YEAR_RE = re.compile(r"^(?:FY)?(\d{4})$", re.IGNORECASE)
_CITATION_TAG_RE = re.compile(r"\[Citation:\s*([^\]]+)\]", re.IGNORECASE)


def normalize_company_symbol(symbol: str) -> str:
    """Validate and normalize an NSE/BSE ticker symbol; raises ValueError on invalid input."""
    cleaned = (symbol or "").strip().upper()
    if not cleaned or not _SYMBOL_RE.fullmatch(cleaned):
        raise ValueError(
            f"Invalid company symbol '{symbol}'. Expected 1-20 characters (A-Z, 0-9, ., &, _, -)."
        )
    return cleaned


def parse_fiscal_year_number(year_str: str) -> int:
    """Parse 'FY2025' or '2025' into integer 2025; raises ValueError if invalid."""
    cleaned = (year_str or "").strip().upper().replace(" ", "")
    m = _FISCAL_YEAR_RE.fullmatch(cleaned)
    if not m:
        raise ValueError(
            f"Invalid fiscal year '{year_str}'. Use 'FY2021' or '2021' (4-digit year)."
        )
    yr = int(m.group(1))
    if yr < 1990 or yr > 2100:
        raise ValueError(f"Fiscal year '{year_str}' is outside supported range 1990-2100.")
    return yr


def filter_statements_by_year_range(
    statements: List[FinancialStatementRecord],
    start_year: Optional[str] = None,
    end_year: Optional[str] = None,
) -> Tuple[List[FinancialStatementRecord], Optional[str]]:
    """Validate optional fiscal year bounds and filter statements chronologically."""
    start_num = parse_fiscal_year_number(start_year) if start_year else None
    end_num = parse_fiscal_year_number(end_year) if end_year else None

    if start_num is not None and end_num is not None and start_num > end_num:
        raise ValueError(
            f"Invalid fiscal year range: start_year ({start_year}) cannot exceed end_year ({end_year})."
        )

    range_label: Optional[str] = None
    if start_num is not None or end_num is not None:
        s_lbl = f"FY{start_num}" if start_num is not None else "earliest"
        e_lbl = f"FY{end_num}" if end_num is not None else "latest"
        range_label = f"{s_lbl} to {e_lbl}"

    filtered: List[FinancialStatementRecord] = []
    for st in sorted(statements, key=lambda r: r.fiscal_year_end):
        try:
            st_yr = parse_fiscal_year_number(st.fiscal_year)
        except ValueError:
            st_yr = int(st.fiscal_year_end[:4])
        if start_num is not None and st_yr < start_num:
            continue
        if end_num is not None and st_yr > end_num:
            continue
        filtered.append(st)

    return filtered, range_label


_UNIT_DISPLAY_MAP: Dict[str, str] = {
    "INR_CRORE": "₹ crore",
    "INR_LAKH": "₹ lakh",
    "INR_MILLION": "₹ million",
    "USD_MILLION": "$ million",
}

_MISSING_INPUT_LABELS: Dict[str, str] = {
    "revenue": "revenue (total sales)",
    "operating_profit": "operating profit",
    "net_profit": "net profit",
    "total_equity": "shareholders' equity",
    "total_debt": "total debt",
    "finance_cost": "interest charges",
    "current_assets": "short-term assets",
    "current_liabilities": "short-term liabilities",
    "operating_cash_flow": "operating cash flow",
    "capex": "capital spending",
    "gross_npa_pct": "Gross NPA (overdue loans before provisions)",
    "net_npa_pct": "Net NPA (overdue loans after provisions)",
    "capital_adequacy_ratio_pct": "capital adequacy ratio (CAR)",
    "net_interest_income": "net interest income",
    "total_assets": "total assets",
    "total_deposits": "customer deposits",
    "total_advances": "total advances (loans)",
    "return_on_equity_pct": "Return on equity — how much profit the company earns from shareholders' money",
    "cfo_to_pat_ratio": "Cash from operations compared with net profit",
    "operating_margin_pct": "Operating profit margin — operating profit earned from sales",
    "net_profit_margin_pct": "Net profit margin — final profit kept from sales",
    "debt_to_equity": "Debt-to-equity ratio — borrowed money compared with shareholders' equity",
    "interest_coverage": "Interest coverage — how many times operating profit covers interest bills",
    "current_ratio": "Current ratio — short-term assets compared with short-term bills",
    "free_cash_flow": "Free cash flow — operating cash left after capital spending",
    "loan_to_deposit_ratio_pct": "Loan-to-deposit ratio — share of customer deposits lent out",
    "roa_pct": "Return on assets — profit earned relative to total bank assets",
    "nii_to_assets_pct": "Net interest margin relative to total bank assets",
}

_MISSING_INPUT_PATTERNS = sorted(
    _MISSING_INPUT_LABELS.items(),
    key=lambda kv: len(kv[0]),
    reverse=True,
)


def _human_unit(unit: Optional[str]) -> str:
    if not unit:
        return "reported units"
    return _UNIT_DISPLAY_MAP.get(unit.strip().upper(), unit)


def _human_missing_field(field_text: str) -> str:
    text = field_text.strip()
    if text in _MISSING_INPUT_LABELS:
        return _MISSING_INPUT_LABELS[text]
    for raw_key, friendly in _MISSING_INPUT_PATTERNS:
        text = re.sub(rf"\b{re.escape(raw_key)}\b", friendly, text)
    text = re.sub(r"\brequires\b", "needs", text)
    text = re.sub(r"\bverified capex\b", "verified capital spending", text)
    return text.replace("_", " ")


def _fmt_num(val: Optional[float], suffix: str = "", missing_text: str = "not available") -> str:
    if val is None:
        return missing_text
    return f"{val:,.2f}{suffix}"


def _fmt_currency_amt(val: Optional[float], unit_label: str) -> str:
    if val is None:
        return "not available in the reviewed report"
    if unit_label.startswith("₹"):
        unit_word = unit_label.lstrip("₹").strip()
        return f"₹ {val:,.2f} {unit_word}".strip()
    return f"{val:,.2f} {unit_label}".strip()


def _fmt_change_phrase(val: Optional[float], noun: str) -> Optional[str]:
    if val is None:
        return None
    if val > 0.5:
        return f"{noun} grew by {val:,.2f}%"
    if val < -0.5:
        return f"{noun} fell by {abs(val):,.2f}%"
    return f"{noun} stayed almost flat ({val:,.2f}%)"


class CompanyReportBuilder:
    """Assembles source-backed Deep Company Analysis reports from SQLite + Python math + CompanyRAG."""

    def __init__(
        self,
        db: CompanyDatabase,
        rag: Optional[CompanyRAG] = None,
        generator: Optional[Any] = None,
    ) -> None:
        self.db = db
        self.rag = rag
        self.generator = generator

    def _collect_company_evidence(
        self,
        symbol: str,
        focus_question: Optional[str],
        top_k_evidence: int,
    ) -> List[CompanyRetrievedChunk]:
        if self.rag is None:
            return []

        queries = [
            "management discussion analysis business overview revenue growth",
            "risk factors challenges uncertainty regulatory compliance margins",
        ]
        if focus_question and focus_question.strip():
            queries.insert(0, focus_question.strip())

        by_id: Dict[str, CompanyRetrievedChunk] = {}
        per_q_k = max(2, min(top_k_evidence, 4))
        for q in queries:
            try:
                hits = self.rag.retrieve(q, symbol=symbol, top_k=per_q_k)
            except Exception as exc:
                logger.warning("CompanyRAG retrieval error during report build for %s: %s", symbol, exc)
                continue
            for h in hits:
                existing = by_id.get(h.chunk_id)
                if existing is None or h.final_score > existing.final_score:
                    by_id[h.chunk_id] = h

        ordered = sorted(by_id.values(), key=lambda c: c.final_score, reverse=True)
        return ordered[:top_k_evidence]

    def _build_deterministic_sections(
        self,
        statements: List[FinancialStatementRecord],
        trends: MultiYearTrendSummary,
        evidence: List[CompanyRetrievedChunk],
    ) -> tuple[AnalysisSection, AnalysisSection, AnalysisSection, AnalysisSection, AnalysisSection, List[str]]:
        missing_warnings: List[str] = []

        if not statements:
            no_data = "No verified financial statements are available for this company and period yet."
            missing_warnings.append(no_data)
            return (
                AnalysisSection(heading="Sales & Earnings", deterministic_summary=no_data),
                AnalysisSection(heading="Profitability & Growth", deterministic_summary=no_data),
                AnalysisSection(heading="Debt & Financial Position", deterministic_summary=no_data),
                AnalysisSection(heading="Cash Flow", deterministic_summary=no_data),
                AnalysisSection(
                    heading="Important Risks & Report Notes",
                    deterministic_summary=(
                        f"Found {len(evidence)} relevant passage(s) in uploaded company reports."
                        if evidence
                        else "No annual report PDFs have been indexed for this company yet."
                    ),
                    supporting_chunk_ids=[e.chunk_id for e in evidence],
                ),
                missing_warnings,
            )

        latest_stmt = statements[-1]
        latest_ratio = trends.yearly_ratios[-1]
        unit_label = _human_unit(latest_stmt.currency_unit)
        basis_phrase = (
            "group results (consolidated)"
            if latest_stmt.statement_type == "consolidated"
            else "individual company results (standalone)"
        )

        # 1. Sales & Earnings
        if latest_ratio.is_banking_entity:
            growth_parts = [
                f"Reviewed {len(statements)} financial year(s) ({', '.join(trends.years_covered)}) using {basis_phrase}.",
                f"In {latest_stmt.fiscal_year} ({latest_stmt.reporting_period}), "
                f"Net Interest Income (core lending income after deposit interest) was {_fmt_currency_amt(latest_stmt.net_interest_income, unit_label)}, "
                f"Net Profit (final profit after taxes and provisions) was {_fmt_currency_amt(latest_stmt.net_profit, unit_label)}, "
                f"Customer Deposits were {_fmt_currency_amt(latest_stmt.total_deposits, unit_label)}, and "
                f"Total Advances (loans given) were {_fmt_currency_amt(latest_stmt.total_advances, unit_label)}.",
            ]
        else:
            growth_parts = [
                f"Reviewed {len(statements)} financial year(s) ({', '.join(trends.years_covered)}) using {basis_phrase}.",
                f"In {latest_stmt.fiscal_year} ({latest_stmt.reporting_period}), "
                f"Revenue (total sales) was {_fmt_currency_amt(latest_stmt.revenue, unit_label)}, "
                f"Operating Profit (earnings before interest and taxes) was {_fmt_currency_amt(latest_stmt.operating_profit, unit_label)}, and "
                f"Net Profit (final profit after taxes) was {_fmt_currency_amt(latest_stmt.net_profit, unit_label)}.",
            ]

        yoy_clauses = [
            c
            for c in (
                _fmt_change_phrase(latest_ratio.revenue_yoy_growth_pct, "sales"),
                _fmt_change_phrase(latest_ratio.net_profit_yoy_growth_pct, "net profit"),
            )
            if c is not None
        ]
        if yoy_clauses:
            growth_parts.append(
                f"Compared with the previous year, {' and '.join(yoy_clauses)}."
            )

        cagr_clauses = []
        if trends.revenue_cagr_pct is not None:
            cagr_clauses.append(f"revenue ({_fmt_num(trends.revenue_cagr_pct, '%')} per year)")
        if trends.operating_profit_cagr_pct is not None:
            cagr_clauses.append(f"operating profit ({_fmt_num(trends.operating_profit_cagr_pct, '%')} per year)")
        if trends.net_profit_cagr_pct is not None:
            cagr_clauses.append(f"net profit ({_fmt_num(trends.net_profit_cagr_pct, '%')} per year)")
        if cagr_clauses:
            growth_parts.append(
                f"Over {statements[0].fiscal_year}–{latest_stmt.fiscal_year}, average yearly growth (CAGR) covered {', '.join(cagr_clauses)}."
            )

        # 2. Profitability (calculated ratios with plain-English explanations)
        if latest_ratio.is_banking_entity:
            prof_summary = (
                f"In {latest_stmt.fiscal_year} ({basis_phrase}), calculated from reported banking figures: "
                f"Return on Assets (profit per ₹100 of bank assets) = {_fmt_num(latest_ratio.roa_pct, '%', 'not available in the reviewed report')}; "
                f"Lending Spread relative to Total Assets = {_fmt_num(latest_ratio.nii_to_assets_pct, '%', 'not available in the reviewed report')}; "
                f"Return on Equity (ROE, return earned on shareholders' capital) = {_fmt_num(latest_ratio.return_on_equity_pct, '%', 'not available in the reviewed report')}."
            )
        else:
            prof_summary = (
                f"In {latest_stmt.fiscal_year} ({basis_phrase}), calculated from reported figures: "
                f"Operating Margin (operating profit kept per ₹100 of sales) = {_fmt_num(latest_ratio.operating_margin_pct, '%', 'not available in the reviewed report')}; "
                f"Net Profit Margin (final profit kept per ₹100 of sales) = {_fmt_num(latest_ratio.net_profit_margin_pct, '%', 'not available in the reviewed report')}; "
                f"Return on Equity (ROE, profit earned on shareholders' money) = {_fmt_num(latest_ratio.return_on_equity_pct, '%', 'not available in the reviewed report')}."
            )

        # 3. Debt & Financial Position
        if latest_ratio.is_banking_entity:
            liq_parts = [
                f"In {latest_stmt.fiscal_year} ({basis_phrase}), calculated from reported banking figures: "
                f"Loan-to-Deposit Ratio (share of customer deposits lent as loans) = {_fmt_num(latest_ratio.loan_to_deposit_ratio_pct, '%', 'not available in the reviewed report')}; "
                f"Basel III Capital Adequacy (RBI safety capital cushion) = {_fmt_num(latest_ratio.reported_car_pct, '%', 'not reported in these filings')}; "
                f"Gross NPA (overdue loans before provisions) = {_fmt_num(latest_ratio.reported_gross_npa_pct, '%', 'not reported in these filings')}; "
                f"Net NPA (unprovided overdue loans) = {_fmt_num(latest_ratio.reported_net_npa_pct, '%', 'not reported in these filings')}. "
                "(Regular Debt-to-Equity and Current Ratio are not used for banks because customer deposits are normal bank funding.)"
            ]
        else:
            liq_parts = [
                f"In {latest_stmt.fiscal_year}, calculated from reported figures: "
                f"Debt-to-Equity (borrowed money compared with shareholders' equity — lower means less debt) = {_fmt_num(latest_ratio.debt_to_equity, 'x', 'not available in the reviewed report')}; "
                f"Interest Coverage (how many times operating profit covers yearly interest bills) = {_fmt_num(latest_ratio.interest_coverage, 'x', 'not available in the reviewed report')}; "
                f"Current Ratio (short-term assets divided by bills due within a year — above 1.0x shows healthy short-term cushion) = {_fmt_num(latest_ratio.current_ratio, 'x', 'not available in the reviewed report')}."
            ]
        if latest_stmt.notes:
            cleaned_note = latest_stmt.notes
            for raw_tok, human_lbl in _MISSING_INPUT_LABELS.items():
                cleaned_note = re.sub(rf"\b{re.escape(raw_tok)}\b", human_lbl, cleaned_note)
            liq_parts.append(f"Report note: {cleaned_note}")

        # 4. Cash Flow (or Bank Balance-Sheet Scale)
        if latest_ratio.is_banking_entity:
            cf_summary = (
                f"In {latest_stmt.fiscal_year}: Total Assets = {_fmt_currency_amt(latest_stmt.total_assets, unit_label)}, "
                f"Customer Deposits = {_fmt_currency_amt(latest_stmt.total_deposits, unit_label)}, and "
                f"Total Advances (loans) = {_fmt_currency_amt(latest_stmt.total_advances, unit_label)} "
                "(Industrial cash flow ratios do not apply to banking companies)."
            )
        else:
            cf_summary = (
                f"In {latest_stmt.fiscal_year}: "
                f"Operating Cash Flow (real cash generated by core business) = {_fmt_currency_amt(latest_stmt.operating_cash_flow, unit_label)}; "
                f"Cash-to-Profit Ratio (shows how much accounting profit arrived as cash) = {_fmt_num(latest_ratio.cfo_to_pat_ratio, 'x', 'not available in the reviewed report')}; "
                f"Free Cash Flow (operating cash left after capital spending) = {_fmt_currency_amt(latest_ratio.free_cash_flow, unit_label)}."
            )

        # Collect missing input gaps in plain language
        for r in trends.yearly_ratios:
            if r.missing_inputs:
                friendly_fields = ", ".join(_human_missing_field(f) for f in r.missing_inputs)
                missing_warnings.append(
                    f"{r.fiscal_year}: This information was not available in the reviewed report ({friendly_fields}), so related ratios were omitted."
                )

        # 5. Important Risks & Report Excerpts
        if evidence:
            refs = ", ".join(f"{e.doc_type} ({e.fiscal_year}, p. {e.page_start})" for e in evidence[:5])
            comm_summary = (
                f"Found {len(evidence)} relevant passage(s) from the company's official reports ({refs})."
            )
        else:
            comm_summary = (
                "No annual report PDFs have been indexed for this company yet; "
                "the numbers above come from verified financial statements."
            )
            missing_warnings.append("No annual report PDF passages are indexed for this company yet.")

        return (
            AnalysisSection(heading="Sales & Earnings", deterministic_summary=" ".join(growth_parts)),
            AnalysisSection(heading="Profitability & Growth", deterministic_summary=prof_summary),
            AnalysisSection(heading="Debt & Financial Position", deterministic_summary=" ".join(liq_parts)),
            AnalysisSection(heading="Cash Flow", deterministic_summary=cf_summary),
            AnalysisSection(
                heading="Important Risks & Report Notes",
                deterministic_summary=comm_summary,
                supporting_chunk_ids=[e.chunk_id for e in evidence],
            ),
            missing_warnings,
        )

    def _synthesize_ai_summary(
        self,
        company_name: str,
        symbol: str,
        growth: AnalysisSection,
        profitability: AnalysisSection,
        liquidity: AnalysisSection,
        cash_flow: AnalysisSection,
        evidence: List[CompanyRetrievedChunk],
        missing_warnings: List[str],
    ) -> tuple[Optional[str], bool, Optional[str], List[CompanyAnswerCitation], Optional[str]]:
        """Optional Gemini explanatory layer grounded strictly in verified metrics & evidence."""
        if (
            self.generator is None
            or not getattr(self.generator, "has_key", False)
            or getattr(self.generator, "client", None) is None
        ):
            return (
                None,
                False,
                None,
                [],
                "AI explanation was skipped because no API key is configured. Reported financial figures and report passages are shown below.",
            )

        permitted_ids = [e.chunk_id for e in evidence]
        evidence_blocks = []
        for idx, e in enumerate(evidence, start=1):
            evidence_blocks.append(
                f"Source {idx} | Chunk ID: {e.chunk_id} | {e.title} ({e.fiscal_year}, p.{e.page_start}) | "
                f"Section: {e.section_path}\nText: {e.text}"
            )

        prompt = (
            f"You are preparing a plain-English summary of {company_name} ({symbol}) for someone with no finance background.\n"
            "STRICT RULES:\n"
            "1. Do NOT calculate, modify, extrapolate, or invent ANY financial numbers.\n"
            "2. Put the most important financial performance takeaway first (2-3 simple sentences).\n"
            "3. Explain ONLY the verified deterministic metrics and documentary evidence below using short sentences and everyday language.\n"
            "4. Whenever mentioning a financial ratio or term (e.g., operating margin, ROE, debt-to-equity, free cash flow, CAR, or NPA), briefly explain what it tells the reader.\n"
            "5. Clearly separate verified filing figures from general AI observations, and explicitly state when figures or details are unavailable.\n"
            f"6. Whenever referencing documentary evidence, include inline [Citation: <chunk_id>] from permitted IDs: {permitted_ids}.\n"
            "7. Organize cleanly with short headings (`### Key takeaway`, `### Strengths & performance`, `### Concerns & risks`, `### Missing data notes`).\n\n"
            f"VERIFIED METRIC SUMMARIES:\n"
            f"- {growth.heading}: {growth.deterministic_summary}\n"
            f"- {profitability.heading}: {profitability.deterministic_summary}\n"
            f"- {liquidity.heading}: {liquidity.deterministic_summary}\n"
            f"- {cash_flow.heading}: {cash_flow.deterministic_summary}\n"
            f"- Missing Data Notes: {'; '.join(missing_warnings[:5]) if missing_warnings else 'None'}\n\n"
            f"DOCUMENTARY EVIDENCE:\n"
            + ("\n\n".join(evidence_blocks) if evidence_blocks else "No annual report PDF passages retrieved.")
        )

        model_name = getattr(self.generator, "model_name", "gemini-3.5-flash")
        api_key = getattr(self.generator, "api_key", None)
        if hasattr(self.generator, "generate_text"):
            ai_text, used_model, _err_cat, err_msg = self.generator.generate_text(
                prompt,
                temperature=0.0,
                use_fallbacks=True,
            )
            model_name = used_model
            if err_msg:
                return (None, False, model_name, [], err_msg)
        else:
            from src.generation.generator import classify_gemini_error, _error_tag_for_category

            try:
                resp = self.generator.client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                ai_text = (resp.text or "").strip()
            except Exception as exc:
                sanitized = sanitize_error_message(str(exc), api_key)
                tag = _error_tag_for_category(classify_gemini_error(exc))
                return (
                    None,
                    False,
                    model_name,
                    [],
                    f"[{tag}] {sanitized}",
                )

        chunk_map = {e.chunk_id: e for e in evidence}
        citations: List[CompanyAnswerCitation] = []
        seen = set()
        for m in _CITATION_TAG_RE.finditer(ai_text):
            cid = m.group(1).strip()
            if cid in seen:
                continue
            seen.add(cid)
            if cid in chunk_map:
                ch = chunk_map[cid]
                citations.append(
                    CompanyAnswerCitation(
                        chunk_id=cid,
                        doc_id=ch.doc_id,
                        symbol=ch.symbol,
                        title=ch.title,
                        fiscal_year=ch.fiscal_year,
                        section_path=ch.section_path,
                        page_start=ch.page_start,
                        page_end=ch.page_end,
                        source_name=ch.source_name,
                        is_valid=True,
                    )
                )
            else:
                citations.append(
                    CompanyAnswerCitation(
                        chunk_id=cid,
                        doc_id="",
                        symbol="",
                        title="",
                        fiscal_year="",
                        section_path="",
                        page_start=0,
                        page_end=0,
                        source_name="",
                        is_valid=False,
                    )
                )

        return ai_text, True, model_name, citations, None

    def build_report(
        self,
        symbol: str,
        *,
        statement_type: str = "consolidated",
        start_year: Optional[str] = None,
        end_year: Optional[str] = None,
        focus_question: Optional[str] = None,
        top_k_evidence: int = 6,
        include_ai_summary: bool = True,
    ) -> CompanyIntelligenceReport:
        """Build a source-backed Deep Company Analysis report for a listed company."""
        norm_symbol = normalize_company_symbol(symbol)
        profile = self.db.get_company(norm_symbol)
        if profile is None:
            raise LookupError(f"Company '{norm_symbol}' was not found in the company registry.")

        raw_statements = self.db.get_financial_statements(
            norm_symbol,
            statement_type=statement_type,
            limit_years=15,
        )
        filtered_statements, range_label = filter_statements_by_year_range(
            raw_statements,
            start_year=start_year,
            end_year=end_year,
        )
        # Keep most recent 5 years when no explicit range was requested
        if start_year is None and end_year is None and len(filtered_statements) > 5:
            filtered_statements = filtered_statements[-5:]

        trends = analyze_financials(filtered_statements)
        announcements = self.db.get_announcements(norm_symbol, limit=15)
        documents = self.db.get_documents(norm_symbol)
        evidence = self._collect_company_evidence(norm_symbol, focus_question, top_k_evidence)

        (
            growth,
            profitability,
            liquidity,
            cash_flow,
            commentary,
            missing_warnings,
        ) = self._build_deterministic_sections(filtered_statements, trends, evidence)

        source_limitations: List[str] = [
            "Calculated from the company's reported financial figures. Reported facts and AI explanations are always kept separate.",
            "Information not found in the reviewed reports has not been estimated.",
        ]
        if self.rag is not None and not self.rag.dense_available and self.rag.last_dense_error:
            source_limitations.append(
                "Annual report search used keyword matching because semantic search weights were unavailable."
            )

        ai_summary: Optional[str] = None
        ai_available = False
        ai_model: Optional[str] = None
        citations: List[CompanyAnswerCitation] = []
        ai_err: Optional[str] = None

        if include_ai_summary:
            ai_summary, ai_available, ai_model, citations, ai_err = self._synthesize_ai_summary(
                company_name=profile.name,
                symbol=norm_symbol,
                growth=growth,
                profitability=profitability,
                liquidity=liquidity,
                cash_flow=cash_flow,
                evidence=evidence,
                missing_warnings=missing_warnings,
            )

        provenance_refs = [f"Company Profile: {profile.source_name} ({profile.document_reference})"]
        provenance_refs.extend(trends.data_provenance_notes)
        for ev in evidence:
            provenance_refs.append(
                f"Document Chunk {ev.chunk_id}: {ev.title} ({ev.fiscal_year}, p.{ev.page_start}) — {ev.source_name}"
            )

        citations_verified = bool(citations) and all(c.is_valid for c in citations)

        return CompanyIntelligenceReport(
            symbol=norm_symbol,
            company_name=profile.name,
            profile=profile,
            statement_type=statement_type,
            fiscal_years_requested=range_label,
            fiscal_years_analyzed=trends.years_covered,
            verified_financial_facts=filtered_statements,
            announcements=announcements,
            available_documents=documents,
            calculated_metrics=trends,
            growth_analysis=growth,
            profitability_analysis=profitability,
            liquidity_and_leverage_analysis=liquidity,
            cash_flow_analysis=cash_flow,
            risk_and_commentary_analysis=commentary,
            ai_generated_summary=ai_summary,
            ai_available=ai_available,
            ai_model_name=ai_model,
            retrieved_evidence=evidence,
            citations=citations,
            citations_verified=citations_verified,
            missing_data_warnings=missing_warnings,
            source_limitations=source_limitations,
            provenance_references=provenance_refs,
            error=ai_err if not ai_available and ai_err else None,
        )
