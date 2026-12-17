"""Extended verified financial statements and official announcements for the remaining 26 listed companies.

All figures are extracted verbatim from each company's official Annual Report PDF stored under
``data/company/raw_pdfs/``. Reported currency units (INR_CRORE, INR_MILLION, INR_THOUSAND, INR_LAKH)
are preserved in ``original_unit`` and normalized deterministically to INR Crore via ``validation.py``.
Missing or undisclosed metrics are left ``None`` rather than estimated.
"""

from __future__ import annotations

from typing import List, Tuple

from src.company.models import CompanyAnnouncement, FinancialStatementRecord


def get_extended_banking_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified Banking & Finance records as ``(record, is_banking_entity)`` tuples."""
    return [
        # --- ICICI BANK (ICICIBANK_FY2025_AR.pdf; INR '000s normalized /10,000 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="ICICIBANK",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=743057184.0,
                net_profit=408882694.0,
                total_assets=18715145766.0,
                total_equity=2369940036.0,
                total_deposits=14128249513.0,
                total_advances=11844063894.0,
                net_npa_pct=0.42,
                capital_adequacy_ratio_pct=16.33,
                source_page=215,
                notes=(
                    "Standalone Balance Sheet (p. 215), P&L (p. 216), and Basel III CRAR (p. 241) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,428,909,420) minus Interest expended (685,852,236). "
                    "Total equity = Capital (14,046,790) + Reserves & surplus (2,355,893,246); excludes ESOP outstanding (14,053,180). "
                    "Net NPA ratio (0.42%) to net customer assets per MD&A (p. 199); Gross NPA amount INR 279.62B disclosed."
                ),
                source_name="ICICI Bank Integrated Annual Report 2024-25 (ICICIBANK_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 215-216, 241",
                source_url="https://www.icicibank.com/about-us/annual",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="ICICIBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=811644376.0,
                net_profit=472269927.0,
                total_assets=21182399687.0,
                total_equity=2900064571.0,
                total_deposits=16103480210.0,
                total_advances=13417661608.0,
                net_npa_pct=0.39,
                capital_adequacy_ratio_pct=16.55,
                source_page=215,
                notes=(
                    "Standalone Balance Sheet (p. 215), P&L (p. 216), and Basel III CRAR (p. 241; Tier-1 15.94%, Total 16.55%) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,632,637,814) minus Interest expended (820,993,438). "
                    "Total equity = Capital (14,245,974) + Reserves & surplus (2,885,818,597); excludes ESOP outstanding (20,698,433). "
                    "Net NPA ratio (0.39%) to net customer assets per MD&A (p. 199); Gross NPA amount INR 241.66B disclosed."
                ),
                source_name="ICICI Bank Integrated Annual Report 2024-25 (ICICIBANK_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 215-216, 241",
                source_url="https://www.icicibank.com/about-us/annual",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="ICICIBANK",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=854077625.0,
                net_profit=442563735.0,
                total_assets=23640630275.0,
                total_equity=2547385166.0,
                total_deposits=14435799524.0,
                total_advances=12607762029.0,
                source_page=333,
                notes=(
                    "Consolidated Balance Sheet (p. 333) & P&L (p. 334) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,595,159,252) minus Interest expended (741,081,627). "
                    "Net profit reflects consolidated profit attributable to Group; Total equity = Capital + Reserves excluding Minority Interest."
                ),
                source_name="ICICI Bank Integrated Annual Report 2024-25 (ICICIBANK_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 333-334",
                source_url="https://www.icicibank.com/about-us/annual",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="ICICIBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=973038112.0,
                net_profit=510291955.0,
                total_assets=26422414134.0,
                total_equity=3118360628.0,
                total_deposits=16416374040.0,
                total_advances=14206637124.0,
                source_page=333,
                notes=(
                    "Consolidated Balance Sheet (p. 333) & P&L (p. 334) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,863,314,641) minus Interest expended (890,276,529). "
                    "Net profit reflects consolidated profit attributable to Group; Total equity = Capital + Reserves excluding Minority Interest."
                ),
                source_name="ICICI Bank Integrated Annual Report 2024-25 (ICICIBANK_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 333-334",
                source_url="https://www.icicibank.com/about-us/annual",
            ),
            True,
        ),
        # --- STATE BANK OF INDIA (SBIN_FY2025_AR.pdf; reported in '000s omitted, converted cleanly to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="SBIN",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_CRORE",
                original_unit="INR_THOUSAND",
                net_interest_income=159875.83,
                net_profit=61076.62,
                total_assets=6179693.95,
                total_equity=377246.53,
                total_deposits=4916076.77,
                total_advances=3703970.85,
                gross_npa_pct=2.24,
                net_npa_pct=0.57,
                capital_adequacy_ratio_pct=14.28,
                source_page=169,
                notes=(
                    "Standalone Balance Sheet (p. 169), P&L (p. 178), Basel III CRAR (p. 193), and Asset Quality Ratios (p. 211). "
                    "Reported with '000s omitted in Indian grouping (converted /10,000 to INR Crore). "
                    "NII = Interest earned (4,15,130.66) minus Interest expended (2,55,254.83). Total equity = Capital + Reserves & Surplus."
                ),
                source_name="State Bank of India Annual Report 2024-25 (SBIN_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 169, 178, 193, 211",
                source_url="https://www.bseindia.com/",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="SBIN",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_CRORE",
                original_unit="INR_THOUSAND",
                net_interest_income=166965.13,
                net_profit=70900.63,
                total_assets=6676053.27,
                total_equity=441162.12,
                total_deposits=5382189.53,
                total_advances=4163312.10,
                gross_npa_pct=1.82,
                net_npa_pct=0.47,
                capital_adequacy_ratio_pct=14.25,
                source_page=169,
                notes=(
                    "Standalone Balance Sheet (p. 169), P&L (p. 178), Basel III CRAR (p. 193; CET1 10.81%, Tier-1 12.11%, Total 14.25%), and Asset Quality Ratios (p. 211). "
                    "NII = Interest earned (4,62,489.35) minus Interest expended (2,95,524.23). Total equity = Capital + Reserves & Surplus."
                ),
                source_name="State Bank of India Annual Report 2024-25 (SBIN_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 169, 178, 193, 211",
                source_url="https://www.bseindia.com/",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="SBIN",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_CRORE",
                original_unit="INR_THOUSAND",
                net_interest_income=179452.46,
                net_profit=67084.67,
                total_assets=6733778.80,
                total_equity=414939.17,
                total_deposits=4966537.49,
                total_advances=3784272.67,
                source_page=259,
                notes=(
                    "Consolidated Balance Sheet (p. 259) & P&L (p. 268) converted from '000s omitted to INR Crore. "
                    "NII = Interest earned (4,39,188.51) minus Interest expended (2,59,736.05). Net profit reflects Net Profit for the Group; Equity excludes Minority Interest."
                ),
                source_name="State Bank of India Annual Report 2024-25 (SBIN_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 259, 268",
                source_url="https://www.bseindia.com/",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="SBIN",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_CRORE",
                original_unit="INR_THOUSAND",
                net_interest_income=189994.45,
                net_profit=77561.34,
                total_assets=7314185.34,
                total_equity=487036.76,
                total_deposits=5439898.02,
                total_advances=4250830.74,
                source_page=259,
                notes=(
                    "Consolidated Balance Sheet (p. 259) & P&L (p. 268) converted from '000s omitted to INR Crore. "
                    "NII = Interest earned (4,90,937.79) minus Interest expended (3,00,943.34). Net profit reflects Net Profit for the Group; Equity excludes Minority Interest."
                ),
                source_name="State Bank of India Annual Report 2024-25 (SBIN_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 259, 268",
                source_url="https://www.bseindia.com/",
            ),
            True,
        ),
        # --- AXIS BANK (AXISBANK_FY2025_AR.pdf; Standalone INR '000s, Consolidated INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="AXISBANK",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=498944868.0,
                net_profit=248614332.0,
                total_assets=14772086006.0,
                total_equity=1502349990.0,
                total_deposits=10686413920.0,
                total_advances=9650683843.0,
                gross_npa_pct=1.43,
                net_npa_pct=0.31,
                capital_adequacy_ratio_pct=16.63,
                source_page=332,
                notes=(
                    "Standalone BS (p. 332), P&L (p. 333), NPA ratios (p. 240), and Basel III CRAR (p. 243) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,093,686,327) minus Interest expended (594,741,459). Total equity = Capital + Reserves excluding ESOP outstanding (8,265,768)."
                ),
                source_name="Axis Bank Integrated Annual Report 2024-25 (AXISBANK_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 240, 243, 332-333",
                source_url="https://www.axisbank.com/shareholders-corner/shareholder-information/annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="AXISBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=543478189.0,
                net_profit=263734819.0,
                total_assets=16099298793.0,
                total_equity=1786169453.0,
                total_deposits=11729520224.0,
                total_advances=10408113203.0,
                gross_npa_pct=1.28,
                net_npa_pct=0.33,
                capital_adequacy_ratio_pct=17.07,
                source_page=332,
                notes=(
                    "Standalone BS (p. 332), P&L (p. 333), NPA ratios (p. 240), and Basel III CRAR (p. 243; Tier-1 15.07%, Total 17.07%) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest earned (1,226,770,401) minus Interest expended (683,292,212). Total equity = Capital + Reserves excluding ESOP outstanding (11,081,826)."
                ),
                source_name="Axis Bank Integrated Annual Report 2024-25 (AXISBANK_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 240, 243, 332-333",
                source_url="https://www.axisbank.com/shareholders-corner/shareholder-information/annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="AXISBANK",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=51368.31,
                net_profit=26386.20,
                total_assets=1518238.53,
                total_equity=156129.03,
                total_deposits=1067102.40,
                total_advances=999333.48,
                source_page=442,
                notes=(
                    "Consolidated BS (p. 442) & P&L (p. 443) reported in INR Crore. "
                    "NII = Interest Earned (112,759.05) minus Interest Expended (61,390.74). Net profit attributable to Group; Equity excludes Minority Interest."
                ),
                source_name="Axis Bank Integrated Annual Report 2024-25 (AXISBANK_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 442-443",
                source_url="https://www.axisbank.com/shareholders-corner/shareholder-information/annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="AXISBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=56337.78,
                net_profit=28055.11,
                total_assets=1656962.61,
                total_equity=186052.83,
                total_deposits=1170920.89,
                total_advances=1081229.47,
                source_page=442,
                notes=(
                    "Consolidated BS (p. 442) & P&L (p. 443) reported in INR Crore. "
                    "NII = Interest Earned (127,374.09) minus Interest Expended (71,036.31). Net profit attributable to Group; Equity excludes Minority Interest."
                ),
                source_name="Axis Bank Integrated Annual Report 2024-25 (AXISBANK_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 442-443",
                source_url="https://www.axisbank.com/shareholders-corner/shareholder-information/annual-reports",
            ),
            True,
        ),
        # --- KOTAK MAHINDRA BANK (KOTAKBANK_FY2026_AR.pdf; audited FY2025 & FY2026 in INR '000s) ---
        (
            FinancialStatementRecord(
                symbol="KOTAKBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=283417775.0,
                net_profit=164500785.0,
                total_assets=6936241783.0,
                total_equity=1171456165.0,
                total_deposits=4990551352.0,
                total_advances=4269092008.0,
                gross_npa_pct=1.42,
                net_npa_pct=0.31,
                capital_adequacy_ratio_pct=22.25,
                source_page=129,
                notes=(
                    "Standalone BS (p. 129), P&L (p. 130), and Standalone Ratios (p. 278) from FY2025-26 AR in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest Earned (529,197,287) minus Interest Expended (245,779,512). PAT includes one-time ZKGI divestment gain; Total equity = Capital + Reserves."
                ),
                source_name="Kotak Mahindra Bank Integrated Annual Report 2025-26 (KOTAKBANK_FY2026_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY25) — PDF pp. 129-130, 278",
                source_url="https://www.kotak.com/en/investor-relations/financial-results/annual-reports.html",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="KOTAKBANK",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="standalone",
                accounting_standard="Indian GAAP (Banking Regulation Act)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=300100805.0,
                net_profit=140077037.0,
                total_assets=7830027612.0,
                total_equity=1351985856.0,
                total_deposits=5724561273.0,
                total_advances=4960091592.0,
                gross_npa_pct=1.20,
                net_npa_pct=0.25,
                capital_adequacy_ratio_pct=22.40,
                source_page=129,
                notes=(
                    "Standalone BS (p. 129), P&L (p. 130), and Standalone Ratios (p. 278; CET1 21.34%, CAR 22.40%) from FY2025-26 AR in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest Earned (555,639,769) minus Interest Expended (255,538,964). Total equity = Capital + Reserves excluding ESOP grants outstanding."
                ),
                source_name="Kotak Mahindra Bank Integrated Annual Report 2025-26 (KOTAKBANK_FY2026_AR.pdf)",
                document_reference="Standalone Financial Statements (FY26) — PDF pp. 129-130, 278",
                source_url="https://www.kotak.com/en/investor-relations/financial-results/annual-reports.html",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="KOTAKBANK",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=373979125.0,
                net_profit=221259890.0,
                total_assets=8797743370.0,
                total_equity=1573950821.0,
                total_deposits=4947074752.0,
                total_advances=4861655200.0,
                gross_npa_pct=1.45,
                net_npa_pct=0.36,
                capital_adequacy_ratio_pct=23.31,
                source_page=61,
                notes=(
                    "Consolidated BS (p. 61), P&L (p. 62), and Consolidated Highlights (p. 276) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest Earned (656,688,252) minus Interest Expended (282,709,127). Net profit attributable to Group."
                ),
                source_name="Kotak Mahindra Bank Integrated Annual Report 2025-26 (KOTAKBANK_FY2026_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY25) — PDF pp. 61-62, 276",
                source_url="https://www.kotak.com/en/investor-relations/financial-results/annual-reports.html",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="KOTAKBANK",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="consolidated",
                accounting_standard="Indian GAAP (Consolidated Banking)",
                currency_unit="INR_THOUSAND",
                original_unit="INR_THOUSAND",
                net_interest_income=401612333.0,
                net_profit=192878925.0,
                total_assets=10033527910.0,
                total_equity=1811127494.0,
                total_deposits=5669403265.0,
                total_advances=5657678786.0,
                gross_npa_pct=1.23,
                net_npa_pct=0.31,
                capital_adequacy_ratio_pct=22.97,
                source_page=61,
                notes=(
                    "Consolidated BS (p. 61), P&L (p. 62), and Consolidated Highlights (p. 276) in INR '000s normalized /10,000 to INR Crore. "
                    "NII = Interest Earned (697,812,121) minus Interest Expended (296,199,788). Net profit attributable to Group."
                ),
                source_name="Kotak Mahindra Bank Integrated Annual Report 2025-26 (KOTAKBANK_FY2026_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY26) — PDF pp. 61-62, 276",
                source_url="https://www.kotak.com/en/investor-relations/financial-results/annual-reports.html",
            ),
            True,
        ),
        # --- BAJAJ FINANCE (BAJFINANCE_BFL_AR_0/1/2.pdf; NBFC Ind AS in INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="BAJFINANCE",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS (NBFC)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=29581.91,
                net_profit=14451.17,
                total_assets=375741.62,
                total_equity=76695.35,
                total_deposits=60150.92,
                total_advances=326293.32,
                gross_npa_pct=0.85,
                net_npa_pct=0.37,
                source_page=13,
                notes=(
                    "Consolidated BS (AR_2 pp. 13-14), P&L (AR_2 pp. 15-16), and Key Ratios (AR_1 p. 17). "
                    "NII = Interest income (48,306.60) minus Finance costs (18,724.69); total Revenue from operations INR 54,973.89 Cr."
                ),
                source_name="Bajaj Finance Limited 38th Annual Report 2024-25 (BAJFINANCE_BFL_AR_2.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — AR_2 PDF pp. 13-16, AR_1 p. 17",
                source_url="https://www.bajajfinserv.in/investor-relations-annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJFINANCE",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS (NBFC)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=36392.76,
                net_profit=16637.82,
                total_assets=466126.83,
                total_equity=96692.87,
                total_deposits=71403.13,
                total_advances=407844.14,
                gross_npa_pct=0.96,
                net_npa_pct=0.44,
                source_page=13,
                notes=(
                    "Consolidated BS (AR_2 pp. 13-14), P&L (AR_2 pp. 15-16), and Key Ratios (AR_1 p. 17). "
                    "NII = Interest income (61,163.55) minus Finance costs (24,770.79); PAT attributable to Owners INR 16,637.82 Cr (total PAT INR 16,779.48 Cr); Owners equity INR 96,692.87 Cr."
                ),
                source_name="Bajaj Finance Limited 38th Annual Report 2024-25 (BAJFINANCE_BFL_AR_2.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — AR_2 PDF pp. 13-16, AR_1 p. 17",
                source_url="https://www.bajajfinserv.in/investor-relations-annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJFINANCE",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS (NBFC)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=26939.32,
                net_profit=12644.11,
                total_assets=296614.45,
                total_equity=72010.53,
                total_deposits=59966.66,
                total_advances=243334.43,
                capital_adequacy_ratio_pct=22.52,
                source_page=15,
                notes=(
                    "Standalone BS (AR_0 pp. 15-16), P&L (AR_0 p. 17), and Standalone CRAR (AR_1 p. 17). "
                    "NII = Interest income (40,782.76) minus Finance costs (13,843.44)."
                ),
                source_name="Bajaj Finance Limited 38th Annual Report 2024-25 (BAJFINANCE_BFL_AR_0.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — AR_0 PDF pp. 15-17, AR_1 p. 17",
                source_url="https://www.bajajfinserv.in/investor-relations-annual-reports",
            ),
            True,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJFINANCE",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS (NBFC)",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                net_interest_income=33111.22,
                net_profit=16661.50,
                total_assets=367869.56,
                total_equity=87995.71,
                total_deposits=71365.52,
                total_advances=304359.16,
                capital_adequacy_ratio_pct=21.93,
                source_page=15,
                notes=(
                    "Standalone BS (AR_0 pp. 15-16), P&L (AR_0 p. 17), and Standalone CRAR (AR_1 p. 17; Tier-I 21.09%, Total 21.93%). "
                    "NII = Interest income (51,548.57) minus Finance costs (18,437.35)."
                ),
                source_name="Bajaj Finance Limited 38th Annual Report 2024-25 (BAJFINANCE_BFL_AR_0.pdf)",
                document_reference="Standalone Financial Statements (FY25) — AR_0 PDF pp. 15-17, AR_1 p. 17",
                source_url="https://www.bajajfinserv.in/investor-relations-annual-reports",
            ),
            True,
        ),
    ]


def get_extended_banking_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="ICICIBANK-2025-04-19-FY25-RESULTS",
            symbol="ICICIBANK",
            announced_date="2025-04-19",
            category="Annual Report & Financial Results",
            title="Audited Standalone & Consolidated Financial Results for FY2024-25",
            summary=(
                "ICICI Bank reported FY25 Standalone NII of INR 81,164.44 crore, Standalone PAT of INR 47,226.99 crore "
                "(Consolidated Group PAT INR 51,029.20 crore), Net NPA ratio of 0.39%, and Basel III Total CAR of 16.55%."
            ),
            fiscal_year="FY2025",
            source_name="ICICI Bank Integrated Annual Report 2024-25",
            document_reference="Audited Standalone & Consolidated Financial Statements — April 19, 2025",
            source_url="https://www.icicibank.com/about-us/annual",
        ),
        CompanyAnnouncement(
            announcement_id="SBIN-2025-05-03-FY25-RESULTS",
            symbol="SBIN",
            announced_date="2025-05-03",
            category="Annual Report & Financial Results",
            title="Audited Standalone & Consolidated Financial Results for FY2024-25",
            summary=(
                "State Bank of India reported FY25 Standalone NII of INR 1,66,965.13 crore, Standalone PAT of INR 70,900.63 crore "
                "(Consolidated Group PAT INR 77,561.34 crore), Gross NPA of 1.82%, Net NPA of 0.47%, and Basel III CRAR of 14.25%."
            ),
            fiscal_year="FY2025",
            source_name="State Bank of India Annual Report 2024-25",
            document_reference="Audited Standalone & Consolidated Financial Statements — May 3, 2025",
            source_url="https://www.bseindia.com/",
        ),
        CompanyAnnouncement(
            announcement_id="AXISBANK-2025-04-24-FY25-RESULTS",
            symbol="AXISBANK",
            announced_date="2025-04-24",
            category="Annual Report & Financial Results",
            title="Audited Standalone & Consolidated Financial Results for FY2024-25",
            summary=(
                "Axis Bank reported FY25 Standalone NII of INR 54,347.82 crore, Standalone PAT of INR 26,373.48 crore "
                "(Consolidated Group PAT INR 28,055.11 crore), Gross NPA of 1.28%, Net NPA of 0.33%, and Basel III CAR of 17.07%."
            ),
            fiscal_year="FY2025",
            source_name="Axis Bank Integrated Annual Report 2024-25",
            document_reference="Audited Standalone & Consolidated Financial Statements — April 24, 2025",
            source_url="https://www.axisbank.com/shareholders-corner/shareholder-information/annual-reports",
        ),
        CompanyAnnouncement(
            announcement_id="KOTAKBANK-2026-05-02-FY26-RESULTS",
            symbol="KOTAKBANK",
            announced_date="2026-05-02",
            category="Annual Report & Financial Results",
            title="Audited Standalone & Consolidated Financial Results for FY2025-26",
            summary=(
                "Kotak Mahindra Bank reported FY26 Standalone NII of INR 30,010.08 crore, Standalone PAT of INR 14,007.70 crore "
                "(Consolidated Group PAT INR 19,287.89 crore), Standalone Gross NPA of 1.20%, Net NPA of 0.25%, and CAR of 22.40%."
            ),
            fiscal_year="FY2026",
            source_name="Kotak Mahindra Bank Integrated Annual Report 2025-26",
            document_reference="Audited Standalone & Consolidated Financial Statements — May 2, 2026",
            source_url="https://www.kotak.com/en/investor-relations/financial-results/annual-reports.html",
        ),
        CompanyAnnouncement(
            announcement_id="BAJFINANCE-2025-04-29-FY25-RESULTS",
            symbol="BAJFINANCE",
            announced_date="2025-04-29",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Bajaj Finance reported FY25 Consolidated Revenue from Operations of INR 69,683.51 crore, NII of INR 36,392.76 crore, "
                "Consolidated PAT (Owners) of INR 16,637.82 crore, Gross NPA of 0.96%, Net NPA of 0.44%, and Standalone CRAR of 21.93%."
            ),
            fiscal_year="FY2025",
            source_name="Bajaj Finance Limited 38th Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 29, 2025",
            source_url="https://www.bajajfinserv.in/investor-relations-annual-reports",
        ),
    ]


def get_extended_it_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified IT sector records (TCS, WIPRO, HCLTECH, TECHM)."""
    return [
        # --- TCS (TCS_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="TCS",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=240893.0,
                operating_profit=59311.0,
                finance_cost=778.0,
                profit_before_tax=61997.0,
                net_profit=46099.0,
                total_assets=146449.0,
                total_equity=91319.0,
                current_assets=112984.0,
                current_liabilities=46104.0,
                non_current_liabilities=9026.0,
                total_debt=8021.0,
                operating_cash_flow=44338.0,
                capex=2202.0,
                source_page=91,
                notes=(
                    "Consolidated BS & P&L (p. 91) and CF (p. 93) in INR Crore. "
                    "operating_profit derived before exceptional item (INR 958 Cr) and Other Income: 62,955 + 778 - 4,422 = 59,311. "
                    "Net profit attributable to shareholders INR 45,908 Cr (total INR 46,099 Cr); Total equity includes NCI (INR 830 Cr). "
                    "total_debt reflects Ind AS 116 lease liabilities (6,516 + 1,505)."
                ),
                source_name="Tata Consultancy Services Integrated Annual Report 2024-25 (TCS_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 91-93",
                source_url="https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TCS",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=255324.0,
                operating_profit=62165.0,
                finance_cost=796.0,
                profit_before_tax=65331.0,
                net_profit=48797.0,
                total_assets=159629.0,
                total_equity=95771.0,
                current_assets=123011.0,
                current_liabilities=53001.0,
                non_current_liabilities=10857.0,
                total_debt=9392.0,
                operating_cash_flow=48908.0,
                capex=2917.0,
                source_page=91,
                notes=(
                    "Consolidated BS & P&L (p. 91) and CF (p. 93) in INR Crore. "
                    "operating_profit = 65,331 + 796 - 3,962 = 62,165. "
                    "Net profit attributable to shareholders INR 48,553 Cr (total INR 48,797 Cr); Total equity includes NCI (INR 1,015 Cr). "
                    "total_debt reflects Ind AS 116 lease liabilities (7,838 + 1,554)."
                ),
                source_name="Tata Consultancy Services Integrated Annual Report 2024-25 (TCS_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 91-93",
                source_url="https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TCS",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=202359.0,
                operating_profit=51960.0,
                finance_cost=673.0,
                profit_before_tax=57602.0,
                net_profit=43559.0,
                total_assets=121148.0,
                total_equity=72120.0,
                current_assets=94918.0,
                current_liabilities=43061.0,
                non_current_liabilities=5967.0,
                total_debt=6145.0,
                operating_cash_flow=39142.0,
                capex=1720.0,
                source_page=127,
                notes=(
                    "Standalone BS & P&L (p. 127) and CF (p. 129) in INR Crore. "
                    "operating_profit before exceptional item (INR 958 Cr) & Other Income: 58,560 + 673 - 7,273 = 51,960. "
                    "total_debt reflects Ind AS 116 lease liabilities (5,128 + 1,017)."
                ),
                source_name="Tata Consultancy Services Integrated Annual Report 2024-25 (TCS_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 127-129",
                source_url="https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TCS",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=214853.0,
                operating_profit=53709.0,
                finance_cost=703.0,
                profit_before_tax=62648.0,
                net_profit=48057.0,
                total_assets=132788.0,
                total_equity=75617.0,
                current_assets=103163.0,
                current_liabilities=49182.0,
                non_current_liabilities=7989.0,
                total_debt=7577.0,
                operating_cash_flow=40816.0,
                capex=2388.0,
                source_page=127,
                notes=(
                    "Standalone BS & P&L (p. 127) and CF (p. 129) in INR Crore. "
                    "operating_profit = 62,648 + 703 - 9,642 = 53,709. "
                    "total_debt reflects Ind AS 116 lease liabilities (6,486 + 1,091)."
                ),
                source_name="Tata Consultancy Services Integrated Annual Report 2024-25 (TCS_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 127-129",
                source_url="https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
            ),
            False,
        ),
        # --- WIPRO (WIPRO_FY2025_IAR.pdf, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="WIPRO",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=897603.0,
                operating_profit=133454.0,
                finance_cost=12552.0,
                profit_before_tax=147210.0,
                net_profit=111121.0,
                total_assets=1147906.0,
                total_equity=746670.0,
                current_assets=650662.0,
                current_liabilities=252458.0,
                non_current_liabilities=148778.0,
                total_debt=164649.0,
                operating_cash_flow=176216.0,
                capex=10510.0,
                source_page=270,
                notes=(
                    "Consolidated BS (pp. 270-271), P&L (p. 272), CF (p. 276) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 147,210 + 12,552 - 26,308 = 133,454 (Per P&L Total Other Income 26,308M). "
                    "PAT attributable to equity holders INR 110,452M (total PAT INR 111,121M); total_debt = borrowings (62,300+79,166) + leases (13,962+9,221)."
                ),
                source_name="Wipro Limited Integrated Annual Report 2024-25 (WIPRO_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 270-276",
                source_url="https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="WIPRO",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=890884.0,
                operating_profit=150887.0,
                finance_cost=14770.0,
                profit_before_tax=174957.0,
                net_profit=132180.0,
                total_assets=1281852.0,
                total_equity=825779.0,
                current_assets=777775.0,
                current_liabilities=286253.0,
                non_current_liabilities=169820.0,
                total_debt=192035.0,
                operating_cash_flow=169426.0,
                capex=14737.0,
                source_page=270,
                notes=(
                    "Consolidated BS (pp. 270-271), P&L (p. 272), CF (p. 276) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 174,957 + 14,770 - 38,840 = 150,887. "
                    "PAT attributable to equity holders INR 131,354M (total PAT INR 132,180M); total_debt = borrowings (63,954+97,863) + leases (22,193+8,025)."
                ),
                source_name="Wipro Limited Integrated Annual Report 2024-25 (WIPRO_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 270-276",
                source_url="https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="WIPRO",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=667924.0,
                operating_profit=101914.0,
                finance_cost=8197.0,
                profit_before_tax=124175.0,
                net_profit=91186.0,
                total_assets=816486.0,
                total_equity=577819.0,
                current_assets=505638.0,
                current_liabilities=184454.0,
                non_current_liabilities=54213.0,
                total_debt=50995.0,
                operating_cash_flow=142159.0,
                capex=7508.0,
                source_page=172,
                notes=(
                    "Standalone BS (pp. 172-173), P&L (p. 174), CF (p. 178) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 124,175 + 8,197 - 30,458 = 101,914. "
                    "total_debt = current borrowings (41,750) + leases (5,651+3,594)."
                ),
                source_name="Wipro Limited Integrated Annual Report 2024-25 (WIPRO_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 172-178",
                source_url="https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="WIPRO",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=672928.0,
                operating_profit=115517.0,
                finance_cost=9813.0,
                profit_before_tax=144302.0,
                net_profit=107924.0,
                total_assets=920401.0,
                total_equity=629011.0,
                current_assets=602252.0,
                current_liabilities=224897.0,
                non_current_liabilities=66493.0,
                total_debt=74856.0,
                operating_cash_flow=131547.0,
                capex=10539.0,
                source_page=172,
                notes=(
                    "Standalone BS (pp. 172-173), P&L (p. 174), CF (p. 178) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 144,302 + 9,813 - 38,598 = 115,517. "
                    "total_debt = current borrowings (60,500) + leases (10,888+3,468)."
                ),
                source_name="Wipro Limited Integrated Annual Report 2024-25 (WIPRO_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 172-178",
                source_url="https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        # --- HCLTECH (HCLTECH_FY2025_AR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="HCLTECH",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=109913.0,
                operating_profit=20025.0,
                finance_cost=553.0,
                profit_before_tax=20967.0,
                net_profit=15710.0,
                total_assets=99777.0,
                total_equity=68271.0,
                current_assets=59331.0,
                current_liabilities=22726.0,
                non_current_liabilities=8780.0,
                total_debt=5756.0,
                operating_cash_flow=22448.0,
                capex=1048.0,
                source_page=335,
                notes=(
                    "Consolidated BS (pp. 335-336), P&L (pp. 337-338), CF (p. 341) in INR Crore. "
                    "operating_profit = 20,967 + 553 - 1,495 = 20,025. Owners PAT INR 15,702 Cr (total PAT INR 15,710 Cr); Equity attributable to owners INR 68,263 Cr. "
                    "total_debt = borrowings (2,223+104) + leases (2,339+1,090)."
                ),
                source_name="HCL Technologies Limited Annual Report 2024-25 (HCLTECH_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 335-341",
                source_url="https://www.hcltech.com/sites/default/files/document/open/annual-report/2025-08/Annual-Report-2024-25_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HCLTECH",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=117055.0,
                operating_profit=21420.0,
                finance_cost=644.0,
                profit_before_tax=23261.0,
                net_profit=17399.0,
                total_assets=105544.0,
                total_equity=69673.0,
                current_assets=62109.0,
                current_liabilities=28039.0,
                non_current_liabilities=7832.0,
                total_debt=6276.0,
                operating_cash_flow=22261.0,
                capex=1108.0,
                source_page=335,
                notes=(
                    "Consolidated BS (pp. 335-336), P&L (pp. 337-338), CF (p. 341) in INR Crore. "
                    "operating_profit = 23,261 + 644 - 2,485 = 21,420. Owners PAT INR 17,390 Cr (total PAT INR 17,399 Cr). "
                    "total_debt = borrowings (70+2,221) + leases (2,638+1,347)."
                ),
                source_name="HCL Technologies Limited Annual Report 2024-25 (HCLTECH_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 335-341",
                source_url="https://www.hcltech.com/sites/default/files/document/open/annual-report/2025-08/Annual-Report-2024-25_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HCLTECH",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=48118.0,
                operating_profit=14505.0,
                finance_cost=125.0,
                profit_before_tax=15456.0,
                net_profit=11674.0,
                total_assets=52307.0,
                total_equity=39470.0,
                current_assets=29545.0,
                current_liabilities=10464.0,
                non_current_liabilities=2373.0,
                total_debt=914.0,
                operating_cash_flow=15282.0,
                capex=393.0,
                source_page=261,
                notes=(
                    "Standalone BS (pp. 261-262), P&L (p. 263), CF (p. 266) in INR Crore. "
                    "operating_profit = 15,456 + 125 - 1,076 = 14,505. "
                    "total_debt = borrowings (26+27) + leases (651+210)."
                ),
                source_name="HCL Technologies Limited Annual Report 2024-25 (HCLTECH_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 261-266",
                source_url="https://www.hcltech.com/sites/default/files/document/open/annual-report/2025-08/Annual-Report-2024-25_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HCLTECH",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=51105.0,
                operating_profit=15396.0,
                finance_cost=156.0,
                profit_before_tax=16474.0,
                net_profit=12266.0,
                total_assets=52503.0,
                total_equity=34940.0,
                current_assets=29035.0,
                current_liabilities=14035.0,
                non_current_liabilities=3528.0,
                total_debt=1041.0,
                operating_cash_flow=15991.0,
                capex=461.0,
                source_page=261,
                notes=(
                    "Standalone BS (pp. 261-262), P&L (p. 263), CF (p. 266) in INR Crore. "
                    "operating_profit = 16,474 + 156 - 1,234 = 15,396. "
                    "total_debt = borrowings (11+15) + leases (754+261)."
                ),
                source_name="HCL Technologies Limited Annual Report 2024-25 (HCLTECH_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 261-266",
                source_url="https://www.hcltech.com/sites/default/files/document/open/annual-report/2025-08/Annual-Report-2024-25_0.pdf",
            ),
            False,
        ),
        # --- TECHM (TECHM_FY2026_IAR.pdf, FY2025 & FY2026, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="TECHM",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=529883.0,
                operating_profit=51195.0,
                finance_cost=3217.0,
                profit_before_tax=56532.0,
                net_profit=42530.0,
                total_assets=444945.0,
                total_equity=277917.0,
                current_assets=236792.0,
                current_liabilities=126740.0,
                non_current_liabilities=40288.0,
                total_debt=20252.0,
                operating_cash_flow=57857.0,
                capex=5935.0,
                source_page=554,
                notes=(
                    "Consolidated BS (p. 554), P&L (p. 555), CF (p. 556) from FY2025-26 Integrated Annual Report in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 56,532 + 3,217 - 8,554 = 51,195. Owners PAT INR 42,515M (total INR 42,530M). "
                    "non_current_liabilities includes long-term Suspense Account (Net) INR 12,304M (Note 40B) alongside INR 27,984M reported NCL. "
                    "total_debt = current borrowings (4,714) + leases (11,472+4,066)."
                ),
                source_name="Tech Mahindra Limited Integrated Annual Report 2025-26 (TECHM_FY2026_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY25) — PDF pp. 554-556",
                source_url="https://insights.techmahindra.com/investors/tml-integrated-annual-report-fy-2025-2026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TECHM",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=568154.0,
                operating_profit=71510.0,
                finance_cost=3374.0,
                profit_before_tax=65731.0,
                net_profit=48055.0,
                total_assets=493694.0,
                total_equity=300770.0,
                current_assets=275747.0,
                current_liabilities=144975.0,
                non_current_liabilities=47949.0,
                total_debt=21862.0,
                operating_cash_flow=61720.0,
                capex=6957.0,
                source_page=554,
                notes=(
                    "Consolidated BS (p. 554), P&L (p. 555), CF (p. 556) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before exceptional item (INR 2,724M) & Other Income (INR 319M): 68,455 + 3,374 - 319 = 71,510. "
                    "Owners PAT INR 48,109M (total INR 48,055M). "
                    "non_current_liabilities includes long-term Suspense Account (Net) INR 12,304M (Note 40B) alongside INR 35,645M reported NCL. "
                    "total_debt = current borrowings (696) + leases (15,888+5,278)."
                ),
                source_name="Tech Mahindra Limited Integrated Annual Report 2025-26 (TECHM_FY2026_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY26) — PDF pp. 554-556",
                source_url="https://insights.techmahindra.com/investors/tml-integrated-annual-report-fy-2025-2026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TECHM",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=446172.0,
                operating_profit=34028.0,
                finance_cost=2386.0,
                profit_before_tax=44972.0,
                net_profit=35061.0,
                total_assets=361813.0,
                total_equity=224207.0,
                current_assets=175202.0,
                current_liabilities=105041.0,
                non_current_liabilities=32565.0,
                total_debt=9824.0,
                operating_cash_flow=42931.0,
                capex=3352.0,
                source_page=444,
                notes=(
                    "Standalone BS (p. 444), P&L (p. 445), CF (p. 446) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 44,972 + 2,386 - 13,330 = 34,028. "
                    "non_current_liabilities includes long-term Suspense Account (Net) INR 12,304M (Note 36B) alongside INR 20,261M reported NCL. "
                    "total_debt reflects Ind AS 116 lease liabilities (7,523 + 2,301)."
                ),
                source_name="Tech Mahindra Limited Integrated Annual Report 2025-26 (TECHM_FY2026_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY25) — PDF pp. 444-446",
                source_url="https://insights.techmahindra.com/investors/tml-integrated-annual-report-fy-2025-2026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TECHM",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=489270.0,
                operating_profit=50896.0,
                finance_cost=2615.0,
                profit_before_tax=51635.0,
                net_profit=38592.0,
                total_assets=382991.0,
                total_equity=217223.0,
                current_assets=201707.0,
                current_liabilities=127184.0,
                non_current_liabilities=38584.0,
                total_debt=15052.0,
                operating_cash_flow=45938.0,
                capex=4603.0,
                source_page=444,
                notes=(
                    "Standalone BS (p. 444), P&L (p. 445), CF (p. 446) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before exceptional item (INR 2,452M) & Other Income (INR 5,806M): 54,087 + 2,615 - 5,806 = 50,896. "
                    "non_current_liabilities includes long-term Suspense Account (Net) INR 12,304M (Note 36B) alongside INR 26,280M reported NCL. "
                    "total_debt reflects Ind AS 116 lease liabilities (11,953 + 3,099)."
                ),
                source_name="Tech Mahindra Limited Integrated Annual Report 2025-26 (TECHM_FY2026_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY26) — PDF pp. 444-446",
                source_url="https://insights.techmahindra.com/investors/tml-integrated-annual-report-fy-2025-2026.pdf",
            ),
            False,
        ),
    ]


