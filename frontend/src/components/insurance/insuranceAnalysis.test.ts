import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { createServer } from 'vite';

test('InsuranceAnalysisPage, Navbar order, and PolicyReportPanel render cleanly', async () => {
  const vite = await createServer({
    server: { middlewareMode: true },
    appType: 'custom',
    logLevel: 'silent',
  });

  try {
    const pageMod = await vite.ssrLoadModule('/src/pages/InsuranceAnalysisPage.tsx');
    const navMod = await vite.ssrLoadModule('/src/components/layout/Navbar.tsx');
    const reportMod = await vite.ssrLoadModule('/src/components/insurance/PolicyReportPanel.tsx');
    const uploadMod = await vite.ssrLoadModule('/src/components/insurance/PolicyUploadPanel.tsx');
    const chatMod = await vite.ssrLoadModule('/src/components/insurance/InsuranceChatThread.tsx');
    const suitMod = await vite.ssrLoadModule('/src/components/insurance/PolicySuitabilityPanel.tsx');
    const genMod = await vite.ssrLoadModule('/src/components/insurance/GeneralInsurancePanel.tsx');

    const { InsuranceAnalysisPage } = pageMod;
    const { Navbar } = navMod;
    const { PolicyReportPanel } = reportMod;
    const { PolicyUploadPanel } = uploadMod;
    const { InsuranceChatThread } = chatMod;
    const { PolicySuitabilityPanel } = suitMod;
    const { GeneralInsurancePanel } = genMod;

    // 1. Navbar keeps Insurance Analysis before About
    const navHtml = renderToStaticMarkup(
      React.createElement(
        MemoryRouter,
        null,
        React.createElement(Navbar, { activeSection: 'home', activeRoute: 'insurance' }),
      ),
    );
    const insIdx = navHtml.indexOf('Insurance Analysis');
    const aboutIdx = navHtml.indexOf('About');
    assert.ok(insIdx > -1, 'Expected Insurance Analysis in Navbar');
    assert.ok(aboutIdx > insIdx, 'Expected About to remain the final nav item');

    // 2. InsuranceAnalysisPage renders clean hero heading, description, and unnumbered tabs
    const pageHtml = renderToStaticMarkup(
      React.createElement(
        MemoryRouter,
        null,
        React.createElement(InsuranceAnalysisPage),
      ),
    );
    assert.ok(!pageHtml.includes('Beginner Insurance Assistant'), 'Old eyebrow label must not render');
    assert.ok(!pageHtml.includes('1. General Insurance Questions'), 'Numeric prefix 1. must be removed');
    assert.ok(!pageHtml.includes('2. Upload'), 'Numeric prefix 2. must be removed');
    assert.ok(
      pageHtml.includes('Understand Your Insurance. Know What You&#x27;re Covered For.') ||
        pageHtml.includes("Understand Your Insurance. Know What You're Covered For."),
      'Expected updated hero heading',
    );
    assert.match(
      pageHtml,
      /Ask insurance questions or upload your policy to understand its benefits, costs, exclusions and important conditions\./,
    );
    assert.match(pageHtml, />General Insurance Questions</);
    assert.match(pageHtml, />Upload &amp; Check Your Policy PDF</);

    // 3. PolicyReportPanel displays all sections and explicit Not Found markers
    const repHtml = renderToStaticMarkup(
      React.createElement(PolicyReportPanel, {
        report: {
          policy: {
            policy_id: 'pol123',
            filename: 'sample_health.pdf',
            policy_name: 'Sample Health Plan',
            insurer_name: 'Acme Insurance',
            policy_type: 'Health Insurance',
            page_count: 2,
            digital_pages: 2,
            ocr_pages: 0,
            needs_ocr_pages: 0,
            chunk_count: 3,
            uploaded_at: '2026-12-15T10:00:00Z',
            extraction_warnings: [],
          },
          key_facts: {
            policy_type: 'Health Insurance',
            insurer: 'Acme Insurance',
            sum_insured: 'Rs. 5,00,000',
            premium: 'Not found in the uploaded policy.',
            policy_term: '1 Year',
            waiting_period: '30 days',
            co_payment: 'Not found in the uploaded policy.',
            deductible: 'Not found in the uploaded policy.',
            room_rent_limit: 'Not found in the uploaded policy.',
            free_look_period: '30 days',
            grace_period: 'Not found in the uploaded policy.',
          },
          sections: [
            {
              key: 'policy_overview',
              title: 'Policy Overview',
              summary: 'Detected **Health Insurance** cover.',
              items: ['Sum Insured: Rs. 5,00,000'],
              found_in_policy: true,
              citations: [],
            },
            {
              key: 'waiting_periods',
              title: 'Waiting Periods',
              summary: 'Not found in the uploaded policy.',
              items: [],
              found_in_policy: false,
              citations: [],
            },
          ],
          retrieved_evidence: [],
          ai_summary_markdown: '### Key takeaways\n- Clear inpatient hospital cover [Citation: p1_c1].',
          ai_used: true,
          warnings: [],
          error: null,
          disclaimer: 'Educational comparison only.',
        },
      }),
    );
    assert.match(repHtml, /Sample Health Plan/);
    assert.match(repHtml, /Not found in the uploaded policy\./);
    assert.ok(!repHtml.includes('###'), 'Markdown headings should render cleanly');
    assert.ok(!repHtml.includes('**Health Insurance**'), 'Bold Markdown should render cleanly');

    // 4. PolicyUploadPanel renders Delete Policy control when an uploaded policy is active
    const upHtml = renderToStaticMarkup(
      React.createElement(PolicyUploadPanel, {
        onPolicyUploaded: () => {},
        onDeletePolicy: () => {},
        activePolicyName: 'Care Shield Plan',
      }),
    );
    assert.match(upHtml, /Delete Policy/);
    assert.match(upHtml, /Care Shield Plan/);

    // 5. Conversational InsuranceChatThread & PolicySuitabilityPanel render cleanly
    const chatHtml = renderToStaticMarkup(
      React.createElement(InsuranceChatThread, {
        title: 'Ask About Care Shield Plan',
        subtitle: 'Multi-turn policy assistant',
        placeholder: 'Ask anything about your policy...',
        starterExamples: ['Is this waiting period normal for health insurance?'],
        policyId: 'pol123',
        policyName: 'Care Shield Plan',
      }),
    );
    assert.match(chatHtml, /Ask About Care Shield Plan/);
    assert.match(chatHtml, /Policy linked: Care Shield Plan/);
    assert.match(chatHtml, /Ask Assistant/);

    const suitHtml = renderToStaticMarkup(
      React.createElement(PolicySuitabilityPanel, {
        policyId: 'pol123',
        policyName: 'Care Shield Plan',
      }),
    );
    assert.match(suitHtml, /policy-user-needs/);
    assert.match(suitHtml, /Ask About Care Shield Plan/);

    const genHtml = renderToStaticMarkup(React.createElement(GeneralInsurancePanel, null));
    assert.match(genHtml, /Travel/);
    assert.match(genHtml, /Home &amp; Property/);
    assert.match(genHtml, /Business &amp; Cyber/);

    // 6. Verify InsuranceChatThread notice states cleanly (fallback_used vs quota_exhausted vs gemini_success)
    const { InsuranceTurnNotice } = chatMod;
    if (InsuranceTurnNotice) {
      const okNotice = renderToStaticMarkup(
        React.createElement(InsuranceTurnNotice, {
          res: {
            session_id: 's1',
            message: 'What is term insurance?',
            standalone_query: 'What is term insurance?',
            answer_mode: 'general',
            answer_markdown: 'Term insurance pays your nominee.',
            calculation_steps: [],
            citations: [],
            retrieved_chunks: [],
            history: [],
            turn_count: 1,
            insufficient_evidence: false,
            ai_used: true,
            response_status: 'gemini_success',
            warnings: [],
            error: null,
            disclaimer: 'Educational only.',
          },
          onRetry: () => {},
          retrying: false,
        }),
      );
      assert.equal(okNotice, '', 'gemini_success should render zero warning notices');

      const fbTimeoutNotice = renderToStaticMarkup(
        React.createElement(InsuranceTurnNotice, {
          res: {
            session_id: 's1',
            message: 'My family has three members.',
            standalone_query: 'My family has three members.',
            answer_mode: 'guidance',
            answer_markdown: 'Consider a family floater vs individual plans.',
            calculation_steps: [],
            citations: [],
            retrieved_chunks: [],
            history: [],
            turn_count: 1,
            insufficient_evidence: false,
            ai_used: false,
            response_status: 'fallback_used',
            error_category: 'timeout',
            warnings: [],
            error: 'gemini-3.5-flash-lite: [504 TIMEOUT] Read timed out',
            disclaimer: 'Educational only.',
          },
          onRetry: () => {},
          retrying: false,
        }),
      );
      assert.match(fbTimeoutNotice, /AI-generated enhancement is temporarily unavailable/);
      assert.match(fbTimeoutNotice, /Retry AI Enhancement/);
      assert.doesNotMatch(fbTimeoutNotice, /AI Explanation Timed Out/);
      assert.doesNotMatch(fbTimeoutNotice, /No AI summary was generated/);

      const fbQuotaNotice = renderToStaticMarkup(
        React.createElement(InsuranceTurnNotice, {
          res: {
            session_id: 's1',
            message: 'What is motor insurance?',
            standalone_query: 'What is motor insurance?',
            answer_mode: 'general',
            answer_markdown: 'Motor insurance covers third-party and own damage.',
            calculation_steps: [],
            citations: [],
            retrieved_chunks: [],
            history: [],
            turn_count: 1,
            insufficient_evidence: false,
            ai_used: false,
            response_status: 'fallback_used',
            error_category: 'quota_exhausted',
            warnings: [],
            error: '[429 QUOTA_EXHAUSTED] cooldown active',
            disclaimer: 'Educational only.',
          },
          onRetry: () => {},
          retrying: false,
        }),
      );
      assert.match(fbQuotaNotice, /AI-generated enhancement is temporarily unavailable/);
      assert.doesNotMatch(fbQuotaNotice, /Retry AI Enhancement/);
    }
  } finally {
    await vite.close();
  }
});
