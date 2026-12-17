import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

test('CompanyAskPanel hides Simple answer and What this means headings while preserving explanations, remaining headings, citations, and Company Summary', async () => {
  const vite = await createServer({
    server: { middlewareMode: true },
    appType: 'custom',
    logLevel: 'silent',
  });

  try {
    const askMod = await vite.ssrLoadModule('/src/components/company/CompanyAskPanel.tsx');
    const proseMod = await vite.ssrLoadModule('/src/components/company/CompanyProse.tsx');
    const citMod = await vite.ssrLoadModule('/src/components/answer/citationUtils.ts');

    const { CompanyAskPanel } = askMod;
    const { CompanyProse } = proseMod;
    const { SUPPRESSED_INTRO_HEADINGS } = citMod;

    const sampleAnswer =
      '### Simple answer\n' +
      "Yes, Infosys's revenue increased to ₹162,990 crore in FY2025 [Citation: infy_c1].\n\n" +
      '### What this means\n' +
      'Total sales from software and consulting grew steadily compared to the prior year.\n\n' +
      '### Key points from the report\n' +
      '- Consolidated revenue rose **6.1%** year-on-year [Citation: infy_c1].\n' +
      '- Operating profit margins held steady.\n\n' +
      '### Example\n' +
      'Illustrative note: higher recurring contracts help stabilise annual revenue.\n\n' +
      '### Source\n' +
      'Infosys Limited Integrated Annual Report 2024-25, Page 22 [Citation: infy_c1].';

    const citations = [
      {
        chunk_id: 'infy_c1',
        doc_id: 'INFY_FY2025_IAR',
        symbol: 'INFY',
        title: 'Infosys Integrated Annual Report 2024-25',
        fiscal_year: 'FY2025',
        section_path: 'MD&A > Revenue Growth',
        page_start: 22,
        page_end: 22,
        source_name: 'Infosys Investor Relations',
        is_valid: true,
      },
    ];

    // 1. Render actual CompanyAskPanel with full structured response
    const askHtml = renderToStaticMarkup(
      React.createElement(CompanyAskPanel, {
        symbol: 'INFY',
        companyName: 'Infosys Limited',
        availableDocuments: [],
        fiscalYearsHint: ['FY2025'],
        initialResponse: {
          question: 'Has its revenue increased?',
          symbol: 'INFY',
          fiscal_year: 'FY2025',
          answer: sampleAnswer,
          citations,
          retrieved_chunks: [
            {
              chunk_id: 'infy_c1',
              parent_chunk_id: null,
              doc_id: 'INFY_FY2025_IAR',
              symbol: 'INFY',
              company_name: 'Infosys Limited',
              title: 'Infosys Integrated Annual Report 2024-25',
              doc_type: 'Annual Report',
              fiscal_year: 'FY2025',
              reporting_period: 'Year ended March 31, 2025',
              section_path: 'MD&A > Revenue Growth',
              page_start: 22,
              page_end: 22,
              chunk_type: 'narrative',
              text: 'Revenue grew 6.1% to ₹162,990 crore in FY2025.',
              context_header: 'MD&A',
              full_content: 'Revenue grew 6.1% to ₹162,990 crore in FY2025.',
              parent_context: null,
              kv_evidence: [],
              er_evidence: [],
              currency: 'INR',
              unit: 'INR_CRORE',
              source_name: 'Infosys Investor Relations',
              document_reference: 'INFY-AR-25',
              source_url: null,
              bm25_score: 12.1,
              dense_score: 0.9,
              rrf_score: 0.032,
              final_score: 0.95,
            },
          ],
          abstained: false,
          is_fully_verified: true,
          warnings: [],
          error: null,
        },
      }),
    );

    // Hidden intro headings must NOT appear
    assert.ok(!askHtml.includes('Simple answer'), 'Simple answer heading must not be rendered');
    assert.ok(!askHtml.includes('What this means'), 'What this means heading must not be rendered');

    // Both introductory explanations must remain visible and in the original order
    const firstExpl = 'Yes, Infosys&#x27;s revenue increased';
    const secondExpl = 'Total sales from software and consulting grew steadily';
    const idx1 = askHtml.indexOf(firstExpl);
    const idx2 = askHtml.indexOf(secondExpl);
    assert.ok(idx1 !== -1, 'First intro explanation must remain visible');
    assert.ok(idx2 !== -1, 'Second intro explanation must remain visible');
    assert.ok(idx1 < idx2, 'Intro explanations must remain in order');

    // Remaining headings must remain visible
    assert.ok(askHtml.includes('Key points from the report'));
    assert.ok(askHtml.includes('Example'));
    assert.ok(askHtml.includes('Source'));

    // Citations must remain clickable buttons with page numbers
    assert.ok(askHtml.includes('<button type="button"'));
    assert.ok(askHtml.includes('[1 · p.22]</button>'));
    assert.ok(askHtml.includes('[1] Infosys Integrated Annual Report 2024-25 (FY2025, pp. 22)'));

    // 2. CompanyProse directly with suppressIntroHeadings vs default (used by Company Summary)
    const suppressedProseHtml = renderToStaticMarkup(
      React.createElement(CompanyProse, {
        text: '**Simple answer:**\nFirst intro line.\n\n**What this means:**\nSecond intro line.\n\n### Key points from the report\n- Fact A',
        suppressIntroHeadings: SUPPRESSED_INTRO_HEADINGS,
      }),
    );
    assert.ok(!suppressedProseHtml.includes('Simple answer'));
    assert.ok(!suppressedProseHtml.includes('What this means'));
    assert.ok(suppressedProseHtml.includes('First intro line.'));
    assert.ok(suppressedProseHtml.includes('Second intro line.'));
    assert.ok(suppressedProseHtml.includes('Key points from the report'));

    // Default CompanyProse (Company Summary path) leaves headings untouched
    const summaryProseHtml = renderToStaticMarkup(
      React.createElement(CompanyProse, {
        text: '### What this means for shareholders\nStrong margin stability.\n\n### Simple answer overview\nHealthy cash generation.',
      }),
    );
    assert.ok(summaryProseHtml.includes('What this means for shareholders'));
    assert.ok(summaryProseHtml.includes('Simple answer overview'));
  } finally {
    await vite.close();
  }
});