def get_extended_it_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="TCS-2025-04-10-FY25-RESULTS",
            symbol="TCS",
            announced_date="2025-04-10",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "TCS reported FY25 Consolidated revenue of INR 2,55,324 crore (up 6.0% YoY) and net profit of INR 48,797 crore "
                "(owners share INR 48,553 crore) with operating cash flow of INR 48,908 crore."
            ),
            fiscal_year="FY2025",
            source_name="TCS Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 10, 2025",
            source_url="https://www.tcs.com/content/dam/tcs/pdf/discover-tcs/investor-relations/faq/tcs-integrated-annual-report-2024-2025-2pager.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="WIPRO-2025-05-16-FY25-RESULTS",
            symbol="WIPRO",
            announced_date="2025-05-16",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Wipro reported FY25 Consolidated revenue of INR 89,088.4 crore and net profit of INR 13,218.0 crore "
                "(owners share INR 13,135.4 crore, up 18.9% YoY) with operating cash flow of INR 16,942.6 crore."
            ),
            fiscal_year="FY2025",
            source_name="Wipro Limited Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — FY2024-25",
            source_url="https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-annual-report-2024-25.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="HCLTECH-2025-04-22-FY25-RESULTS",
            symbol="HCLTECH",
            announced_date="2025-04-22",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "HCLTech reported FY25 Consolidated revenue of INR 1,17,055 crore (up 6.5% YoY) and net profit of INR 17,399 crore "
                "with operating cash flow of INR 22,261 crore."
            ),
            fiscal_year="FY2025",
            source_name="HCL Technologies Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 22, 2025",
            source_url="https://www.hcltech.com/sites/default/files/document/open/annual-report/2025-08/Annual-Report-2024-25_0.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="TECHM-2026-04-22-FY26-RESULTS",
            symbol="TECHM",
            announced_date="2026-04-22",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2025-26",
            summary=(
                "Tech Mahindra reported FY26 Consolidated revenue of INR 56,815.4 crore (up 7.2% YoY) and net profit of INR 4,805.5 crore "
                "(owners share INR 4,810.9 crore) with operating cash flow of INR 6,172.0 crore."
            ),
            fiscal_year="FY2026",
            source_name="Tech Mahindra Integrated Annual Report 2025-26",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 22, 2026",
            source_url="https://insights.techmahindra.com/investors/tml-integrated-annual-report-fy-2025-2026.pdf",
        ),
    ]


