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
  } finally {
    await vite.close();
  }
});
