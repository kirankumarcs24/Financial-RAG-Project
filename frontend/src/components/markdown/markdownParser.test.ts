import test from 'node:test';
import assert from 'node:assert/strict';
import {
  isSafeHttpUrl,
  parseInlineMarkdown,
  parseMarkdownBlocks,
  type MarkdownListItem,
} from './markdownParser.ts';

test('parseMarkdownBlocks parses headings h1-h6, paragraphs, blockquotes, and lists', () => {
  const md = `# Overview Title
### HeadingWithoutSpace
##### Minor Heading

First paragraph across
two lines.

> Helpful note block.

- **Rule One:** Verify customer identity [Citation: c1]
  * Nested detail about [RBI Portal](https://www.rbi.org.in)
+ Rule Two with + marker

1. First numbered step
2) Second numbered step`;

  const blocks = parseMarkdownBlocks(md);

  assert.equal(blocks[0].type, 'heading');
  assert.deepEqual(blocks[0], { type: 'heading', level: 1, text: 'Overview Title' });
  assert.deepEqual(blocks[1], { type: 'heading', level: 3, text: 'HeadingWithoutSpace' });
  assert.deepEqual(blocks[2], { type: 'heading', level: 5, text: 'Minor Heading' });
  assert.deepEqual(blocks[3], { type: 'paragraph', text: 'First paragraph across two lines.' });
  assert.deepEqual(blocks[4], { type: 'blockquote', text: 'Helpful note block.' });

  assert.equal(blocks[5].type, 'list');
  const ul = blocks[5] as { type: 'list'; ordered: boolean; items: MarkdownListItem[] };
  assert.equal(ul.ordered, false);
  assert.equal(ul.items.length, 2);
  assert.equal(ul.items[0].sublist?.items[0].text, 'Nested detail about [RBI Portal](https://www.rbi.org.in)');
  assert.equal(ul.items[1].text, 'Rule Two with + marker');

  const ol = blocks[6] as { type: 'list'; ordered: boolean; items: MarkdownListItem[] };
  assert.equal(ol.ordered, true);
  assert.deepEqual(
    ol.items.map((i) => i.text),
    ['First numbered step', 'Second numbered step'],
  );
});

test('parseInlineMarkdown renders bold, italic, code, safe links, and preserves citations', () => {
  const line =
    '**Important [Citation: doc1_c1]:** Check `KYC` *rules* on [RBI](https://www.rbi.org.in) ' +
    'and avoid __bad__ snake_case_field [Citation: doc1_c2, doc1_c3].';

  const nodes = parseInlineMarkdown(line);

  const strongNode = nodes.find((n) => n.type === 'strong');
  assert.ok(strongNode && strongNode.type === 'strong');
  assert.ok(
    strongNode.children.some(
      (c) => c.type === 'citation' && c.chunkIds[0] === 'doc1_c1',
    ),
  );

  assert.ok(nodes.some((n) => n.type === 'code' && n.text === 'KYC'));
  assert.ok(nodes.some((n) => n.type === 'em'));
  assert.ok(
    nodes.some(
      (n) => n.type === 'link' && n.href === 'https://www.rbi.org.in',
    ),
  );
  // Underscores inside snake_case_field must remain plain literal text
  assert.ok(nodes.some((n) => n.type === 'text' && n.text.includes('snake_case_field')));
  // Multi-ID citation tag preserved cleanly
  assert.ok(
    nodes.some(
      (n) =>
        n.type === 'citation' &&
        n.chunkIds.length === 2 &&
        n.chunkIds[0] === 'doc1_c2' &&
        n.chunkIds[1] === 'doc1_c3',
    ),
  );
});

test('unsafe URLs and raw HTML tags are never converted into executable links or HTML nodes', () => {
  assert.equal(isSafeHttpUrl('https://www.sebi.gov.in'), true);
  assert.equal(isSafeHttpUrl('javascript:alert(1)'), false);
  assert.equal(isSafeHttpUrl('data:text/html,<script>'), false);

  const nodes = parseInlineMarkdown(
    'Click [trap](javascript:alert(1)) or <script>alert(1)</script> text.',
  );
  assert.equal(nodes.some((n) => n.type === 'link'), false);
  const fullText = nodes
    .map((n) => (n.type === 'text' ? n.text : ''))
    .join('');
  assert.ok(fullText.includes('trap'));
  assert.ok(fullText.includes('<script>alert(1)</script>'));
});

test('suppressIntroHeadings removes Simple answer and What this means while preserving remaining headings', () => {
  const md = `### Simple answer
Direct explanation [Citation: c1].

### What this means
Plain explanation [Citation: c1].

### What you need to know
- Bullet point [Citation: c1]

### Source
- Official source [Citation: c1]`;

  const blocks = parseMarkdownBlocks(md, {
    suppressIntroHeadings: new Set(['simple answer', 'what this means']),
  });
  const headings = blocks
    .filter((b): b is { type: 'heading'; level: number; text: string } => b.type === 'heading')
    .map((h) => h.text);

  assert.deepEqual(headings, ['What you need to know', 'Source']);
  assert.equal(blocks[0].type, 'paragraph');
  assert.equal(blocks[1].type, 'paragraph');
});