def get_extended_energy_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified Energy & Infrastructure records (ONGC, NTPC, POWERGRID, ADANIPORTS)."""
    return [
        # --- ONGC (ONGC_FY2026_AR.pdf, FY2025 & FY2026, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="ONGC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=6632605.82,
                operating_profit=536505.13,
                finance_cost=145349.47,
                profit_before_tax=523978.81,
                net_profit=383286.10,
                total_assets=7587288.76,
                total_equity=3742351.17,
                current_assets=1346914.54,
                current_liabilities=1668446.18,
                non_current_liabilities=2176491.41,
                total_debt=1878173.02,
                operating_cash_flow=908556.05,
                capex=410288.59,
                source_page=432,
                notes=(
                    "Consolidated BS (pp. 432-433), P&L (p. 434), CF (p. 439) from FY2025-26 AR in INR Million normalized /10 to INR Crore. "
                    "operating_profit before share of JVs/associates, exceptional items & Other Income: 515,133.76 + 145,349.47 - 123,978.10 = 536,505.13. "
                    "total_debt = borrowings (984,741.25 + 550,817.79) + lease liabilities (243,844.63 + 98,769.35)."
                ),
                source_name="Oil and Natural Gas Corporation Limited Annual Report 2025-26 (ONGC_FY2026_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY25) — PDF pp. 432-439",
                source_url="https://www.ongcindia.com/documents/77751/2660534/ONGC-AnnualReport_07082026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ONGC",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=6622473.17,
                operating_profit=657290.92,
                finance_cost=130288.53,
                profit_before_tax=676229.48,
                net_profit=497931.04,
                total_assets=7919051.80,
                total_equity=4096932.70,
                current_assets=1417315.75,
                current_liabilities=1687953.08,
                non_current_liabilities=2133233.18,
                total_debt=1743164.91,
                operating_cash_flow=1127193.41,
                capex=412815.75,
                source_page=432,
                notes=(
                    "Consolidated BS (pp. 432-433), P&L (p. 434), CF (p. 439) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 650,567.65 + 130,288.53 - 123,565.26 = 657,290.92. "
                    "BS excludes INR 932.84M liabilities held for sale from CL/NCL totals. "
                    "total_debt = borrowings (938,229.24 + 482,321.82) + lease liabilities (225,813.06 + 96,800.79)."
                ),
                source_name="Oil and Natural Gas Corporation Limited Annual Report 2025-26 (ONGC_FY2026_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY26) — PDF pp. 432-439",
                source_url="https://www.ongcindia.com/documents/77751/2660534/ONGC-AnnualReport_07082026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ONGC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1378462.90,
                operating_profit=408843.54,
                finance_cost=46039.70,
                profit_before_tax=467598.20,
                net_profit=356103.24,
                total_assets=4516527.58,
                total_equity=3162835.77,
                current_assets=529615.18,
                current_liabilities=378728.92,
                non_current_liabilities=974962.89,
                total_debt=378469.83,
                operating_cash_flow=730102.43,
                capex=272157.71,
                source_page=295,
                notes=(
                    "Standalone BS (pp. 295-296), P&L (p. 297), CF (p. 300) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 467,598.20 + 46,039.70 - 104,794.36 = 408,843.54. "
                    "total_debt = borrowings (35,597.94 + 48,478.87) + lease liabilities (199,252.94 + 95,140.08). "
                    "Capex reflects PPE purchase INR 272,157.71M (excludes exploratory/development drilling)."
                ),
                source_name="Oil and Natural Gas Corporation Limited Annual Report 2025-26 (ONGC_FY2026_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY25) — PDF pp. 295-300",
                source_url="https://www.ongcindia.com/documents/77751/2660534/ONGC-AnnualReport_07082026.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ONGC",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1325081.36,
                operating_profit=365883.88,
                finance_cost=45292.61,
                profit_before_tax=424148.89,
                net_profit=328940.22,
                total_assets=4612762.00,
                total_equity=3317704.40,
                current_assets=618023.57,
                current_liabilities=371643.42,
                non_current_liabilities=923414.18,
                total_debt=336452.03,
                operating_cash_flow=692723.91,
                capex=275066.53,
                source_page=295,
                notes=(
                    "Standalone BS (pp. 295-296), P&L (p. 297), CF (p. 300) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 424,148.89 + 45,292.61 - 103,557.62 = 365,883.88. "
                    "total_debt = borrowings (38,034.01 + 40,200.00) + lease liabilities (169,295.13 + 88,922.89)."
                ),
                source_name="Oil and Natural Gas Corporation Limited Annual Report 2025-26 (ONGC_FY2026_AR.pdf)",
                document_reference="Standalone Financial Statements (FY26) — PDF pp. 295-300",
                source_url="https://www.ongcindia.com/documents/77751/2660534/ONGC-AnnualReport_07082026.pdf",
            ),
            False,
        ),
        # --- NTPC (NTPC_FY2025_AR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="NTPC",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=178524.80,
                operating_profit=36548.60,
                finance_cost=12048.21,
                profit_before_tax=27141.45,
                net_profit=21332.45,
                total_assets=480196.57,
                total_equity=165122.28,
                current_assets=83035.53,
                current_liabilities=98404.34,
                non_current_liabilities=212719.12,
                total_debt=237130.98,
                operating_cash_flow=40099.19,
                capex=30815.92,
                source_page=263,
                notes=(
                    "Consolidated BS (p. 263), P&L (p. 264), CF (p. 266) in INR Crore. "
                    "operating_profit = 27,141.45 (PBT before regulatory deferral balances) + 12,048.21 - 2,641.06 = 36,548.60. "
                    "BS excludes separate Deferred Revenue (INR 2,651.00 Cr) & Regulatory Deferral Credit Balances (INR 1,299.83 Cr). "
                    "total_debt = borrowings (190,214.97 + 44,825.33) + leases (1,837.83 + 252.85)."
                ),
                source_name="NTPC Limited Integrated Annual Report 2024-25 (NTPC_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 263-266",
                source_url="https://ntpc.co.in/sites/default/files/annual-report/complete-reports/Annual%20Report%202024-25_1.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NTPC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=188138.06,
                operating_profit=38940.09,
                finance_cost=13168.07,
                profit_before_tax=28496.41,
                net_profit=23953.15,
                total_assets=524164.59,
                total_equity=191122.68,
                current_assets=92891.64,
                current_liabilities=101073.16,
                non_current_liabilities=228539.45,
                total_debt=250096.15,
                operating_cash_flow=50435.95,
                capex=41283.36,
                source_page=263,
                notes=(
                    "Consolidated BS (p. 263), P&L (p. 264), CF (p. 266) in INR Crore. "
                    "operating_profit = 28,496.41 + 13,168.07 - 2,724.39 = 38,940.09. Owners PAT INR 23,422.46 Cr. "
                    "total_debt = borrowings (201,053.88 + 46,521.24) + leases (2,181.84 + 339.19)."
                ),
                source_name="NTPC Limited Integrated Annual Report 2024-25 (NTPC_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 263-266",
                source_url="https://ntpc.co.in/sites/default/files/annual-report/complete-reports/Annual%20Report%202024-25_1.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NTPC",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=162008.95,
                operating_profit=29263.12,
                finance_cost=10250.82,
                profit_before_tax=23545.17,
                net_profit=18079.39,
                total_assets=393294.53,
                total_equity=149885.02,
                current_assets=72356.14,
                current_liabilities=78304.16,
                non_current_liabilities=162497.02,
                total_debt=186206.01,
                operating_cash_flow=34756.47,
                capex=17444.27,
                source_page=174,
                notes=(
                    "Standalone BS (p. 174), P&L (p. 175), CF (p. 177) in INR Crore. "
                    "operating_profit before regulatory deferral balances & Other Income: 22,710.62 + 10,250.82 - 3,698.32 = 29,263.12. "
                    "total_debt = borrowings (146,159.07 + 39,059.55) + leases (824.52 + 162.87)."
                ),
                source_name="NTPC Limited Integrated Annual Report 2024-25 (NTPC_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 174-177",
                source_url="https://ntpc.co.in/sites/default/files/annual-report/complete-reports/Annual%20Report%202024-25_1.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NTPC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=170037.37,
                operating_profit=30317.32,
                finance_cost=11057.04,
                profit_before_tax=23636.40,
                net_profit=19649.41,
                total_assets=407917.66,
                total_equity=161640.55,
                current_assets=76146.97,
                current_liabilities=79461.40,
                non_current_liabilities=164575.65,
                total_debt=186230.81,
                operating_cash_flow=41318.27,
                capex=20954.58,
                source_page=174,
                notes=(
                    "Standalone BS (p. 174), P&L (p. 175), CF (p. 177) in INR Crore. "
                    "operating_profit before regulatory deferral balances: 23,636.40 + 11,057.04 - 4,376.12 = 30,317.32. "
                    "total_debt = borrowings (144,365.56 + 40,878.01) + leases (890.32 + 96.92)."
                ),
                source_name="NTPC Limited Integrated Annual Report 2024-25 (NTPC_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 174-177",
                source_url="https://ntpc.co.in/sites/default/files/annual-report/complete-reports/Annual%20Report%202024-25_1.pdf",
            ),
            False,
        ),
        # --- POWERGRID (POWERGRID_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="POWERGRID",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=45843.10,
                operating_profit=26788.07,
                finance_cost=8772.75,
                profit_before_tax=19085.34,
                net_profit=15573.16,
                total_assets=250890.52,
                total_equity=87145.11,
                current_assets=26674.63,
                current_liabilities=35352.31,
                non_current_liabilities=128393.10,
                total_debt=123516.21,
                operating_cash_flow=37289.50,
                capex=11409.68,
                source_page=264,
                notes=(
                    "Consolidated BS (p. 264), P&L (p. 265), CF (p. 266) in INR Crore. "
                    "operating_profit = 19,085.34 + 8,772.75 - 1,070.02 = 26,788.07. "
                    "current_assets includes INR 260.86 Cr assets held for sale. total_debt = borrowings (105,066.95 + 18,381.67) + leases (62.57 + 5.02)."
                ),
                source_name="Power Grid Corporation of India Limited Integrated Annual Report 2024-25 (POWERGRID_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 264-266",
                source_url="https://powergrid.in/sites/default/files/annual_reports/Financials2425_1_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="POWERGRID",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=45792.32,
                operating_profit=26050.96,
                finance_cost=8700.13,
                profit_before_tax=19017.89,
                net_profit=15521.44,
                total_assets=266107.19,
                total_equity=92662.81,
                current_assets=29499.26,
                current_liabilities=40245.12,
                non_current_liabilities=133199.26,
                total_debt=131030.21,
                operating_cash_flow=36223.29,
                capex=24134.04,
                source_page=264,
                notes=(
                    "Consolidated BS (p. 264), P&L (p. 265), CF (p. 266) in INR Crore. "
                    "operating_profit = 19,017.89 + 8,700.13 - 1,667.06 = 26,050.96. "
                    "total_debt = borrowings (109,857.95 + 21,107.01) + leases (52.09 + 13.16)."
                ),
                source_name="Power Grid Corporation of India Limited Integrated Annual Report 2024-25 (POWERGRID_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 264-266",
                source_url="https://powergrid.in/sites/default/files/annual_reports/Financials2425_1_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="POWERGRID",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=42391.16,
                operating_profit=24196.63,
                finance_cost=9046.87,
                profit_before_tax=18573.97,
                net_profit=15474.61,
                total_assets=245421.41,
                total_equity=86867.05,
                current_assets=23320.41,
                current_liabilities=30737.30,
                non_current_liabilities=127817.06,
                total_debt=123490.04,
                operating_cash_flow=34790.13,
                capex=5517.74,
                source_page=178,
                notes=(
                    "Standalone BS (p. 178), P&L (p. 179), CF (p. 180) in INR Crore. "
                    "operating_profit = 18,573.97 + 9,046.87 - 3,424.21 = 24,196.63. "
                    "total_debt = borrowings (105,066.95 + 18,381.67) + leases (37.24 + 4.18)."
                ),
                source_name="Power Grid Corporation of India Limited Integrated Annual Report 2024-25 (POWERGRID_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 178-180",
                source_url="https://powergrid.in/sites/default/files/annual_reports/Financials2425_1_0.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="POWERGRID",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=41431.49,
                operating_profit=22924.30,
                finance_cost=9479.32,
                profit_before_tax=18338.81,
                net_profit=15353.57,
                total_assets=257869.67,
                total_equity=92215.65,
                current_assets=24932.88,
                current_liabilities=33505.22,
                non_current_liabilities=132148.80,
                total_debt=131013.30,
                operating_cash_flow=31356.87,
                capex=5142.74,
                source_page=178,
                notes=(
                    "Standalone BS (p. 178), P&L (p. 179), CF (p. 180) in INR Crore. "
                    "operating_profit = 18,338.81 + 9,479.32 - 4,893.83 = 22,924.30. "
                    "total_debt = borrowings (109,857.95 + 21,107.01) + leases (39.30 + 9.04)."
                ),
                source_name="Power Grid Corporation of India Limited Integrated Annual Report 2024-25 (POWERGRID_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 178-180",
                source_url="https://powergrid.in/sites/default/files/annual_reports/Financials2425_1_0.pdf",
            ),
            False,
        ),
        # --- ADANIPORTS (ADANIPORTS_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="ADANIPORTS",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=26710.56,
                operating_profit=11813.77,
                finance_cost=2845.76,
                profit_before_tax=10093.73,
                net_profit=8103.99,
                total_assets=118917.87,
                total_equity=54543.00,
                current_assets=17285.61,
                current_liabilities=16415.39,
                non_current_liabilities=47911.93,
                total_debt=49303.71,
                operating_cash_flow=15017.58,
                capex=7416.30,
                source_page=465,
                notes=(
                    "Consolidated BS (p. 465), P&L (p. 466), CF (p. 469) in INR Crore. "
                    "operating_profit = 10,467.43 (PBT before exceptional item INR 373.70 Cr) + 2,845.76 - 1,499.42 = 11,813.77. "
                    "Owners PAT INR 8,110.64 Cr; excludes INR 47.55 Cr HFS liabilities and INR 186.75 Cr HFS assets from CA/CL. "
                    "total_debt = borrowings (37,662.93 + 8,616.30) + leases (2,953.28 + 71.20)."
                ),
                source_name="Adani Ports and Special Economic Zone Limited Integrated Annual Report 2024-25 (ADANIPORTS_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 465-469",
                source_url="https://www.adaniports.com/-/media/project/ports/investor/investor-downloads/annual-report/fy25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ADANIPORTS",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=30475.33,
                operating_profit=14787.27,
                finance_cost=2812.67,
                profit_before_tax=13029.62,
                net_profit=11061.26,
                total_assets=135332.23,
                total_equity=64973.34,
                current_assets=18757.37,
                current_liabilities=20938.44,
                non_current_liabilities=49372.90,
                total_debt=51454.20,
                operating_cash_flow=17226.28,
                capex=8048.92,
                source_page=465,
                notes=(
                    "Consolidated BS (p. 465), P&L (p. 466), CF (p. 469) in INR Crore. "
                    "operating_profit = 13,279.08 (PBT before exceptional item INR 249.46 Cr) + 2,812.67 - 1,304.48 = 14,787.27. "
                    "Owners PAT INR 11,092.31 Cr; total_debt = borrowings (35,830.68 + 9,979.35) + leases (5,389.61 + 254.56)."
                ),
                source_name="Adani Ports and Special Economic Zone Limited Integrated Annual Report 2024-25 (ADANIPORTS_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 465-469",
                source_url="https://www.adaniports.com/-/media/project/ports/investor/investor-downloads/annual-report/fy25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ADANIPORTS",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=6806.66,
                operating_profit=3769.03,
                finance_cost=3214.47,
                profit_before_tax=2531.92,
                net_profit=1738.35,
                total_assets=82755.41,
                total_equity=29354.16,
                current_assets=7640.51,
                current_liabilities=9186.10,
                non_current_liabilities=44215.15,
                total_debt=49806.92,
                operating_cash_flow=3743.16,
                capex=608.38,
                source_page=339,
                notes=(
                    "Standalone BS (p. 339), P&L (p. 340), CF (p. 343) in INR Crore. "
                    "operating_profit = 2,531.92 + 3,214.47 - 1,977.36 = 3,769.03. "
                    "total_debt = borrowings (43,676.90 + 6,025.40) + leases (99.33 + 5.29)."
                ),
                source_name="Adani Ports and Special Economic Zone Limited Integrated Annual Report 2024-25 (ADANIPORTS_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 339-343",
                source_url="https://www.adaniports.com/-/media/project/ports/investor/investor-downloads/annual-report/fy25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ADANIPORTS",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=7910.69,
                operating_profit=4648.66,
                finance_cost=3591.08,
                profit_before_tax=3559.53,
                net_profit=2457.15,
                total_assets=86459.18,
                total_equity=30436.59,
                current_assets=5097.45,
                current_liabilities=7620.56,
                non_current_liabilities=48402.03,
                total_debt=51579.57,
                operating_cash_flow=5471.09,
                capex=1502.78,
                source_page=339,
                notes=(
                    "Standalone BS (p. 339), P&L (p. 340), CF (p. 343) in INR Crore. "
                    "operating_profit = 3,559.53 + 3,591.08 - 2,407.76 - 94.19 (Terminal Assets stake sale gain) = 4,648.66. "
                    "total_debt = borrowings (47,933.04 + 3,539.72) + leases (101.07 + 5.74)."
                ),
                source_name="Adani Ports and Special Economic Zone Limited Integrated Annual Report 2024-25 (ADANIPORTS_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 339-343",
                source_url="https://www.adaniports.com/-/media/project/ports/investor/investor-downloads/annual-report/fy25.pdf",
            ),
            False,
        ),
    ]


def get_extended_energy_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="ONGC-2026-05-26-FY26-RESULTS",
            symbol="ONGC",
            announced_date="2026-05-26",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2025-26",
            summary=(
                "ONGC reported FY26 Consolidated revenue of INR 6,62,247.3 crore and net profit of INR 49,793.1 crore "
                "(up 29.9% YoY) with Standalone revenue of INR 1,32,508.1 crore and PAT of INR 32,894.0 crore."
            ),
            fiscal_year="FY2026",
            source_name="ONGC Integrated Annual Report 2025-26",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 26, 2026",
            source_url="https://www.ongcindia.com/documents/77751/2660534/ONGC-AnnualReport_07082026.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="NTPC-2025-05-24-FY25-RESULTS",
            symbol="NTPC",
            announced_date="2025-05-24",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "NTPC reported FY25 Consolidated revenue of INR 1,88,138.06 crore and net profit of INR 23,953.15 crore "
                "(owners share INR 23,422.46 crore) with Consolidated capital expenditure of INR 41,283.36 crore."
            ),
            fiscal_year="FY2025",
            source_name="NTPC Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 24, 2025",
            source_url="https://ntpc.co.in/sites/default/files/annual-report/complete-reports/Annual%20Report%202024-25_1.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="POWERGRID-2025-05-19-FY25-RESULTS",
            symbol="POWERGRID",
            announced_date="2025-05-19",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "POWERGRID reported FY25 Consolidated revenue of INR 45,792.32 crore, PAT of INR 15,521.44 crore, "
                "and Consolidated capital expenditure more than doubling to INR 24,134.04 crore."
            ),
            fiscal_year="FY2025",
            source_name="POWERGRID Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 19, 2025",
            source_url="https://powergrid.in/sites/default/files/annual_reports/Financials2425_1_0.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="ADANIPORTS-2025-05-01-FY25-RESULTS",
            symbol="ADANIPORTS",
            announced_date="2025-05-01",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Adani Ports & SEZ reported FY25 Consolidated revenue of INR 30,475.33 crore (up 14.1% YoY) "
                "and Consolidated PAT of INR 11,061.26 crore (up 36.5% YoY) with operating cash flow of INR 17,226.28 crore."
            ),
            fiscal_year="FY2025",
            source_name="Adani Ports & SEZ Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 1, 2025",
            source_url="https://www.adaniports.com/-/media/project/ports/investor/investor-downloads/annual-report/fy25.pdf",
        ),
    ]


def get_extended_auto_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified Automobiles sector records (MARUTI, M&M, BAJAJ-AUTO)."""
    return [
        # --- MARUTI (MARUTI_FY2025_AIR.pdf, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="MARUTI",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1418582.0,
                operating_profit=132705.0,
                finance_cost=1936.0,
                profit_before_tax=174245.0,
                net_profit=134882.0,
                total_assets=1153508.0,
                total_equity=856360.0,
                current_assets=226338.0,
                current_liabilities=259518.0,
                non_current_liabilities=37630.0,
                total_debt=1186.0,
                operating_cash_flow=168011.0,
                capex=91999.0,
                source_page=198,
                notes=(
                    "Consolidated BS & P&L (p. 198), CF (p. 199) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before share of associates/JVs (INR 2,541M) & Other Income (INR 40,935M): 1,418,582 - (1,287,813 - 1,936) = 132,705. "
                    "total_debt = short-term borrowings (331) + lease liabilities (677 + 178); capex = PPE/CWIP (89,162) + intangibles (2,837)."
                ),
                source_name="Maruti Suzuki India Limited Annual Integrated Report 2024-25 (MARUTI_FY2025_AIR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 198-199",
                source_url="https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="MARUTI",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1529130.0,
                operating_profit=145481.0,
                finance_cost=1942.0,
                profit_before_tax=196200.0,
                net_profit=145002.0,
                total_assets=1319718.0,
                total_equity=962399.0,
                current_assets=295242.0,
                current_liabilities=305705.0,
                non_current_liabilities=51614.0,
                total_debt=870.0,
                operating_cash_flow=161362.0,
                capex=106406.0,
                source_page=198,
                notes=(
                    "Consolidated BS & P&L (p. 198), CF (p. 199) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before share of associates/JVs (INR 2,439M) & Other Income (INR 50,222M): 1,529,130 - (1,385,591 - 1,942) = 145,481. "
                    "total_debt = lease liabilities (586 + 284); capex = PPE/CWIP (102,503) + intangibles (3,903)."
                ),
                source_name="Maruti Suzuki India Limited Annual Integrated Report 2024-25 (MARUTI_FY2025_AIR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 198-199",
                source_url="https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="MARUTI",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1409326.0,
                operating_profit=133788.0,
                finance_cost=1932.0,
                profit_before_tax=170404.0,
                net_profit=132094.0,
                total_assets=1102848.0,
                total_equity=839820.0,
                current_assets=177624.0,
                current_liabilities=229287.0,
                non_current_liabilities=33741.0,
                total_debt=1186.0,
                operating_cash_flow=151670.0,
                capex=70077.0,
                source_page=157,
                notes=(
                    "Standalone BS & P&L (p. 157), CF (p. 158) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 170,404 + 1,932 - 38,548 = 133,788. "
                    "total_debt = short-term borrowings (331) + lease liabilities (677 + 178); capex = PPE/CWIP (67,269) + intangibles (2,808)."
                ),
                source_name="Maruti Suzuki India Limited Annual Integrated Report 2024-25 (MARUTI_FY2025_AIR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 157-158",
                source_url="https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="MARUTI",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=1519001.0,
                operating_profit=146259.0,
                finance_cost=1931.0,
                profit_before_tax=191832.0,
                net_profit=139552.0,
                total_assets=1256202.0,
                total_equity=940467.0,
                current_assets=232522.0,
                current_liabilities=267207.0,
                non_current_liabilities=48528.0,
                total_debt=764.0,
                operating_cash_flow=140124.0,
                capex=87331.0,
                source_page=157,
                notes=(
                    "Standalone BS & P&L (p. 157), CF (p. 158) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 191,832 + 1,931 - 47,504 = 146,259. "
                    "total_debt = lease liabilities (538 + 226); capex = PPE/CWIP (83,486) + intangibles (3,845)."
                ),
                source_name="Maruti Suzuki India Limited Annual Integrated Report 2024-25 (MARUTI_FY2025_AIR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 157-158",
                source_url="https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf",
            ),
            False,
        ),
        # --- M&M (MM_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="M&M",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=139078.27,
                operating_profit=20168.15,
                finance_cost=7488.21,
                profit_before_tax=15977.79,
                net_profit=12269.82,
                total_assets=236300.73,
                total_equity=77509.34,
                current_assets=98265.64,
                current_liabilities=75545.65,
                non_current_liabilities=83245.74,
                total_debt=106625.52,
                operating_cash_flow=-5629.95,
                capex=9945.99,
                source_page=187,
                notes=(
                    "Consolidated BS & P&L (p. 187), CF (p. 189) in INR Crore (includes Financial Services subsidiary borrowings). "
                    "operating_profit = 14,856.36 (before associates/JVs INR 1,121.43 Cr) + 7,488.21 - 2,176.42 = 20,168.15. "
                    "total_debt = borrowings (67,719.69 + 35,483.54) + leases (2,813.92 + 608.37); Owners PAT INR 11,268.64 Cr."
                ),
                source_name="Mahindra & Mahindra Limited Integrated Annual Report 2024-25 (MM_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 187-189",
                source_url="https://www.mahindra.com/sites/default/files/2025-06/MMAnnualReportFY2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="M&M",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=159210.82,
                operating_profit=24444.54,
                finance_cost=9083.39,
                profit_before_tax=19079.62,
                net_profit=14073.17,
                total_assets=277586.27,
                total_equity=89098.00,
                current_assets=126573.27,
                current_liabilities=90322.01,
                non_current_liabilities=98166.26,
                total_debt=124949.31,
                operating_cash_flow=3175.81,
                capex=10391.95,
                source_page=187,
                notes=(
                    "Consolidated BS & P&L (p. 187), CF (p. 189) in INR Crore (includes Financial Services subsidiary borrowings). "
                    "operating_profit = 17,542.20 (before associates/JVs INR 1,537.42 Cr) + 9,083.39 - 2,181.05 = 24,444.54. "
                    "total_debt = borrowings (79,707.19 + 41,465.76) + leases (3,170.14 + 606.22); Owners PAT INR 12,929.10 Cr."
                ),
                source_name="Mahindra & Mahindra Limited Integrated Annual Report 2024-25 (MM_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 187-189",
                source_url="https://www.mahindra.com/sites/default/files/2025-06/MMAnnualReportFY2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="M&M",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=101335.77,
                operating_profit=11642.18,
                finance_cost=140.48,
                profit_before_tax=13457.78,
                net_profit=10642.29,
                total_assets=83708.56,
                total_equity=52291.18,
                current_assets=35519.93,
                current_liabilities=25941.68,
                non_current_liabilities=5475.70,
                total_debt=2050.66,
                operating_cash_flow=11473.64,
                capex=5042.01,
                source_page=150,
                notes=(
                    "Standalone BS & P&L (p. 150), CF (p. 152) in INR Crore. "
                    "operating_profit = 13,457.78 + 140.48 - 1,956.08 = 11,642.18. "
                    "total_debt = borrowings (1,134.86 + 450.03) + leases (337.47 + 128.30)."
                ),
                source_name="Mahindra & Mahindra Limited Integrated Annual Report 2024-25 (MM_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 150-152",
                source_url="https://www.mahindra.com/sites/default/files/2025-06/MMAnnualReportFY2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="M&M",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=118624.53,
                operating_profit=14188.72,
                finance_cost=250.47,
                profit_before_tax=15650.12,
                net_profit=11854.96,
                total_assets=99648.91,
                total_equity=61585.10,
                current_assets=47663.90,
                current_liabilities=32079.79,
                non_current_liabilities=5984.02,
                total_debt=1681.79,
                operating_cash_flow=16617.20,
                capex=5114.92,
                source_page=150,
                notes=(
                    "Standalone BS & P&L (p. 150), CF (p. 152) in INR Crore. "
                    "operating_profit = 15,650.12 + 250.47 - 1,711.87 = 14,188.72. "
                    "total_debt = borrowings (1,055.90 + 79.15) + leases (390.49 + 156.25)."
                ),
                source_name="Mahindra & Mahindra Limited Integrated Annual Report 2024-25 (MM_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 150-152",
                source_url="https://www.mahindra.com/sites/default/files/2025-06/MMAnnualReportFY2025.pdf",
            ),
            False,
        ),
        # --- BAJAJ-AUTO (BAJAJ-AUTO_FY2025_AR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="BAJAJ-AUTO",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=44870.43,
                operating_profit=8396.79,
                finance_cost=60.36,
                profit_before_tax=10040.04,
                net_profit=7708.24,
                total_assets=39365.68,
                total_equity=28962.42,
                current_assets=11847.01,
                current_liabilities=9099.41,
                non_current_liabilities=1303.85,
                total_debt=1785.90,
                operating_cash_flow=6551.53,
                capex=722.84,
                source_page=246,
                notes=(
                    "Consolidated BS (pp. 246-247), P&L (p. 248), CF (pp. 252-253) in INR Crore. "
                    "operating_profit before share of associate (INR 267.59 Cr) & Other Income (INR 1,436.02 Cr): 10,040.04 - 267.59 + 60.36 - 1,436.02 = 8,396.79. "
                    "total_debt = NC borrowings (633.33) + ST borrowings (1,152.57); capex = PPE (706.45) + intangibles (16.39)."
                ),
                source_name="Bajaj Auto Limited 18th Annual Report 2024-25 (BAJAJ-AUTO_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 246-253",
                source_url="https://www.bseindia.com/gujarati/xml-data/corpfiling/attachhis/5b564ba4-e324-4e91-a177-fb272352f81d.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJAJ-AUTO",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=50994.55,
                operating_profit=10053.50,
                finance_cost=388.90,
                profit_before_tax=10223.53,
                net_profit=7324.73,
                total_assets=54198.61,
                total_equity=35188.75,
                current_assets=19445.93,
                current_liabilities=11583.81,
                non_current_liabilities=7426.05,
                total_debt=9236.52,
                operating_cash_flow=-1405.57,
                capex=873.84,
                source_page=246,
                notes=(
                    "Consolidated BS (pp. 246-247), P&L (p. 248), CF (pp. 252-253) in INR Crore. "
                    "operating_profit before share of associate loss (INR 915.48 Cr) & Other Income (INR 1,474.41 Cr): 10,223.53 + 915.48 + 388.90 - 1,474.41 = 10,053.50. "
                    "total_debt = NC borrowings (6,082.74) + ST borrowings (3,153.78) largely from captive financing arm; capex = PPE (813.54) + intangibles (60.30)."
                ),
                source_name="Bajaj Auto Limited 18th Annual Report 2024-25 (BAJAJ-AUTO_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 246-253",
                source_url="https://www.bseindia.com/gujarati/xml-data/corpfiling/attachhis/5b564ba4-e324-4e91-a177-fb272352f81d.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJAJ-AUTO",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=44685.23,
                operating_profit=8473.06,
                finance_cost=53.50,
                profit_before_tax=9822.01,
                net_profit=7478.79,
                total_assets=34258.83,
                total_equity=24860.50,
                current_assets=10365.36,
                current_liabilities=8733.88,
                non_current_liabilities=664.45,
                total_debt=834.05,
                operating_cash_flow=7478.27,
                capex=810.89,
                source_page=158,
                notes=(
                    "Standalone BS (pp. 158-159), P&L (p. 160), CF (pp. 164-165) in INR Crore. "
                    "operating_profit = 9,822.01 + 53.50 - 1,402.45 = 8,473.06. "
                    "total_debt = short-term borrowings (834.05); capex = PPE (807.69) + intangibles (3.20)."
                ),
                source_name="Bajaj Auto Limited 18th Annual Report 2024-25 (BAJAJ-AUTO_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 158-165",
                source_url="https://www.bseindia.com/gujarati/xml-data/corpfiling/attachhis/5b564ba4-e324-4e91-a177-fb272352f81d.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="BAJAJ-AUTO",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=50010.31,
                operating_profit=9698.67,
                finance_cost=67.72,
                profit_before_tax=11051.89,
                net_profit=8151.42,
                total_assets=42428.90,
                total_equity=32146.94,
                current_assets=13427.31,
                current_liabilities=9002.75,
                non_current_liabilities=1279.21,
                total_debt=800.00,
                operating_cash_flow=7266.73,
                capex=728.11,
                source_page=158,
                notes=(
                    "Standalone BS (pp. 158-159), P&L (p. 160), CF (pp. 164-165) in INR Crore. "
                    "operating_profit = 11,051.89 + 67.72 - 1,420.94 = 9,698.67. "
                    "total_debt = short-term borrowings (800.00); capex = PPE (725.31) + intangibles (2.80)."
                ),
                source_name="Bajaj Auto Limited 18th Annual Report 2024-25 (BAJAJ-AUTO_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 158-165",
                source_url="https://www.bseindia.com/gujarati/xml-data/corpfiling/attachhis/5b564ba4-e324-4e91-a177-fb272352f81d.pdf",
            ),
            False,
        ),
    ]


