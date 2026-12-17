import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

test('AnswerPanel, CompanyProse, and SafeMarkdown render clean HTML without raw Markdown or unsafe HTML', async () => {
  const vite = await createServer({
    server: { middlewareMode: true },
    appType: 'custom',
    logLevel: 'silent',
  });

  try {
    const answerMod = await vite.ssrLoadModule('/src/components/answer/AnswerPanel.tsx');
    const companyMod = await vite.ssrLoadModule('/src/components/company/CompanyProse.tsx');
    const reportMod = await vite.ssrLoadModule('/src/components/company/IntelligenceReportPanel.tsx');
    const sourceMod = await vite.ssrLoadModule('/src/components/company/CompanySourceCard.tsx');

    const { AnswerPanel } = answerMod;
    const { CompanyProse } = companyMod;
    const { IntelligenceReportPanel } = reportMod;
    const { CompanySourceCard } = sourceMod;

    assert.equal(typeof IntelligenceReportPanel, 'function');

    // 1. Verify Regulatory AnswerPanel renders headings, bold, nested lists, links, and [1] citations safely
    const regHtml = renderToStaticMarkup(
      React.createElement(AnswerPanel, {
        response: {
          question: 'What documents does a bank need?',
          answer:
            '### Simple answer\n' +
            '**Identity check [Citation: c1]:** Provide one *Officially Valid Document* such as a passport.\n\n' +
            '### What this means\n' +
            'Read more on [RBI Portal](https://www.rbi.org.in) or avoid [trap](javascript:alert(1)).\n\n' +
            '### What you need to know\n' +
            '- Bring **PAN** or `e-PAN` [Citation: c1]\n' +
            '  - Keep address proof updated\n' +
            '1. Submit application\n' +
            '2. Receive confirmation\n\n' +
            '<script>alert(1)</script>',
          citations: [
            {
              chunk_id: 'c1',
              doc_id: 'rbi_kyc_2025',
              regulator: 'RBI',
              title: 'RBI KYC Directions 2025',
              reference_number: 'RBI/DOR/2025-26/169',
              section_path: 'Chapter IV',
              clause: '15',
              page_start: 14,
              page_end: 15,
              status: 'active',
              is_valid: true,
              validation_errors: [],
            },
          ],
          abstained: false,
          abstention_reason: null,
          is_fully_verified: true,
          citation_validation: null,
          retrieved_chunk_ids: ['c1'],
          warnings: [],
          model_name: 'gemini-3.5-flash',
        },
      }),
    );

    assert.ok(!regHtml.includes('### '), 'No raw ### heading tokens should render');
    assert.ok(!regHtml.includes('**'), 'No raw ** bold tokens should render');
    assert.ok(!regHtml.includes('<script>alert(1)</script>'), 'Raw script tag must stay escaped');
    assert.ok(regHtml.includes('&lt;script&gt;alert(1)&lt;/script&gt;'));
    assert.ok(!regHtml.includes('javascript:alert(1)'), 'Unsafe javascript: URL must not render');
    assert.ok(!regHtml.includes('>Simple answer<'), 'Simple answer heading must stay hidden');
    assert.ok(!regHtml.includes('>What this means<'), 'What this means heading must stay hidden');
    assert.ok(regHtml.includes('What you need to know'));
    assert.ok(regHtml.includes('<strong'));
    assert.ok(regHtml.includes('<em'));
    assert.ok(regHtml.includes('<code'));
    assert.ok(regHtml.includes('<ul'));
    assert.ok(regHtml.includes('<ol'));
    assert.ok(regHtml.includes('href="https://www.rbi.org.in"'));
    assert.ok(regHtml.includes('[1]</button>'));

    // 2. Verify CompanyProse renders Markdown & company page citations cleanly
    const compHtml = renderToStaticMarkup(
      React.createElement(CompanyProse, {
        text:
          '### Key takeaway\n' +
          'Revenue grew by **6.1%** to `₹162,990 crore` [Citation: infy_1].\n\n' +
          '- Operating cash flow remained strong [Citation: infy_1]',
        citations: [
          {
            chunk_id: 'infy_1',
            doc_id: 'infy_ar_2025',
            symbol: 'INFY',
            title: 'Infosys Integrated Annual Report 2024-25',
            fiscal_year: 'FY2025',
            section_path: 'MD&A',
            page_start: 42,
            page_end: 42,
            source_name: 'Infosys IR',
            is_valid: true,
          },
        ],
        onCitationClick: () => {},
      }),
    );

    assert.ok(compHtml.includes('<h4'));
    assert.ok(compHtml.includes('Key takeaway'));
    assert.ok(compHtml.includes('<strong'));
    assert.ok(compHtml.includes('6.1%'));
    assert.ok(compHtml.includes('<ul'));
    assert.ok(compHtml.includes('[1 · p.42]</button>'));
    assert.ok(!compHtml.includes('### '));
    assert.ok(!compHtml.includes('**'));

    // 3. Verify AnswerPanel renders exactly ONE historical warning when multiple withdrawn chunks are cited
    const repeatedWarnings = [
      "Cited chunk 'w1' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
      "Cited chunk 'w2' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
      "Cited chunk 'w3' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
    ];
    const withdrawnHtml = renderToStaticMarkup(
      React.createElement(AnswerPanel, {
        response: {
          question: 'What did the 2016 KYC rules say?',
          answer:
            'The **2016 KYC Direction** has been withdrawn [Citation: w1] [Citation: w2]. ' +
            'Current active rules are in the 2025 Directions [Citation: a1].',
          citations: [
            {
              chunk_id: 'w1',
              doc_id: 'rbi_kyc_md_2016_withdrawn',
              regulator: 'RBI',
              title: 'Master Direction - Know Your Customer (KYC) Direction, 2016',
              reference_number: 'RBI/DBR/2015-16/18',
              section_path: 'Chapter V',
              clause: '16',
              page_start: 18,
              page_end: 18,
              status: 'withdrawn',
              is_valid: true,
              validation_errors: [],
            },
            {
              chunk_id: 'w2',
              doc_id: 'rbi_kyc_md_2016_withdrawn',
              regulator: 'RBI',
              title: 'Master Direction - Know Your Customer (KYC) Direction, 2016',
              reference_number: 'RBI/DBR/2015-16/18',
              section_path: 'Chapter VI',
              clause: '24',
              page_start: 31,
              page_end: 31,
              status: 'withdrawn',
              is_valid: true,
              validation_errors: [],
            },
            {
              chunk_id: 'a1',
              doc_id: 'rbi_kyc_2025',
              regulator: 'RBI',
              title: 'Reserve Bank of India (Commercial Banks - KYC) Directions, 2025',
              reference_number: 'RBI/DOR/2025-26/169',
              section_path: 'Chapter III',
              clause: '17',
              page_start: 20,
              page_end: 20,
              status: 'active',
              is_valid: true,
              validation_errors: [],
            },
          ],
          abstained: false,
          abstention_reason: null,
          is_fully_verified: true,
          citation_validation: {
            total_citations: 3,
            valid_citations: 3,
            invalid_citations: 0,
            all_valid: true,
            is_fully_verified: true,
            hallucinated_chunk_ids: [],
            metadata_mismatches: [],
            withdrawn_warnings: repeatedWarnings,
          },
          retrieved_chunk_ids: ['w1', 'w2', 'a1'],
          warnings: repeatedWarnings,
          model_name: 'gemini-3.5-flash',
        },
      }),
    );

    const warningHeadingMatches = withdrawnHtml.match(/Withdrawn Document Warning/g) ?? [];
    assert.equal(warningHeadingMatches.length, 1, 'Expected exactly one withdrawn warning banner for 1 distinct withdrawn document');
    assert.equal((withdrawnHtml.match(/Cited chunk '/g) ?? []).length, 0, 'No raw per-chunk Notice banners should repeat');
    assert.ok(withdrawnHtml.includes('historical comparison only'));
    assert.ok(withdrawnHtml.includes('not a current regulation'));
    assert.ok(withdrawnHtml.includes('Replaced Rule (Historical)'));
    assert.ok(withdrawnHtml.includes('Active rule'));
    assert.ok(withdrawnHtml.includes('Page 18'));
    assert.ok(withdrawnHtml.includes('Page 31'));
    assert.ok(withdrawnHtml.includes('Page 20'));

    // 4. Verify CompanySourceCard renders native PDF page preview, bounded controls, open-full-PDF link, and keeps raw chunk text optional
    const sourceHtml = renderToStaticMarkup(
      React.createElement(CompanySourceCard, {
        anchorId: 'report-source-infy_22',
        citationLabel: '[1]',
        isExpanded: true,
        onToggle: () => {},
        chunk: {
          chunk_id: 'infy_22',
          parent_chunk_id: null,
          doc_id: 'INFY_FY2025_infosys_integrated_annual_report_2024_25',
          symbol: 'INFY',
          company_name: 'Infosys Limited',
          title: 'Infosys Integrated Annual Report 2024-25',
          doc_type: 'Annual Report',
          fiscal_year: 'FY2025',
          reporting_period: 'Year ended March 31, 2025',
          section_path: 'MD&A > Overview',
          page_start: 22,
          page_end: 30,
          chunk_type: 'parent',
          text: 'RAW_SERIALIZED_CHUNK_TEXT_ONLY_WHEN_EXPANDED',
          context_header: 'MD&A',
          full_content: 'RAW_SERIALIZED_CHUNK_TEXT_ONLY_WHEN_EXPANDED',
          parent_context: 'RAW_SERIALIZED_CHUNK_TEXT_ONLY_WHEN_EXPANDED',
          kv_evidence: [],
          er_evidence: [],
          currency: 'INR',
          unit: 'INR_CRORE',
          source_name: 'Infosys IR',
          document_reference: 'INFY-IAR-2025',
          source_url: null,
          bm25_score: 1.0,
          dense_score: 0.9,
          rrf_score: 0.03,
          final_score: 0.9,
        },
      }),
    );

    assert.ok(sourceHtml.includes('Page 22'));
    assert.ok(sourceHtml.includes('Cited range: pp. 22–30 (9 pages)'));
    assert.ok(sourceHtml.includes('/company/documents/INFY_FY2025_infosys_integrated_annual_report_2024_25/pages/22/preview'));
    assert.ok(sourceHtml.includes('href="/company/documents/INFY_FY2025_infosys_integrated_annual_report_2024_25/pdf#page=22"'));
    assert.ok(sourceHtml.includes('Text extracted from this page'));
    assert.ok(!sourceHtml.includes('RAW_SERIALIZED_CHUNK_TEXT_ONLY_WHEN_EXPANDED'), 'Raw chunk text must stay collapsed by default');

    // 5. Verify Company Analysis sections preserve headings while rendering zero "Step N" labels
    const searchMod = await vite.ssrLoadModule('/src/components/company/CompanySearchBar.tsx');
    const profileMod = await vite.ssrLoadModule('/src/components/company/CompanyProfileHeader.tsx');
    const trendsMod = await vite.ssrLoadModule('/src/components/company/FinancialTrendsPanel.tsx');
    const askMod = await vite.ssrLoadModule('/src/components/company/CompanyAskPanel.tsx');
    const docsMod = await vite.ssrLoadModule('/src/components/company/CompanyDocumentsPanel.tsx');

    const sectionsHtml = renderToStaticMarkup(
      React.createElement(
        React.Fragment,
        null,
        React.createElement(searchMod.CompanySearchBar, {
          selectedSymbol: 'INFY',
          onSelectCompany: () => {},
        }),
        React.createElement(profileMod.CompanyProfileHeader, {
          profile: {
            symbol: 'INFY',
            name: 'Infosys Limited',
            bse_code: '500209',
            isin: 'INE009A01021',
            sector: 'Information Technology',
            industry: 'IT Consulting & Software',
            headquarters: 'Bengaluru, India',
            overview: 'Global IT services and consulting company.',
            source_name: 'Infosys IR',
            document_reference: 'INFY-Profile',
          },
          availableDocuments: [],
        }),
        React.createElement(trendsMod.FinancialTrendsPanel, {
          financials: null,
          loading: false,
          error: null,
          statementType: 'consolidated',
          onChangeStatementType: () => {},
        }),
        React.createElement(askMod.CompanyAskPanel, {
          symbol: 'INFY',
          companyName: 'Infosys Limited',
          availableDocuments: [],
          fiscalYearsHint: ['FY2025'],
        }),
        React.createElement(IntelligenceReportPanel, {
          symbol: 'INFY',
          companyName: 'Infosys Limited',
          statementType: 'consolidated',
        }),
        React.createElement(docsMod.CompanyDocumentsPanel, {
          symbol: 'INFY',
          companyName: 'Infosys Limited',
          availableDocuments: [],
        }),
      ),
    );

    assert.ok(!/\bStep\s+\d+\b/i.test(sectionsHtml), 'No numbered Step labels should render in Company Analysis');
    assert.ok(sectionsHtml.includes('Find a Company'));
    assert.ok(sectionsHtml.includes('Infosys Limited'));
    assert.ok(sectionsHtml.includes('Financial Performance'));
    assert.ok(sectionsHtml.includes('Ask a Question About Infosys Limited'));
    assert.ok(sectionsHtml.includes('Company Summary'));
    assert.ok(sectionsHtml.includes('Official Sources'));

    // 6. Verify CompanyAiNotice renders a single compact notice for 429 (no Retry), 503 (with Retry), and 504 (with Retry)
    const noticeMod = await vite.ssrLoadModule('/src/components/company/CompanyAiNotice.tsx');
    const { CompanyAiNotice } = noticeMod;

    const notice429Html = renderToStaticMarkup(
      React.createElement(CompanyAiNotice, {
        error: '[429 QUOTA_EXHAUSTED] Gemini requests are temporarily paused during quota cooldown.',
        onRetry: () => {},
        retryLabel: 'Retry Answer',
      }),
    );
    assert.ok(notice429Html.includes('AI Usage Limit Reached Temporarily'));
    assert.ok(!notice429Html.includes('Retry Answer'), '429 quota cooldown should not show Retry button');

    const notice503Html = renderToStaticMarkup(
      React.createElement(CompanyAiNotice, {
        error: 'gemini-3.5-flash: [503 SERVICE_UNAVAILABLE] Model busy',
        onRetry: () => {},
        retryLabel: 'Retry Answer',
      }),
    );
    assert.ok(notice503Html.includes('AI Service Temporarily Unavailable'));
    assert.ok(notice503Html.includes('Retry Answer'));

    const notice504Html = renderToStaticMarkup(
      React.createElement(CompanyAiNotice, {
        error: 'gemini-3.5-flash: [504 TIMEOUT] Deadline expired',
        onRetry: () => {},
        retryLabel: 'Retry Summary',
      }),
    );
    assert.ok(notice504Html.includes('AI Explanation Timed Out'));
    assert.ok(notice504Html.includes('Retry Summary'));

    // 7. Verify CompanyDocumentsPanel omits "Indexed & searchable" / "Not yet indexed" and keeps HTTP error notes collapsed
    const infyDocsHtml = renderToStaticMarkup(
      React.createElement(docsMod.CompanyDocumentsPanel, {
        symbol: 'INFY',
        companyName: 'Infosys Limited',
        availableDocuments: [
          {
            doc_id: 'INFY_FY2025_infosys_integrated_annual_report_2024_25',
            symbol: 'INFY',
            title: 'Infosys Integrated Annual Report 2024-25',
            doc_type: 'Annual Report',
            fiscal_year: 'FY2025',
            reporting_period: 'Year ended March 31, 2025',
            file_path: 'data\\company\\raw_pdfs\\INFY\\INFY_FY2025_IAR.pdf',
            source_name: 'Infosys IR',
            document_reference: 'INFY-IAR-2025',
            source_url: 'https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf',
            publication_date: null,
            ingestion_status: 'downloaded_and_indexed',
            download_note: 'Processed 369 of 369 pages.',
            page_count: 369,
          },
          {
            doc_id: 'INFY_FY2025_infosys_q4_fy2024_25_audited_ifrs_inr_financial_',
            symbol: 'INFY',
            title: 'Infosys Q4 & FY2024-25 Audited IFRS-INR Financial Statements Release',
            doc_type: 'Financial Results',
            fiscal_year: 'FY2025',
            reporting_period: 'Year ended March 31, 2025',
            file_path: null,
            source_name: 'Infosys IR',
            document_reference: 'INFY-Q4-25',
            source_url: 'https://www.infosys.com/investors/reports-filings/quarterly-results/2024-2025/q4/documents/ifrs-inr-press-release.pdf',
            publication_date: '2025-04-17',
            ingestion_status: 'manual_upload_required',
            download_note: 'HTTP 403 (Forbidden); manual upload from official IR portal required.',
            page_count: null,
          },
          {
            doc_id: 'INFY_FY2024_infosys_q4_fy2023_24_audited_ifrs_inr_financial_',
            symbol: 'INFY',
            title: 'Infosys Q4 & FY2023-24 Audited IFRS-INR Financial Statements Release',
            doc_type: 'Financial Results',
            fiscal_year: 'FY2024',
            reporting_period: 'Year ended March 31, 2024',
            file_path: null,
            source_name: 'Infosys IR',
            document_reference: 'INFY-Q4-24',
            source_url: 'https://www.infosys.com/investors/reports-filings/quarterly-results/2023-2024/q4/documents/ifrs-inr-press-release.pdf',
            publication_date: '2024-04-18',
            ingestion_status: 'manual_upload_required',
            download_note: 'HTTP 403 (Forbidden); manual upload from official IR portal required.',
            page_count: null,
          },
        ],
      }),
    );

    assert.ok(!infyDocsHtml.includes('Indexed &amp; searchable'));
    assert.ok(!infyDocsHtml.includes('Indexed & searchable'));
    assert.ok(!infyDocsHtml.includes('Not yet indexed'));
    assert.ok(!infyDocsHtml.includes('HTTP 403 (Forbidden)'), 'Technical HTTP errors must stay collapsed inside expandable details');
    assert.ok(infyDocsHtml.includes('Infosys Integrated Annual Report 2024-25'));
    assert.ok(infyDocsHtml.includes('369 pages'));
    assert.ok(infyDocsHtml.includes('Published 2025-04-17'));
    assert.ok(infyDocsHtml.includes('Published 2024-04-18'));
    assert.ok(infyDocsHtml.includes('View PDF'));
    assert.ok(infyDocsHtml.includes('Open Official Report'));
    assert.ok(infyDocsHtml.includes('Show details'));
    assert.ok(infyDocsHtml.includes('Add an official PDF report'));

    // 8. Verify AnswerPanel splits long paragraphs, highlights key amounts/dates, and separates Example callout
    const longAnsHtml = renderToStaticMarkup(
      React.createElement(AnswerPanel, {
        response: {
          question: 'What are KYC timelines?',
          answer:
            '### Simple answer\n' +
            'Banks must verify customer identity before opening an account [Citation: c1]. ' +
            'This check applies to all new customers under RBI rules [Citation: c1]. ' +
            'Periodic updation occurs at least once in 10 years for low-risk customers [Citation: c1]. ' +
            'High-risk customers require updation every 2 years [Citation: c1]. ' +
            'Medium-risk customers require updation every 8 years [Citation: c1]. ' +
            'Keeping address records current avoids service disruption and ensures smooth transactions for every customer [Citation: c1].\n\n' +
            '### Example\n' +
            'Illustrative example: A salaried account holder updates Aadhaar before 31 March 2025.',
          citations: [
            {
              chunk_id: 'c1',
              doc_id: 'rbi_kyc_2025',
              regulator: 'RBI',
              title: 'RBI KYC Directions 2025',
              reference_number: 'RBI/DOR/2025-26/169',
              section_path: 'Chapter IV',
              clause: '38',
              page_start: 30,
              page_end: 30,
              status: 'active',
              is_valid: true,
              validation_errors: [],
            },
          ],
          abstained: false,
          abstention_reason: null,
          is_fully_verified: true,
          citation_validation: null,
          retrieved_chunk_ids: ['c1'],
          warnings: [],
          model_name: 'gemini-3.5-flash',
        },
      }),
    );
    assert.ok((longAnsHtml.match(/<p /g) ?? []).length >= 2, 'Long paragraph should split into readable paragraphs');
    assert.ok(longAnsHtml.includes('31 March 2025'));
    assert.ok(longAnsHtml.includes('Example only — not an official rule'));

    // 9. Verify IntelligenceReportPanel SSR renders metric cards, risk cards, and missing-info checks cleanly
    const reportHtml = renderToStaticMarkup(
      React.createElement(IntelligenceReportPanel, {
        symbol: 'INFY',
        companyName: 'Infosys Limited',
        statementType: 'consolidated',
        initialReport: {
          symbol: 'INFY',
          company_name: 'Infosys Limited',
          profile: {
            symbol: 'INFY',
            name: 'Infosys Limited',
            sector: 'IT',
            industry: 'IT Services',
            headquarters: 'Bengaluru',
            overview: 'Provides consulting and digital services worldwide.',
            source_name: 'Infosys IR',
            document_reference: 'INFY-Profile',
          },
          statement_type: 'consolidated',
          fiscal_years_requested: null,
          fiscal_years_analyzed: ['FY2025'],
          verified_financial_facts: [
            {
              symbol: 'INFY',
              company_name: 'Infosys Limited',
              fiscal_year: 'FY2025',
              reporting_period: 'Year ended March 31, 2025',
              statement_type: 'consolidated',
              currency_unit: 'INR_CRORE',
              revenue: 162990,
              operating_profit: 34424,
              net_profit: 26713,
              total_debt: 0,
              operating_cash_flow: 35694,
              capex: 2237,
              source_name: 'Infosys AR',
              document_reference: 'INFY-AR-25',
            },
          ],
          announcements: [],
          available_documents: [],
          calculated_metrics: {
            symbol: 'INFY',
            years_covered: ['FY2025'],
            latest_fiscal_year: 'FY2025',
            yearly_ratios: [
              {
                symbol: 'INFY',
                fiscal_year: 'FY2025',
                reporting_period: 'FY25',
                statement_type: 'consolidated',
                currency_unit: 'INR_CRORE',
                is_banking_entity: false,
                operating_margin_pct: 21.1,
                net_profit_margin_pct: 16.4,
                return_on_equity_pct: 27.8,
                debt_to_equity: 0,
                interest_coverage: 82.7,
                current_ratio: 2.1,
                cfo_to_pat_ratio: 1.34,
                free_cash_flow: 33457,
                missing_inputs: [],
                source_name: 'Infosys AR',
                document_reference: 'INFY-AR-25',
                source_url: null,
              },
            ],
            data_provenance_notes: [],
          },
          growth_analysis: { heading: 'Sales', deterministic_summary: 'Revenue ₹162,990 crore.', ai_explanation: null, supporting_chunk_ids: [] },
          profitability_analysis: { heading: 'Prof', deterministic_summary: 'Operating margin 21.1%.', ai_explanation: null, supporting_chunk_ids: [] },
          liquidity_and_leverage_analysis: { heading: 'Debt', deterministic_summary: 'Total debt 0.', ai_explanation: null, supporting_chunk_ids: [] },
          cash_flow_analysis: { heading: 'CF', deterministic_summary: 'OCF ₹35,694 crore.', ai_explanation: null, supporting_chunk_ids: [] },
          risk_and_commentary_analysis: { heading: 'Risks', deterministic_summary: 'Risks from AR.', ai_explanation: null, supporting_chunk_ids: ['r1'] },
          ai_generated_summary: null,
          ai_available: false,
          ai_model_name: null,
          retrieved_evidence: [
            {
              chunk_id: 'r1',
              parent_chunk_id: null,
              doc_id: 'INFY_AR',
              symbol: 'INFY',
              company_name: 'Infosys Limited',
              title: 'Infosys Integrated Annual Report 2024-25',
              doc_type: 'Annual Report',
              fiscal_year: 'FY2025',
              reporting_period: 'FY25',
              section_path: 'Risk management > Talent supply',
              page_start: 124,
              page_end: 126,
              chunk_type: 'narrative',
              text: 'Skilled talent availability affects project delivery timelines across global markets.',
              context_header: 'Risk management',
              full_content: '',
              parent_context: null,
              kv_evidence: [],
              er_evidence: [],
              currency: 'INR',
              unit: 'INR_CRORE',
              source_name: 'Infosys IR',
              document_reference: 'INFY-AR-25',
              source_url: null,
              bm25_score: 1,
              dense_score: 1,
              rrf_score: 0.03,
              final_score: 0.9,
            },
          ],
          citations: [],
          citations_verified: false,
          missing_data_warnings: [],
          source_limitations: ['Information not found in the reviewed reports has not been estimated.'],
          provenance_references: [],
          error: null,
        } as any,
      }),
    );

    assert.ok(reportHtml.includes('Sales and earnings'));
    assert.ok(reportHtml.includes('Profitability and performance'));
    assert.ok(reportHtml.includes('Debt and financial position'));
    assert.ok(reportHtml.includes('Important risks'));
    assert.ok(reportHtml.includes('Talent supply'));
    assert.ok(reportHtml.includes('Pages 124–126'));
    assert.ok(reportHtml.includes('View detailed financial information'));
  } finally {
    await vite.close();
  }
});
