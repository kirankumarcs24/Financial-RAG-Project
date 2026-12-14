import test from 'node:test';
import assert from 'node:assert/strict';
import {
  filterAnswerGeneralWarnings,
  formatPageRangeLabel,
  groupWithdrawnWarningsByDocument,
  isExampleHeading,
  parseRegulatoryAnswerBlocks,
  parseTagChunkIds,
  resolveSourceExpansion,
  shouldSuppressIntroHeading,
} from './citationUtils.ts';

test('isExampleHeading detects hypothetical example headings for visual distinction', () => {
  assert.equal(isExampleHeading('Example'), true);
  assert.equal(isExampleHeading('Example scenario'), true);
  assert.equal(isExampleHeading('Simple answer'), false);
  assert.equal(isExampleHeading('What this means'), false);
});

test('shouldSuppressIntroHeading hides Simple answer and What this means headings only', () => {
  assert.equal(shouldSuppressIntroHeading('Simple answer'), true);
  assert.equal(shouldSuppressIntroHeading('What this means'), true);
  assert.equal(shouldSuppressIntroHeading('Simple Answer:'), true);
  assert.equal(shouldSuppressIntroHeading('**What this means**'), true);

  assert.equal(shouldSuppressIntroHeading('What you need to know'), false);
  assert.equal(shouldSuppressIntroHeading('Example'), false);
  assert.equal(shouldSuppressIntroHeading('Source'), false);
});

test('parseRegulatoryAnswerBlocks keeps opening explanations as paragraphs without intro headings while keeping remaining headings', () => {
  const sample = `### Simple answer
A bank needs one official identity document [Citation: c1].

### What this means
KYC is how banks confirm your identity before opening an account [Citation: c1].

### What you need to know
- Valid OVDs include passport and driving licence [Citation: c1].

### Example
Illustrative example: Bringing a passport to open a savings account.

### Source
- RBI KYC Directions 2025, Page 13 [Citation: c1].`;

  const blocks = parseRegulatoryAnswerBlocks(sample);
  const headings = blocks
    .filter((b): b is { type: 'heading'; level: number; text: string } => b.type === 'heading')
    .map((h) => h.text);

  assert.deepEqual(headings, ['What you need to know', 'Example', 'Source']);
  assert.equal(blocks[0].type, 'paragraph');
  assert.match((blocks[0] as { type: 'paragraph'; text: string }).text, /A bank needs one official identity document/);
  assert.equal(blocks[1].type, 'paragraph');
  assert.match((blocks[1] as { type: 'paragraph'; text: string }).text, /KYC is how banks confirm your identity/);
});

test('formatPageRangeLabel formats single and spanning official PDF pages clearly', () => {
  assert.equal(formatPageRangeLabel(14, 14), 'Page 14');
  assert.equal(formatPageRangeLabel(14, 15), 'Pages 14–15');
});

test('parseTagChunkIds preserves exact chunk references including compound tags', () => {
  assert.deepEqual(parseTagChunkIds('rbi_kyc_commercial_banks_2025_c_0042'), [
    'rbi_kyc_commercial_banks_2025_c_0042',
  ]);
  assert.deepEqual(parseTagChunkIds('id1, citation: id2'), ['id1', 'id2']);
});

test('resolveSourceExpansion opens original wording automatically when citation is clicked', () => {
  assert.equal(
    resolveSourceExpansion({ currentlyExpanded: false, isCitationActivated: true }),
    true,
  );
  assert.equal(
    resolveSourceExpansion({ currentlyExpanded: false, isCitationActivated: false }),
    false,
  );
});

test('groupWithdrawnWarningsByDocument emits one notice per distinct withdrawn document', () => {
  const repeatedSingleDoc = [
    "Cited chunk 'rbi_kyc_md_2016_c_001' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
    "Cited chunk 'rbi_kyc_md_2016_c_002' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
    "Cited chunk 'rbi_kyc_md_2016_c_003' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
  ];

  const singleDocNotices = groupWithdrawnWarningsByDocument(repeatedSingleDoc, [
    {
      chunk_id: 'rbi_kyc_md_2016_c_001',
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
      chunk_id: 'rbi_kyc_2025_c_010',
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
  ]);

  assert.equal(singleDocNotices.length, 1);
  assert.equal(singleDocNotices[0].count, 3);
  assert.match(singleDocNotices[0].message, /Master Direction - Know Your Customer \(KYC\) Direction, 2016/);
  assert.match(singleDocNotices[0].message, /RBI\/DBR\/2015-16\/18/);
  assert.match(singleDocNotices[0].message, /historical comparison only/i);
  assert.match(singleDocNotices[0].message, /not a current regulation/i);

  // Two distinct withdrawn documents across four chunks -> exactly two document warnings
  const twoDocNotices = groupWithdrawnWarningsByDocument([
    ...repeatedSingleDoc,
    "Cited chunk 'old_sebi_c_001' belongs to WITHDRAWN document: 'SEBI Legacy Disclosure Circular, 2015' (sebi_legacy_2015, Ref: CIR/CFD/2015/1). It does not represent current law.",
  ]);
  assert.equal(twoDocNotices.length, 2);
  assert.match(twoDocNotices[1].message, /SEBI Legacy Disclosure Circular, 2015/);
});

test('filterAnswerGeneralWarnings suppresses duplicate withdrawn chunk warnings when ValidationBadge renders', () => {
  const rawWarnings = [
    "Cited chunk 'c1' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
    "Cited chunk 'c2' belongs to WITHDRAWN document: 'Master Direction - Know Your Customer (KYC) Direction, 2016' (rbi_kyc_md_2016_withdrawn, Ref: RBI/DBR/2015-16/18). It does not represent current law.",
    'General verification reminder',
    'General verification reminder',
  ];

  assert.deepEqual(
    filterAnswerGeneralWarnings(rawWarnings, { error: null, hasValidationBanner: true }),
    ['General verification reminder'],
  );

  assert.equal(
    filterAnswerGeneralWarnings(rawWarnings, { error: null, hasValidationBanner: false }).length,
    2,
  );
});