def get_extended_auto_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="MARUTI-2025-04-25-FY25-RESULTS",
            symbol="MARUTI",
            announced_date="2025-04-25",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Maruti Suzuki reported FY25 Consolidated revenue of INR 1,52,913.0 crore (up 7.8% YoY) "
                "and Consolidated net profit of INR 14,500.2 crore with CapEx of INR 10,640.6 crore."
            ),
            fiscal_year="FY2025",
            source_name="Maruti Suzuki Annual Integrated Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 25, 2025",
            source_url="https://www.marutisuzuki.com/content/dam/arena-eds/corporate/pdf/company-reports/2024-2025/MSIL_IR_2024_25_HR.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="MM-2025-05-05-FY25-RESULTS",
            symbol="M&M",
            announced_date="2025-05-05",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Mahindra & Mahindra reported FY25 Consolidated income from operations of INR 1,59,210.82 crore (up 14.5% YoY) "
                "and Consolidated PAT of INR 14,073.17 crore (owners share INR 12,929.10 crore)."
            ),
            fiscal_year="FY2025",
            source_name="Mahindra & Mahindra Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 5, 2025",
            source_url="https://www.mahindra.com/sites/default/files/2025-06/MMAnnualReportFY2025.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="BAJAJ-AUTO-2025-05-29-FY25-RESULTS",
            symbol="BAJAJ-AUTO",
            announced_date="2025-05-29",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Bajaj Auto reported FY25 Standalone revenue of INR 50,010.31 crore (up 11.9% YoY) and Standalone PAT of INR 8,151.42 crore; "
                "Consolidated revenue reached INR 50,994.55 crore with Consolidated PAT of INR 7,324.73 crore."
            ),
            fiscal_year="FY2025",
            source_name="Bajaj Auto Limited 18th Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 29, 2025",
            source_url="https://www.bseindia.com/gujarati/xml-data/corpfiling/attachhis/5b564ba4-e324-4e91-a177-fb272352f81d.pdf",
        ),
    ]


