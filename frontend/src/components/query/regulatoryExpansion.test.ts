import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { createServer } from 'vite';
import { runTwoPhaseQuery } from './queryWorkflow.ts';
import type { AskResponse, CitationResponse } from '../../types/api.ts';

test('runTwoPhaseQuery forwards docType, userDocId, and answerMode=general_education cleanly', async () => {
  let capturedRetrieveDocType: string | null | undefined;
  let capturedUserDocId: string | null | undefined;

  const eduAnswer: AskResponse = {
    question: 'What is an IPO?',
    answer: 'An Initial Public Offering (IPO) lets a company offer shares to the public.',
    citations: [],
    abstained: false,
    abstention_reason: null,
    is_fully_verified: false,
    citation_validation: null,
    retrieved_chunk_ids: [],
    warnings: [],
    model_name: 'conceptual-education-guide',
    error: null,
    resolved_mode: 'general_education',
    mode_notice: 'General Financial Education overview.',
  };

  const eduState = await runTwoPhaseQuery(
    {
      question: 'What is an IPO?',
      regulator: 'ALL',
      includeWithdrawn: false,
      answerMode: 'general_education',
    },
    {
      retrieveFn: async () => {
        throw new Error('Should not run retrieve for explicit general_education without userDocId');
      },
      generateFn: async () => eduAnswer,
      askFn: async () => eduAnswer,
    },
  );
  assert.equal(eduState.stage, 'done');
  if (eduState.stage === 'done') {
    assert.equal(eduState.answer.resolved_mode, 'general_education');
  }

  const regState = await runTwoPhaseQuery(
    {
      question: 'Check my PDF rule',
      regulator: 'RBI',
      includeWithdrawn: false,
      docType: 'circular',
      userDocId: 'user-doc-123',
    },
    {
      retrieveFn: async (req) => {
        capturedRetrieveDocType = req.doc_type;
        capturedUserDocId = req.user_doc_id;
        return {
          question: req.question,
          regulator_filter: 'RBI',
          include_withdrawn: false,
          total_retrieved: 0,
          chunks: [],
        };
      },
      generateFn: async () => eduAnswer,
    },
  );
  assert.equal(capturedRetrieveDocType, 'circular');
  assert.equal(capturedUserDocId, 'user-doc-123');
  assert.equal(regState.stage, 'done');
});

test('ValidationBadge, CitationList, RegulatoryLibrarySection, and SourceManagerPage render cleanly', async () => {
  (globalThis as unknown as { sessionStorage?: Storage }).sessionStorage = {
    length: 0,
    clear: () => {},
    getItem: () => null,
    key: () => null,
    removeItem: () => {},
    setItem: () => {},
  };

  const vite = await createServer({
    server: { middlewareMode: true },
    appType: 'custom',
    logLevel: 'silent',
  });

  try {
    const { ValidationBadge } = await vite.ssrLoadModule('/src/components/answer/ValidationBadge.tsx');
    const { CitationList } = await vite.ssrLoadModule('/src/components/answer/CitationList.tsx');
    const { RegulatoryLibrarySection } = await vite.ssrLoadModule('/src/components/library/RegulatoryLibrarySection.tsx');
    const { SourceManagerPage } = await vite.ssrLoadModule('/src/pages/SourceManagerPage.tsx');

    const badgeHtml = renderToStaticMarkup(
      React.createElement(ValidationBadge, {
        isFullyVerified: false,
        abstained: false,
        validation: null,
        resolvedMode: 'general_education',
        modeNotice: 'Educational guide only.',
      }),
    );
    assert.match(badgeHtml, /General Financial Education/);
    assert.doesNotMatch(badgeHtml, /Source check could not be run/);

    const citations: CitationResponse[] = [
      {
        chunk_id: 'u1#c1',
        doc_id: 'user_doc',
        regulator: 'USER_UPLOAD',
        title: 'Uploaded Policy Circular',
        reference_number: null,
        section_path: 'Page 1',
        clause: null,
        page_start: 1,
        page_end: 1,
        status: 'user_provided',
        is_valid: true,
        validation_errors: [],
        source_origin: 'user_uploaded',
      },
      {
        chunk_id: 'p1#c1',
        doc_id: 'sebi_cp',
        regulator: 'SEBI',
        title: 'Draft Consultation Paper 2025',
        reference_number: 'SEBI/CP/2025',
        section_path: 'Section 2',
        clause: '2.1',
        page_start: 3,
        page_end: 3,
        status: 'proposed',
        is_valid: true,
        validation_errors: [],
        source_origin: 'official_corpus',
      },
    ];

    const citHtml = renderToStaticMarkup(React.createElement(CitationList, { citations }));
    assert.match(citHtml, /User-Provided PDF \(Unverified\)/);
    assert.match(citHtml, /Proposed \/ Draft/);

    const libHtml = renderToStaticMarkup(React.createElement(RegulatoryLibrarySection));
    assert.match(libHtml, /Regulatory Library/);
    assert.match(libHtml, /All \(4\)/);
    assert.match(libHtml, /RBI\/DOR\/2025-26\/169/);

    const adminHtml = renderToStaticMarkup(
      React.createElement(
        MemoryRouter,
        { initialEntries: ['/admin/sources'] },
        React.createElement(SourceManagerPage),
      ),
    );
    assert.match(adminHtml, /Authorised Admin Access Required/);
    assert.match(adminHtml, /REGULATORY_ADMIN_KEY/);
  } finally {
    await vite.close();
  }
});