def get_extended_pharma_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified Pharma & Healthcare sector records (DRREDDY, CIPLA, APOLLOHOSP)."""
    return [
        # --- DRREDDY (DRREDDY_FY2025_IAR.pdf, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="DRREDDY",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=280111.0,
                operating_profit=64631.0,
                finance_cost=1711.0,
                profit_before_tax=72010.0,
                net_profit=55779.0,
                total_assets=388638.0,
                total_equity=282548.0,
                current_assets=248053.0,
                current_liabilities=95880.0,
                non_current_liabilities=10210.0,
                total_debt=20020.0,
                operating_cash_flow=45433.0,
                capex=27435.0,
                source_page=176,
                notes=(
                    "Consolidated BS & P&L (p. 176), CF (p. 178) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before share of associates (INR 147M) & Other Income (INR 8,943M): 71,863 + 1,711 - 8,943 = 64,631. "
                    "total_debt = borrowings (3,800 + 12,723) + leases (2,190 + 1,307); capex = PPE (16,403) + intangibles (11,032)."
                ),
                source_name="Dr. Reddy's Laboratories Limited Integrated Annual Report FY 2024-25 (DRREDDY_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 176-178",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/709c0d0e-a7a2-4c2a-a123-b09227a7f3f6.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="DRREDDY",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=326439.0,
                operating_profit=68434.0,
                finance_cost=2829.0,
                profit_before_tax=76795.0,
                net_profit=57252.0,
                total_assets=494266.0,
                total_equity=339274.0,
                current_assets=250181.0,
                current_liabilities=130338.0,
                non_current_liabilities=24654.0,
                total_debt=46766.0,
                operating_cash_flow=46428.0,
                capex=34398.0,
                source_page=176,
                notes=(
                    "Consolidated BS & P&L (p. 176), CF (p. 178) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before share of associates (INR 217M) & Other Income (INR 10,973M): 76,578 + 2,829 - 10,973 = 68,434. "
                    "Owners PAT INR 56,551M (total INR 57,252M); total_debt = borrowings (3,800 + 38,045) + leases (4,064 + 857); capex = PPE (27,504) + intangibles (6,894)."
                ),
                source_name="Dr. Reddy's Laboratories Limited Integrated Annual Report FY 2024-25 (DRREDDY_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 176-178",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/709c0d0e-a7a2-4c2a-a123-b09227a7f3f6.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="DRREDDY",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=194838.0,
                operating_profit=49508.0,
                finance_cost=218.0,
                profit_before_tax=57913.0,
                net_profit=43420.0,
                total_assets=303593.0,
                total_equity=242408.0,
                current_assets=178159.0,
                current_liabilities=55381.0,
                non_current_liabilities=5804.0,
                total_debt=7929.0,
                operating_cash_flow=34497.0,
                capex=15936.0,
                source_page=126,
                notes=(
                    "Standalone BS & P&L (p. 126), CF (p. 128) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 57,913 + 218 - 8,623 = 49,508. "
                    "total_debt = current borrowings (7,100) + leases (495 + 334); capex = PPE (13,611) + intangibles (2,325)."
                ),
                source_name="Dr. Reddy's Laboratories Limited Integrated Annual Report FY 2024-25 (DRREDDY_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 126-128",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/709c0d0e-a7a2-4c2a-a123-b09227a7f3f6.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="DRREDDY",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=231154.0,
                operating_profit=63424.0,
                finance_cost=1099.0,
                profit_before_tax=72359.0,
                net_profit=53494.0,
                total_assets=382909.0,
                total_equity=288566.0,
                current_assets=165030.0,
                current_liabilities=86518.0,
                non_current_liabilities=7825.0,
                total_debt=34929.0,
                operating_cash_flow=42250.0,
                capex=24767.0,
                source_page=126,
                notes=(
                    "Standalone BS & P&L (p. 126), CF (p. 128) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 72,359 + 1,099 - 10,034 = 63,424. "
                    "total_debt = current borrowings (33,855) + leases (765 + 309); capex = PPE (23,393) + intangibles (1,374)."
                ),
                source_name="Dr. Reddy's Laboratories Limited Integrated Annual Report FY 2024-25 (DRREDDY_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 126-128",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/709c0d0e-a7a2-4c2a-a123-b09227a7f3f6.pdf",
            ),
            False,
        ),
        # --- CIPLA (CIPLA_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="CIPLA",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=25774.09,
                operating_profit=5240.03,
                finance_cost=89.88,
                profit_before_tax=5701.90,
                net_profit=4153.72,
                total_assets=32717.82,
                total_equity=26802.33,
                current_assets=19392.45,
                current_liabilities=5245.77,
                non_current_liabilities=669.72,
                total_debt=559.41,
                operating_cash_flow=4133.91,
                capex=1349.30,
                source_page=330,
                notes=(
                    "Consolidated BS (p. 330), P&L (p. 331), CF (p. 334) in INR Crore. "
                    "operating_profit = 5,896.72 (PBT before exceptional item INR 194.82 Cr & associates) + 89.88 - 746.57 = 5,240.03. "
                    "Owners PAT INR 4,121.55 Cr; total_debt = current borrowings (247.02) + leases (225.42 + 86.97); capex = PPE (1,098.25) + intangibles (251.05)."
                ),
                source_name="Cipla Limited Annual Report 2024-25 (CIPLA_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 330-334",
                source_url="https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="CIPLA",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=27547.62,
                operating_profit=6020.95,
                finance_cost=62.01,
                profit_before_tax=6820.81,
                net_profit=5269.20,
                total_assets=37387.04,
                total_equity=31289.25,
                current_assets=23248.97,
                current_liabilities=5483.96,
                non_current_liabilities=613.83,
                total_debt=438.19,
                operating_cash_flow=5004.98,
                capex=1548.20,
                source_page=330,
                notes=(
                    "Consolidated BS (p. 330), P&L (p. 331), CF (p. 334) in INR Crore. "
                    "operating_profit = 6,820.81 + 62.01 - 861.87 = 6,020.95. Owners PAT INR 5,272.52 Cr. "
                    "total_debt = borrowings (11.98 + 80.12) + leases (240.49 + 105.60); capex = PPE (1,162.16) + intangibles (386.04)."
                ),
                source_name="Cipla Limited Annual Report 2024-25 (CIPLA_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 330-334",
                source_url="https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="CIPLA",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=16574.34,
                operating_profit=3896.56,
                finance_cost=20.25,
                profit_before_tax=4946.97,
                net_profit=3714.19,
                total_assets=31053.23,
                total_equity=27973.92,
                current_assets=14857.84,
                current_liabilities=2862.25,
                non_current_liabilities=217.06,
                total_debt=45.55,
                operating_cash_flow=3726.77,
                capex=682.71,
                source_page=246,
                notes=(
                    "Standalone BS (p. 246), P&L (p. 247), CF (p. 250) in INR Crore (continuing operations; discontinuing PAT INR 363.06 Cr excluded for comparability). "
                    "operating_profit = 4,946.97 + 20.25 - 1,070.66 = 3,896.56. "
                    "total_debt reflects Ind AS 116 lease liabilities (29.55 + 16.00); capex = PPE (550.49) + intangibles (132.22)."
                ),
                source_name="Cipla Limited Annual Report 2024-25 (CIPLA_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 246-250",
                source_url="https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="CIPLA",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=19044.85,
                operating_profit=5204.55,
                finance_cost=15.11,
                profit_before_tax=6468.82,
                net_profit=5157.65,
                total_assets=35565.72,
                total_equity=32099.24,
                current_assets=18369.22,
                current_liabilities=3183.42,
                non_current_liabilities=283.06,
                total_debt=117.38,
                operating_cash_flow=3300.99,
                capex=728.68,
                source_page=246,
                notes=(
                    "Standalone BS (p. 246), P&L (p. 247), CF (p. 250) in INR Crore. "
                    "operating_profit before exceptional credit (INR 294.66 Cr) & Other Income (INR 984.72 Cr): 6,174.16 + 15.11 - 984.72 = 5,204.55. "
                    "total_debt reflects Ind AS 116 lease liabilities (86.18 + 31.20); capex = PPE (571.06) + intangibles (157.62)."
                ),
                source_name="Cipla Limited Annual Report 2024-25 (CIPLA_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 246-250",
                source_url="https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
            ),
            False,
        ),
        # --- APOLLOHOSP (APOLLOHOSP_FY2025_AR.pdf, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="APOLLOHOSP",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=190592.0,
                operating_profit=17037.0,
                finance_cost=4494.0,
                profit_before_tax=13805.0,
                net_profit=9350.0,
                total_assets=167531.0,
                total_equity=73205.0,
                current_assets=52797.0,
                current_liabilities=46645.0,
                non_current_liabilities=47681.0,
                total_debt=53326.0,
                operating_cash_flow=19202.0,
                capex=11368.0,
                source_page=186,
                notes=(
                    "Consolidated BS & P&L (p. 186), CF (p. 188) in INR Million normalized /10 to INR Crore. "
                    "operating_profit before associates/JVs (INR 180M), exceptional credit (INR 19M) & Other Income (INR 1,063M): 13,606 + 4,494 - 1,063 = 17,037. "
                    "Owners PAT INR 8,986M; total_debt = borrowings (22,356 + 9,263) + leases (19,814 + 1,893)."
                ),
                source_name="Apollo Hospitals Enterprise Limited Annual Report 2024-25 (APOLLOHOSP_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 186-188",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/330724b4-fb72-4577-beb0-598b4672f77a.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="APOLLOHOSP",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=217940.0,
                operating_profit=22643.0,
                finance_cost=4585.0,
                profit_before_tax=20391.0,
                net_profit=15051.0,
                total_assets=206574.0,
                total_equity=86529.0,
                current_assets=70289.0,
                current_liabilities=45789.0,
                non_current_liabilities=74256.0,
                total_debt=78643.0,
                operating_cash_flow=21364.0,
                capex=17127.0,
                source_page=186,
                notes=(
                    "Consolidated BS & P&L (p. 186), CF (p. 188) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 20,061 + 4,585 - 2,003 = 22,643. Owners PAT INR 14,459M. "
                    "total_debt = borrowings (44,170 + 8,582) + leases (24,139 + 1,752)."
                ),
                source_name="Apollo Hospitals Enterprise Limited Annual Report 2024-25 (APOLLOHOSP_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 186-188",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/330724b4-fb72-4577-beb0-598b4672f77a.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="APOLLOHOSP",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=72738.0,
                operating_profit=13985.0,
                finance_cost=2498.0,
                profit_before_tax=13286.0,
                net_profit=10105.0,
                total_assets=124052.0,
                total_equity=77109.0,
                current_assets=36751.0,
                current_liabilities=13702.0,
                non_current_liabilities=33241.0,
                total_debt=32218.0,
                operating_cash_flow=11914.0,
                capex=6210.0,
                source_page=130,
                notes=(
                    "Standalone BS & P&L (p. 130), CF (p. 132) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 13,286 + 2,498 - 1,799 = 13,985. "
                    "total_debt = borrowings (17,855 + 1,702) + leases (11,563 + 1,098)."
                ),
                source_name="Apollo Hospitals Enterprise Limited Annual Report 2024-25 (APOLLOHOSP_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 130-132",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/330724b4-fb72-4577-beb0-598b4672f77a.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="APOLLOHOSP",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=82021.0,
                operating_profit=15948.0,
                finance_cost=2540.0,
                profit_before_tax=16885.0,
                net_profit=12963.0,
                total_assets=133723.0,
                total_equity=87342.0,
                current_assets=35184.0,
                current_liabilities=14407.0,
                non_current_liabilities=31974.0,
                total_debt=30896.0,
                operating_cash_flow=17419.0,
                capex=8582.0,
                source_page=130,
                notes=(
                    "Standalone BS & P&L (p. 130), CF (p. 132) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 16,885 + 2,540 - 3,477 = 15,948. "
                    "total_debt = borrowings (15,535 + 2,297) + leases (12,782 + 282)."
                ),
                source_name="Apollo Hospitals Enterprise Limited Annual Report 2024-25 (APOLLOHOSP_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 130-132",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/330724b4-fb72-4577-beb0-598b4672f77a.pdf",
            ),
            False,
        ),
    ]


def get_extended_pharma_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="DRREDDY-2025-05-09-FY25-RESULTS",
            symbol="DRREDDY",
            announced_date="2025-05-09",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Dr. Reddy's reported FY25 Consolidated revenue of INR 32,643.9 crore (up 16.5% YoY) "
                "and Consolidated PAT of INR 5,725.2 crore (owners share INR 5,655.1 crore)."
            ),
            fiscal_year="FY2025",
            source_name="Dr. Reddy's Laboratories Integrated Annual Report FY 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 9, 2025",
            source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/709c0d0e-a7a2-4c2a-a123-b09227a7f3f6.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="CIPLA-2025-05-13-FY25-RESULTS",
            symbol="CIPLA",
            announced_date="2025-05-13",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Cipla reported FY25 Consolidated revenue of INR 27,547.62 crore (up 6.9% YoY) "
                "and Consolidated net profit of INR 5,269.20 crore (up 26.9% YoY) with operating cash flow of INR 5,004.98 crore."
            ),
            fiscal_year="FY2025",
            source_name="Cipla Limited Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 13, 2025",
            source_url="https://www.cipla.com/sites/default/files/Cipla-AR-2024-25.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="APOLLOHOSP-2025-05-30-FY25-RESULTS",
            symbol="APOLLOHOSP",
            announced_date="2025-05-30",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Apollo Hospitals reported FY25 Consolidated revenue of INR 21,794.0 crore (up 14.3% YoY) "
                "and Consolidated PAT of INR 1,505.1 crore (up 61.0% YoY; owners share INR 1,445.9 crore)."
            ),
            fiscal_year="FY2025",
            source_name="Apollo Hospitals Enterprise Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 30, 2025",
            source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/330724b4-fb72-4577-beb0-598b4672f77a.pdf",
        ),
    ]


def get_extended_fmcg_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified FMCG sector records (ITC, HINDUNILVR, NESTLEIND, ASIANPAINT)."""
    return [
        # --- ITC (ITC_FY2025_AR.pdf, INR Crore; Continuing Operations on P&L, demerged Hotels discontinued PAT in notes) ---
        (
            FinancialStatementRecord(
                symbol="ITC",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=73891.43,
                operating_profit=23731.74,
                finance_cost=39.11,
                profit_before_tax=26400.28,
                net_profit=20190.82,
                total_assets=91826.16,
                total_equity=74889.97,
                current_assets=41065.54,
                current_liabilities=13690.40,
                non_current_liabilities=3245.79,
                total_debt=303.43,
                operating_cash_flow=17178.86,
                capex=3562.53,
                source_page=250,
                notes=(
                    "Consolidated BS (p. 250), P&L (p. 251), CF (p. 254) in INR Crore (Continuing Operations P&L; Discontinued Hotels PAT INR 560.54 Cr excluded for comparability). "
                    "operating_profit = 26,400.28 - 14.43 (associates/JVs) + 39.11 - 2,693.22 = 23,731.74. "
                    "total_debt = borrowings (1.76 + 9.52) + leases (230.61 + 61.54)."
                ),
                source_name="ITC Limited Report and Accounts 2025 (ITC_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 250-254",
                source_url="https://itcportal.com/content/dam/itc-corporate/pdfs/report-and-accounts/ITC-Report-and-Accounts-2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ITC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=81612.78,
                operating_profit=24331.89,
                finance_cost=45.06,
                profit_before_tax=26926.94,
                net_profit=20036.47,
                total_assets=88090.68,
                total_equity=70397.94,
                current_assets=43893.28,
                current_liabilities=14334.11,
                non_current_liabilities=3358.63,
                total_debt=284.54,
                operating_cash_flow=17627.04,
                capex=2278.70,
                source_page=250,
                notes=(
                    "Consolidated BS (p. 250), P&L (p. 251), CF (p. 254) in INR Crore (Continuing Operations P&L; Total PAT including Hotels demerger discontinued gain INR 15,016.01 Cr was INR 35,052.48 Cr). "
                    "operating_profit = 26,926.94 - 110.42 (associates/JVs) + 45.06 - 2,529.69 = 24,331.89. "
                    "total_debt = current borrowings (91.26) + leases (137.21 + 56.07)."
                ),
                source_name="ITC Limited Report and Accounts 2025 (ITC_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 250-254",
                source_url="https://itcportal.com/content/dam/itc-corporate/pdfs/report-and-accounts/ITC-Report-and-Accounts-2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ITC",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=67292.60,
                operating_profit=22136.75,
                finance_cost=34.39,
                profit_before_tax=25632.12,
                net_profit=19910.23,
                total_assets=87327.60,
                total_equity=72233.30,
                current_assets=36070.67,
                current_liabilities=12415.61,
                non_current_liabilities=2678.69,
                total_debt=311.97,
                operating_cash_flow=16118.23,
                capex=2647.23,
                source_page=156,
                notes=(
                    "Standalone BS (p. 156), P&L (p. 157), CF (p. 160) in INR Crore (Continuing Operations P&L; Total PAT incl. Hotels discontinued INR 511.74 Cr was INR 20,421.97 Cr). "
                    "operating_profit = 25,632.12 + 34.39 - 3,529.76 = 22,136.75. "
                    "total_debt = borrowings (1.76 + 1.52) + leases (261.95 + 46.74)."
                ),
                source_name="ITC Limited Report and Accounts 2025 (ITC_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 156-160",
                source_url="https://itcportal.com/content/dam/itc-corporate/pdfs/report-and-accounts/ITC-Report-and-Accounts-2025.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ITC",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=74236.07,
                operating_profit=22582.90,
                finance_cost=36.35,
                profit_before_tax=26528.82,
                net_profit=20091.85,
                total_assets=84009.20,
                total_equity=67900.14,
                current_assets=39755.94,
                current_liabilities=13122.14,
                non_current_liabilities=2986.92,
                total_debt=156.75,
                operating_cash_flow=16751.01,
                capex=1788.64,
                source_page=156,
                notes=(
                    "Standalone BS (p. 156), P&L (p. 157), CF (p. 160) in INR Crore (Continuing Operations P&L; Total PAT incl. Hotels demerger discontinued INR 15,103.76 Cr was INR 35,195.61 Cr). "
                    "operating_profit = 26,000.86 (before exceptional credit INR 527.96 Cr) + 36.35 - 3,454.31 = 22,582.90. "
                    "total_debt = current borrowings (1.76) + leases (117.45 + 37.54)."
                ),
                source_name="ITC Limited Report and Accounts 2025 (ITC_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 156-160",
                source_url="https://itcportal.com/content/dam/itc-corporate/pdfs/report-and-accounts/ITC-Report-and-Accounts-2025.pdf",
            ),
            False,
        ),
        # --- HINDUNILVR (HINDUNILVR_FY2025_IAR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="HINDUNILVR",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=61896.0,
                operating_profit=13447.0,
                finance_cost=334.0,
                profit_before_tax=13926.0,
                net_profit=10282.0,
                total_assets=78499.0,
                total_equity=51423.0,
                current_assets=21324.0,
                current_liabilities=12879.0,
                non_current_liabilities=14197.0,
                total_debt=1484.0,
                operating_cash_flow=15469.0,
                capex=1477.0,
                source_page=368,
                notes=(
                    "Consolidated BS (pp. 368-369), P&L (p. 370), CF (p. 374) in INR Crore. "
                    "operating_profit = 13,924 (before equity-accounted JV & exceptional items) + 334 - 811 = 13,447. "
                    "total_debt = current borrowings (13) + leases (1,106 + 365); capex = PPE (1,468) + intangibles (9)."
                ),
                source_name="Hindustan Unilever Limited Integrated Annual Report 2024-25 (HINDUNILVR_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 368-374",
                source_url="https://www.hul.co.in/files/hul-integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HINDUNILVR",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=63121.0,
                operating_profit=13496.0,
                finance_cost=395.0,
                profit_before_tax=14415.0,
                net_profit=10671.0,
                total_assets=79880.0,
                total_equity=49609.0,
                current_assets=22051.0,
                current_liabilities=16537.0,
                non_current_liabilities=13734.0,
                total_debt=1648.0,
                operating_cash_flow=11886.0,
                capex=1275.0,
                source_page=368,
                notes=(
                    "Consolidated BS (pp. 368-369), P&L (p. 370), CF (p. 374) in INR Crore. "
                    "operating_profit = 14,118 + 395 - 1,017 = 13,496. "
                    "total_debt = current borrowings (1) + leases (1,243 + 404); capex = PPE (1,254) + intangibles (21)."
                ),
                source_name="Hindustan Unilever Limited Integrated Annual Report 2024-25 (HINDUNILVR_FY2025_IAR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 368-374",
                source_url="https://www.hul.co.in/files/hul-integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HINDUNILVR",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=60469.0,
                operating_profit=13093.0,
                finance_cost=302.0,
                profit_before_tax=13675.0,
                net_profit=10114.0,
                total_assets=77076.0,
                total_equity=50973.0,
                current_assets=20296.0,
                current_liabilities=12403.0,
                non_current_liabilities=13700.0,
                total_debt=1374.0,
                operating_cash_flow=14884.0,
                capex=1318.0,
                source_page=286,
                notes=(
                    "Standalone BS (pp. 286-287), P&L (p. 288), CF (p. 292) in INR Crore. "
                    "operating_profit = 13,764 (before exceptional charge INR 89 Cr) + 302 - 973 = 13,093. "
                    "total_debt reflects Ind AS 116 lease liabilities (1,034 + 340); capex = PPE (1,309) + intangibles (9)."
                ),
                source_name="Hindustan Unilever Limited Integrated Annual Report 2024-25 (HINDUNILVR_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 286-292",
                source_url="https://www.hul.co.in/files/hul-integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="HINDUNILVR",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=61469.0,
                operating_profit=13065.0,
                finance_cost=364.0,
                profit_before_tax=14300.0,
                net_profit=10644.0,
                total_assets=78313.0,
                total_equity=49153.0,
                current_assets=20899.0,
                current_liabilities=15672.0,
                non_current_liabilities=13488.0,
                total_debt=1537.0,
                operating_cash_flow=11606.0,
                capex=1149.0,
                source_page=286,
                notes=(
                    "Standalone BS (pp. 286-287), P&L (p. 288), CF (p. 292) in INR Crore. "
                    "operating_profit = 13,878 (before exceptional credit INR 422 Cr) + 364 - 1,177 = 13,065. "
                    "total_debt reflects Ind AS 116 lease liabilities (1,157 + 380); capex = PPE (1,128) + intangibles (21)."
                ),
                source_name="Hindustan Unilever Limited Integrated Annual Report 2024-25 (HINDUNILVR_FY2025_IAR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 286-292",
                source_url="https://www.hul.co.in/files/hul-integrated-annual-report-2024-25.pdf",
            ),
            False,
        ),
        # --- NESTLEIND (NESTLEIND_FY2025_AR.pdf, FY2025 & FY2026, INR Million normalized /10 to INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="NESTLEIND",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=202015.6,
                operating_profit=42296.6,
                finance_cost=1360.0,
                profit_before_tax=43161.2,
                net_profit=32075.9,
                total_assets=121933.2,
                total_equity=40102.1,
                current_assets=37341.6,
                current_liabilities=46853.5,
                non_current_liabilities=34977.6,
                total_debt=11668.5,
                operating_cash_flow=29345.3,
                capex=20086.4,
                source_page=118,
                notes=(
                    "Consolidated BS (p. 118), P&L (p. 119), CF (p. 120) from FY2025-26 AR in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 41,566.5 + 1,360.0 - 629.9 = 42,296.6 (Reported EBITDA INR 47,695.8M). "
                    "total_debt = borrowings (224.8 + 7,308.6) + leases (3,415.3 + 719.8)."
                ),
                source_name="Nestlé India Limited Annual Report 2025-26 (NESTLEIND_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY25) — PDF pp. 118-120",
                source_url="https://www.nestle.in/sites/g/files/pydnoa451/files/2026-06/AnnualReport2025-26andAGMNotice.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NESTLEIND",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=231546.0,
                operating_profit=46068.3,
                finance_cost=1583.1,
                profit_before_tax=45641.3,
                net_profit=34990.8,
                total_assets=131824.9,
                total_equity=51569.7,
                current_assets=45904.7,
                current_liabilities=47612.3,
                non_current_liabilities=32642.9,
                total_debt=4441.6,
                operating_cash_flow=50475.6,
                capex=8297.0,
                source_page=118,
                notes=(
                    "Consolidated BS (p. 118), P&L (p. 119), CF (p. 120) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 44,888.7 + 1,583.1 - 403.5 = 46,068.3 (Reported EBITDA INR 53,060.6M). "
                    "total_debt = borrowings (202.9 + 41.5) + leases (3,375.3 + 821.9)."
                ),
                source_name="Nestlé India Limited Annual Report 2025-26 (NESTLEIND_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY26) — PDF pp. 118-120",
                source_url="https://www.nestle.in/sites/g/files/pydnoa451/files/2026-06/AnnualReport2025-26andAGMNotice.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NESTLEIND",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=202015.6,
                operating_profit=42296.6,
                finance_cost=1360.0,
                profit_before_tax=44474.7,
                net_profit=33145.0,
                total_assets=123238.9,
                total_equity=41171.5,
                current_assets=37341.6,
                current_liabilities=46853.5,
                non_current_liabilities=35213.9,
                total_debt=11668.5,
                operating_cash_flow=29345.3,
                capex=20086.4,
                source_page=60,
                notes=(
                    "Standalone BS (p. 60), P&L (p. 61), CF (p. 62) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 41,566.5 + 1,360.0 - 629.9 = 42,296.6. "
                    "total_debt = borrowings (224.8 + 7,308.6) + leases (3,415.3 + 719.8)."
                ),
                source_name="Nestlé India Limited Annual Report 2025-26 (NESTLEIND_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY25) — PDF pp. 60-62",
                source_url="https://www.nestle.in/sites/g/files/pydnoa451/files/2026-06/AnnualReport2025-26andAGMNotice.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="NESTLEIND",
                fiscal_year="FY2026",
                fiscal_year_end="2026-03-31",
                reporting_period="Year ended March 31, 2026",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_MILLION",
                original_unit="INR_MILLION",
                revenue=231546.0,
                operating_profit=46068.3,
                finance_cost=1583.1,
                profit_before_tax=46096.5,
                net_profit=35446.0,
                total_assets=133571.7,
                total_equity=53092.4,
                current_assets=45904.7,
                current_liabilities=47612.3,
                non_current_liabilities=32867.0,
                total_debt=4441.6,
                operating_cash_flow=50475.6,
                capex=8297.0,
                source_page=60,
                notes=(
                    "Standalone BS (p. 60), P&L (p. 61), CF (p. 62) in INR Million normalized /10 to INR Crore. "
                    "operating_profit = 44,888.7 + 1,583.1 - 403.5 = 46,068.3. "
                    "total_debt = borrowings (202.9 + 41.5) + leases (3,375.3 + 821.9)."
                ),
                source_name="Nestlé India Limited Annual Report 2025-26 (NESTLEIND_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY26) — PDF pp. 60-62",
                source_url="https://www.nestle.in/sites/g/files/pydnoa451/files/2026-06/AnnualReport2025-26andAGMNotice.pdf",
            ),
            False,
        ),
        # --- ASIANPAINT (ASIANPAINT_FY2025_IAR_BSE.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="ASIANPAINT",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=35494.73,
                operating_profit=6731.98,
                finance_cost=205.17,
                profit_before_tax=7347.77,
                net_profit=5557.69,
                total_assets=29924.09,
                total_equity=19423.68,
                current_assets=17537.06,
                current_liabilities=8500.96,
                non_current_liabilities=1999.45,
                total_debt=2474.38,
                operating_cash_flow=6103.60,
                capex=2199.01,
                source_page=223,
                notes=(
                    "Consolidated BS (p. 223), P&L (p. 224), CF (p. 226) in INR Crore. "
                    "revenue = 35,248.88 + 133.24 + 112.61; operating_profit = 7,214.77 + 205.17 - 687.96 = 6,731.98. "
                    "Owners PAT INR 5,460.23 Cr; total_debt = borrowings (54.38 + 1,052.76) + leases (1,095.29 + 271.95)."
                ),
                source_name="Asian Paints Limited Integrated Annual Report 2024-25 (ASIANPAINT_FY2025_IAR_BSE.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 223-226",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/5703f4ea-cc29-49c6-9ec2-df459801eb50.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ASIANPAINT",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=33905.62,
                operating_profit=4979.87,
                finance_cost=227.02,
                profit_before_tax=5103.07,
                net_profit=3709.71,
                total_assets=30371.37,
                total_equity=20059.05,
                current_assets=16991.68,
                current_liabilities=8141.23,
                non_current_liabilities=2171.09,
                total_debt=2290.29,
                operating_cash_flow=4423.96,
                capex=1805.32,
                source_page=223,
                notes=(
                    "Consolidated BS (p. 223), P&L (p. 224), CF (p. 226) in INR Crore. "
                    "revenue = 33,626.82 + 170.54 + 108.26; operating_profit = 5,325.46 + 227.02 - 572.61 = 4,979.87. "
                    "Owners PAT INR 3,667.23 Cr; total_debt = borrowings (259.62 + 604.13) + leases (1,123.30 + 303.24)."
                ),
                source_name="Asian Paints Limited Integrated Annual Report 2024-25 (ASIANPAINT_FY2025_IAR_BSE.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 223-226",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/5703f4ea-cc29-49c6-9ec2-df459801eb50.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ASIANPAINT",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=31226.98,
                operating_profit=6300.89,
                finance_cost=124.09,
                profit_before_tax=6998.72,
                net_profit=5315.01,
                total_assets=26035.64,
                total_equity=18288.66,
                current_assets=14714.18,
                current_liabilities=6400.75,
                non_current_liabilities=1346.23,
                total_debt=1280.23,
                operating_cash_flow=5757.40,
                capex=1986.45,
                source_page=178,
                notes=(
                    "Standalone BS & P&L (p. 178), CF (p. 179) in INR Crore. "
                    "revenue = 30,988.16 + 105.67 + 133.15; operating_profit = 6,998.72 + 124.09 - 821.92 = 6,300.89. "
                    "total_debt = borrowings (35.58 + 117.27) + leases (893.87 + 233.51)."
                ),
                source_name="Asian Paints Limited Integrated Annual Report 2024-25 (ASIANPAINT_FY2025_IAR_BSE.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 178-179",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/5703f4ea-cc29-49c6-9ec2-df459801eb50.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="ASIANPAINT",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=29552.65,
                operating_profit=4650.43,
                finance_cost=143.77,
                profit_before_tax=4897.18,
                net_profit=3584.88,
                total_assets=26653.11,
                total_equity=18983.48,
                current_assets=14287.94,
                current_liabilities=6216.20,
                non_current_liabilities=1453.43,
                total_debt=1198.82,
                operating_cash_flow=4165.76,
                capex=1048.25,
                source_page=178,
                notes=(
                    "Standalone BS & P&L (p. 178), CF (p. 179) in INR Crore. "
                    "revenue = 29,270.69 + 150.42 + 131.54; operating_profit = 5,276.81 + 143.77 - 770.15 = 4,650.43. "
                    "total_debt = borrowings (37.25 + 2.15) + leases (900.80 + 258.62)."
                ),
                source_name="Asian Paints Limited Integrated Annual Report 2024-25 (ASIANPAINT_FY2025_IAR_BSE.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 178-179",
                source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/5703f4ea-cc29-49c6-9ec2-df459801eb50.pdf",
            ),
            False,
        ),
    ]


def get_extended_fmcg_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="ITC-2025-05-22-FY25-RESULTS",
            symbol="ITC",
            announced_date="2025-05-22",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "ITC reported FY25 Consolidated Continuing Operations revenue of INR 81,612.78 crore (up 10.5% YoY) "
                "and Continuing Operations PAT of INR 20,036.47 crore; total Group PAT including the Hotels business demerger gain was INR 35,052.48 crore."
            ),
            fiscal_year="FY2025",
            source_name="ITC Limited Report and Accounts 2025",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 22, 2025",
            source_url="https://itcportal.com/content/dam/itc-corporate/pdfs/report-and-accounts/ITC-Report-and-Accounts-2025.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="HINDUNILVR-2025-04-24-FY25-RESULTS",
            symbol="HINDUNILVR",
            announced_date="2025-04-24",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Hindustan Unilever reported FY25 Consolidated revenue of INR 63,121 crore and net profit of INR 10,671 crore "
                "(up 3.8% YoY) with operating cash flow of INR 11,886 crore."
            ),
            fiscal_year="FY2025",
            source_name="Hindustan Unilever Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 24, 2025",
            source_url="https://www.hul.co.in/files/hul-integrated-annual-report-2024-25.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="NESTLEIND-2026-04-21-FY26-RESULTS",
            symbol="NESTLEIND",
            announced_date="2026-04-21",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2025-26",
            summary=(
                "Nestlé India reported FY26 Consolidated revenue of INR 23,154.6 crore (up 14.6% YoY) "
                "and Consolidated net profit of INR 3,499.1 crore (up 9.1% YoY) with operating cash flow of INR 5,047.6 crore."
            ),
            fiscal_year="FY2026",
            source_name="Nestlé India Annual Report 2025-26",
            document_reference="Audited Consolidated & Standalone Financial Statements — April 21, 2026",
            source_url="https://www.nestle.in/sites/g/files/pydnoa451/files/2026-06/AnnualReport2025-26andAGMNotice.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="ASIANPAINT-2025-05-08-FY25-RESULTS",
            symbol="ASIANPAINT",
            announced_date="2025-05-08",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Asian Paints reported FY25 Consolidated revenue of INR 33,905.62 crore and net profit of INR 3,709.71 crore "
                "(owners share INR 3,667.23 crore) with operating cash flow of INR 4,423.96 crore."
            ),
            fiscal_year="FY2025",
            source_name="Asian Paints Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 8, 2025",
            source_url="https://www.bseindia.com/xml-data/corpfiling/AttachHis/5703f4ea-cc29-49c6-9ec2-df459801eb50.pdf",
        ),
    ]


def get_extended_metals_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return verified Metals & Manufacturing sector records (TATASTEEL, JSWSTEEL, LT)."""
    return [
        # --- TATASTEEL (TATASTEEL_FY2025_IAR_full.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="TATASTEEL",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=229170.78,
                operating_profit=12423.74,
                finance_cost=7507.57,
                profit_before_tax=-1147.04,
                net_profit=-4909.61,
                total_assets=273423.50,
                total_equity=92432.74,
                current_assets=70503.59,
                current_liabilities=98403.48,
                non_current_liabilities=82587.28,
                total_debt=87082.12,
                operating_cash_flow=20300.67,
                capex=18206.60,
                source_page=404,
                notes=(
                    "Consolidated BS (pp. 404-405), P&L (pp. 406-407), CF (p. 410) in INR Crore. "
                    "operating_profit before JV/associates loss (INR 57.98 Cr), exceptional items (INR 7,814.08 Cr) & Other Income (INR 1,808.85 Cr): 6,667.04 + 57.98 + 7,507.57 - 1,808.85 = 12,423.74. "
                    "Owners net loss INR 4,437.44 Cr (total net loss INR 4,909.61 Cr); total_debt = borrowings (51,576.73 + 29,997.19) + leases (4,538.70 + 969.50)."
                ),
                source_name="Tata Steel Limited Integrated Annual Report 2024-25 (TATASTEEL_FY2025_IAR_full.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 404-410",
                source_url="https://www.tatasteel.com/investors/integrated-report-annual-accounts/",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TATASTEEL",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=218542.51,
                operating_profit=14877.12,
                finance_cost=7340.95,
                profit_before_tax=8412.87,
                net_profit=3173.78,
                total_assets=279394.80,
                total_equity=91352.78,
                current_assets=68391.54,
                current_liabilities=86093.55,
                non_current_liabilities=101948.47,
                total_debt=94801.05,
                operating_cash_flow=23511.81,
                capex=15670.52,
                source_page=404,
                notes=(
                    "Consolidated BS (pp. 404-405), P&L (pp. 406-407), CF (p. 410) in INR Crore. "
                    "operating_profit = 9,267.51 - 190.81 (JVs/associates) + 7,340.95 - 1,540.53 = 14,877.12. "
                    "Owners PAT INR 3,420.51 Cr (total PAT INR 3,173.78 Cr); total_debt = borrowings (68,551.81 + 20,412.00) + leases (4,832.71 + 1,004.53)."
                ),
                source_name="Tata Steel Limited Integrated Annual Report 2024-25 (TATASTEEL_FY2025_IAR_full.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 404-410",
                source_url="https://www.tatasteel.com/investors/integrated-report-annual-accounts/",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TATASTEEL",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=140932.65,
                operating_profit=23979.76,
                finance_cost=4100.52,
                profit_before_tax=19504.71,
                net_profit=15661.85,
                total_assets=247926.35,
                total_equity=141229.47,
                current_assets=37023.06,
                current_liabilities=49894.44,
                non_current_liabilities=56802.44,
                total_debt=43836.83,
                operating_cash_flow=27324.93,
                capex=10876.23,
                source_page=280,
                notes=(
                    "Standalone BS (p. 280), P&L (p. 281), CF (p. 284) in INR Crore. "
                    "operating_profit = 22,992.73 (before exceptional loss INR 3,488.02 Cr) + 4,100.52 - 3,113.49 = 23,979.76. "
                    "total_debt = borrowings (36,715.91 + 3,841.52) + leases (2,746.91 + 532.49)."
                ),
                source_name="Tata Steel Limited Integrated Annual Report 2024-25 (TATASTEEL_FY2025_IAR_full.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 280-284",
                source_url="https://www.tatasteel.com/investors/integrated-report-annual-accounts/",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="TATASTEEL",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=132516.66,
                operating_profit=21612.33,
                finance_cost=4238.35,
                profit_before_tax=18718.84,
                net_profit=13969.70,
                total_assets=254132.74,
                total_equity=126731.94,
                current_assets=33702.90,
                current_liabilities=54482.92,
                non_current_liabilities=72917.88,
                total_debt=63223.39,
                operating_cash_flow=23879.91,
                capex=11105.71,
                source_page=280,
                notes=(
                    "Standalone BS (p. 280), P&L (p. 281), CF (p. 284) in INR Crore. "
                    "operating_profit = 19,620.88 (before exceptional loss INR 902.04 Cr) + 4,238.35 - 2,246.90 = 21,612.33. "
                    "total_debt = borrowings (51,040.98 + 8,640.44) + leases (3,177.06 + 364.91)."
                ),
                source_name="Tata Steel Limited Integrated Annual Report 2024-25 (TATASTEEL_FY2025_IAR_full.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 280-284",
                source_url="https://www.tatasteel.com/investors/integrated-report-annual-accounts/",
            ),
            False,
        ),
        # --- JSWSTEEL (JSWSTEEL_FY2025_IR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="JSWSTEEL",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=175006.0,
                operating_profit=20064.0,
                finance_cost=8105.0,
                profit_before_tax=13380.0,
                net_profit=8973.0,
                total_assets=228198.0,
                total_equity=79776.0,
                current_assets=64534.0,
                current_liabilities=66065.0,
                non_current_liabilities=82357.0,
                total_debt=87984.0,
                operating_cash_flow=12078.0,
                capex=15801.0,
                source_page=277,
                notes=(
                    "Consolidated BS & P&L (p. 277), CF (p. 279) in INR Crore. "
                    "operating_profit = 12,963 (before associates & exceptional items) + 8,105 - 1,004 = 20,064. "
                    "Owners PAT INR 8,812 Cr (total INR 8,973 Cr); total_debt = borrowings (67,354 + 18,221) + leases (2,060 + 349)."
                ),
                source_name="JSW Steel Limited Integrated Report 2024-25 (JSWSTEEL_FY2025_IR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 277-279",
                source_url="https://www.jswsteel.in/jsw-steel-annual-report-2024-25/pdf/JSW-Steel-IR2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="JSWSTEEL",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=168824.0,
                operating_profit=13595.0,
                finance_cost=8412.0,
                profit_before_tax=5077.0,
                net_profit=3491.0,
                total_assets=240742.0,
                total_equity=81666.0,
                current_assets=70736.0,
                current_liabilities=60626.0,
                non_current_liabilities=98450.0,
                total_debt=98752.0,
                operating_cash_flow=20899.0,
                capex=12694.0,
                source_page=277,
                notes=(
                    "Consolidated BS & P&L (p. 277), CF (p. 279) in INR Crore. "
                    "operating_profit = 5,877 (before associates & exceptional items) + 8,412 - 694 = 13,595. "
                    "Owners PAT INR 3,504 Cr (total INR 3,491 Cr); total_debt = borrowings (81,983 + 13,974) + leases (2,399 + 396)."
                ),
                source_name="JSW Steel Limited Integrated Report 2024-25 (JSWSTEEL_FY2025_IR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 277-279",
                source_url="https://www.jswsteel.in/jsw-steel-annual-report-2024-25/pdf/JSW-Steel-IR2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="JSWSTEEL",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=135180.0,
                operating_profit=16545.0,
                finance_cost=6108.0,
                profit_before_tax=12102.0,
                net_profit=8041.0,
                total_assets=185438.0,
                total_equity=75283.0,
                current_assets=43094.0,
                current_liabilities=49454.0,
                non_current_liabilities=60701.0,
                total_debt=61180.0,
                operating_cash_flow=5449.0,
                capex=5244.0,
                source_page=219,
                notes=(
                    "Standalone BS & P&L (p. 219), CF (p. 220) in INR Crore. "
                    "operating_profit = 12,141 (before exceptional item INR 39 Cr) + 6,108 - 1,704 = 16,545. "
                    "total_debt = borrowings (47,241 + 11,582) + leases (1,974 + 383)."
                ),
                source_name="JSW Steel Limited Integrated Report 2024-25 (JSWSTEEL_FY2025_IR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 219-220",
                source_url="https://www.jswsteel.in/jsw-steel-annual-report-2024-25/pdf/JSW-Steel-IR2024-25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="JSWSTEEL",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=127702.0,
                operating_profit=12468.0,
                finance_cost=6486.0,
                profit_before_tax=6543.0,
                net_profit=5837.0,
                total_assets=192261.0,
                total_equity=79839.0,
                current_assets=46344.0,
                current_liabilities=43608.0,
                non_current_liabilities=68814.0,
                total_debt=68370.0,
                operating_cash_flow=16891.0,
                capex=6654.0,
                source_page=219,
                notes=(
                    "Standalone BS & P&L (p. 219), CF (p. 220) in INR Crore. "
                    "operating_profit = 7,847 (before exceptional item INR 1,304 Cr) + 6,486 - 1,865 = 12,468. "
                    "total_debt = borrowings (55,919 + 9,576) + leases (2,428 + 447)."
                ),
                source_name="JSW Steel Limited Integrated Report 2024-25 (JSWSTEEL_FY2025_IR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 219-220",
                source_url="https://www.jswsteel.in/jsw-steel-annual-report-2024-25/pdf/JSW-Steel-IR2024-25.pdf",
            ),
            False,
        ),
        # --- LT (LT_FY2025_AR.pdf, INR Crore) ---
        (
            FinancialStatementRecord(
                symbol="LT",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=221112.91,
                operating_profit=19811.32,
                finance_cost=3545.85,
                profit_before_tax=20517.11,
                net_profit=15547.10,
                total_assets=340135.97,
                total_equity=102549.66,
                current_assets=217583.24,
                current_liabilities=177109.46,
                non_current_liabilities=60476.85,
                total_debt=116322.22,
                operating_cash_flow=18266.28,
                capex=4516.53,
                source_page=590,
                notes=(
                    "Consolidated BS (pp. 590-591), P&L (pp. 592-593), CF (pp. 596-597) in INR Crore. "
                    "operating_profit = 20,423.50 (before exceptional gain INR 114.44 Cr) + 3,545.85 - 4,158.03 = 19,811.32 (excludes financial services interest expense classified inside operating expenses). "
                    "Owners PAT INR 13,059.11 Cr (total INR 15,547.10 Cr); total_debt = borrowings (56,506.97 + 27,834.27 + 29,698.53 current maturities) + leases (1,734.78 + 547.67)."
                ),
                source_name="Larsen & Toubro Limited Integrated Annual Report 2024-25 (LT_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (Comparative FY24) — PDF pp. 590-597",
                source_url="https://www.lnt.in/LTReport2025/pdf/L&T_AR25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="LT",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="consolidated",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=255734.45,
                operating_profit=22313.56,
                finance_cost=3334.37,
                profit_before_tax=23578.79,
                net_profit=17673.33,
                total_assets=379524.10,
                total_equity=115403.68,
                current_assets=245184.27,
                current_liabilities=201970.90,
                non_current_liabilities=62149.52,
                total_debt=132408.92,
                operating_cash_flow=9160.71,
                capex=4418.83,
                source_page=590,
                notes=(
                    "Consolidated BS (pp. 590-591), P&L (pp. 592-593), CF (pp. 596-597) in INR Crore. "
                    "operating_profit = 23,104.01 (before exceptional gain INR 474.78 Cr) + 3,334.37 - 4,124.82 = 22,313.56. "
                    "Owners PAT INR 15,037.11 Cr (total INR 17,673.33 Cr); total_debt = borrowings (57,503.34 + 35,861.30 + 36,194.70 current maturities) + leases (2,265.24 + 584.34)."
                ),
                source_name="Larsen & Toubro Limited Integrated Annual Report 2024-25 (LT_FY2025_AR.pdf)",
                document_reference="Consolidated Financial Statements (FY25) — PDF pp. 590-597",
                source_url="https://www.lnt.in/LTReport2025/pdf/L&T_AR25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="LT",
                fiscal_year="FY2024",
                fiscal_year_end="2024-03-31",
                reporting_period="Year ended March 31, 2024",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=126233.36,
                operating_profit=7976.11,
                finance_cost=2405.83,
                profit_before_tax=11347.97,
                net_profit=9331.41,
                total_assets=175764.06,
                total_equity=64516.10,
                current_assets=123942.06,
                current_liabilities=98402.66,
                non_current_liabilities=12845.30,
                total_debt=22811.61,
                operating_cash_flow=8297.47,
                capex=2920.14,
                source_page=454,
                notes=(
                    "Standalone BS (pp. 454-455), P&L (p. 456), CF (p. 460) in INR Crore. "
                    "operating_profit = 10,899.98 (before exceptional gain INR 586.47 Cr) + 2,405.83 - 5,329.70 = 7,976.11. "
                    "total_debt = borrowings (11,931.14 + 4,864.65 + 5,744.68 current maturities) + leases (112.25 + 158.89)."
                ),
                source_name="Larsen & Toubro Limited Integrated Annual Report 2024-25 (LT_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (Comparative FY24) — PDF pp. 454-460",
                source_url="https://www.lnt.in/LTReport2025/pdf/L&T_AR25.pdf",
            ),
            False,
        ),
        (
            FinancialStatementRecord(
                symbol="LT",
                fiscal_year="FY2025",
                fiscal_year_end="2025-03-31",
                reporting_period="Year ended March 31, 2025",
                statement_type="standalone",
                accounting_standard="Ind AS",
                currency_unit="INR_CRORE",
                original_unit="INR_CRORE",
                revenue=142509.01,
                operating_profit=9625.23,
                finance_cost=2195.46,
                profit_before_tax=13573.76,
                net_profit=10870.72,
                total_assets=186416.35,
                total_equity=71895.84,
                current_assets=132415.12,
                current_liabilities=104109.06,
                non_current_liabilities=10411.45,
                total_debt=22295.25,
                operating_cash_flow=12723.98,
                capex=2725.01,
                source_page=454,
                notes=(
                    "Standalone BS (pp. 454-455), P&L (p. 456), CF (p. 460) in INR Crore. "
                    "operating_profit = 13,098.98 (before exceptional gain INR 474.78 Cr) + 2,195.46 - 5,669.21 = 9,625.23. "
                    "total_debt = borrowings (9,286.00 + 3,743.58 + 8,905.30 current maturities) + leases (198.19 + 162.18)."
                ),
                source_name="Larsen & Toubro Limited Integrated Annual Report 2024-25 (LT_FY2025_AR.pdf)",
                document_reference="Standalone Financial Statements (FY25) — PDF pp. 454-460",
                source_url="https://www.lnt.in/LTReport2025/pdf/L&T_AR25.pdf",
            ),
            False,
        ),
    ]


def get_extended_metals_announcements() -> List[CompanyAnnouncement]:
    return [
        CompanyAnnouncement(
            announcement_id="TATASTEEL-2025-05-12-FY25-RESULTS",
            symbol="TATASTEEL",
            announced_date="2025-05-12",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Tata Steel reported FY25 Consolidated revenue of INR 2,18,542.51 crore and returned to Consolidated net profit "
                "of INR 3,173.78 crore (owners share INR 3,420.51 crore) with operating cash flow of INR 23,511.81 crore."
            ),
            fiscal_year="FY2025",
            source_name="Tata Steel Limited Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 12, 2025",
            source_url="https://www.tatasteel.com/investors/integrated-report-annual-accounts/",
        ),
        CompanyAnnouncement(
            announcement_id="JSWSTEEL-2025-05-23-FY25-RESULTS",
            symbol="JSWSTEEL",
            announced_date="2025-05-23",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "JSW Steel reported FY25 Consolidated revenue of INR 1,68,824 crore and Consolidated PAT of INR 3,491 crore "
                "(owners share INR 3,504 crore) while operating cash flow rose 73.0% YoY to INR 20,899 crore."
            ),
            fiscal_year="FY2025",
            source_name="JSW Steel Limited Integrated Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 23, 2025",
            source_url="https://www.jswsteel.in/jsw-steel-annual-report-2024-25/pdf/JSW-Steel-IR2024-25.pdf",
        ),
        CompanyAnnouncement(
            announcement_id="LT-2025-05-08-FY25-RESULTS",
            symbol="LT",
            announced_date="2025-05-08",
            category="Annual Report & Financial Results",
            title="Audited Consolidated & Standalone Financial Results for FY2024-25",
            summary=(
                "Larsen & Toubro reported FY25 Consolidated revenue of INR 2,55,734.45 crore (up 15.7% YoY) "
                "and Consolidated PAT of INR 17,673.33 crore (owners share INR 15,037.11 crore, up 15.1% YoY)."
            ),
            fiscal_year="FY2025",
            source_name="Larsen & Toubro Integrated Annual Report 2024-25",
            document_reference="Audited Consolidated & Standalone Financial Statements — May 8, 2025",
            source_url="https://www.lnt.in/LTReport2025/pdf/L&T_AR25.pdf",
        ),
    ]


def get_all_extended_statements() -> List[Tuple[FinancialStatementRecord, bool]]:
    """Return all verified financial statement tuples for the 26 remaining listed companies."""
    return (
        get_extended_banking_statements()
        + get_extended_it_statements()
        + get_extended_energy_statements()
        + get_extended_auto_statements()
        + get_extended_pharma_statements()
        + get_extended_fmcg_statements()
        + get_extended_metals_statements()
    )


def get_all_extended_announcements() -> List[CompanyAnnouncement]:
    """Return verified annual-report result announcements for the 26 remaining listed companies."""
    return (
        get_extended_banking_announcements()
        + get_extended_it_announcements()
        + get_extended_energy_announcements()
        + get_extended_auto_announcements()
        + get_extended_pharma_announcements()
        + get_extended_fmcg_announcements()
        + get_extended_metals_announcements()
    )


def seed_extended_companies(db) -> None:
    """Idempotently ingest validated extended financial statements & announcements into ``db``."""
    for stmt, is_bank in get_all_extended_statements():
        outcome = db.ingest_financial_statement_validated(
            stmt,
            is_banking_entity=is_bank,
            source_unit=stmt.original_unit or stmt.currency_unit,
        )
        if outcome.status != "verified":
            raise ValueError(
                f"Extended statement validation failed for {stmt.symbol} {stmt.fiscal_year} "
                f"{stmt.statement_type}: status={outcome.status}, issues={outcome.issues}"
            )
    for ann in get_all_extended_announcements():
        db.upsert_announcement(ann)

