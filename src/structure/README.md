# Structure Module (`src/structure`)

The structure module implements structure-aware hierarchical decomposition of regulatory documents inspired by **Song et al.** (Document Tree Context) and **ICCA-RAG (Hu et al., 2025)**.

## Capabilities & Architecture

### 1. Document Hierarchy Extraction (`hierarchy.py`)
- Parses cleaned English text from `data/processed/{doc_id}.json` into structural trees.
- Skips excluded pages (e.g. Hindi Gazette pages).
- Filters layout noise, bare page numbers, and Table of Contents dot leaders.
- Pre-chapter paragraphs grouped into a single `preamble` node.
- Preserves legal hierarchy: `Document -> Preamble / Chapter / Part / Annexure -> Section / Regulation / Paragraph -> Clause -> Sub-clause`.
- Generates breadcrumb `section_path` for all nodes.
- Preserves full heading line text in leaf nodes.

### 2. Per-Regulator Heading Matchers
- **RBI**: `Chapter I – Preliminary`, `Part I - CDD`, alphabetical sections (`A. Short Title`), numbered sections (`1.`, `6.`), clauses (`(1)`, `(2)`, `(a)`, `(b)`), and sub-clauses (`(i)`, `(ii)`). Definitions nesting keeps numbered terms under `3. Definitions`.
- **SEBI**: Constrained to genuine `CHAPTER I` to `CHAPTER VII`, separate `ANNEXURE 1` to `24`, `Section II-A: Holding of specified securities`, paragraphs (`1.`, `2.`), sub-paragraphs (`2.1`, `2.2`), and clauses (`(a)`, `(b)`, `(i)`).
- **IRDAI**: `Part - A`, `Chapter 1`, `1. Short Title...`, clauses (`(1)`, `(2)`, `a.`, `b.`), and sub-clauses (`(i)`, `(ii)`).

### 3. Parent-Child Chunking (`chunking.py`)
- **Parent Chunks (`is_parent=True`)**: Provision-level context containers (`section`, `regulation`, `paragraph`, `preamble`, `annexure`) retaining the complete unified provision text.
- **Child Chunks (`is_parent=False`)**: Precise retrieval units (`clause`, `subclause`, `definition_item`). Short clauses remain intact without artificial token padding.
- **Song et al. Context Headers**: Prepends a structured prefix containing Document title, Status, Reference number, Path, and Page citations to `full_content` while preserving raw `text` untouched.
- **Sentence Splitting**: Oversized clauses (> 600 tokens) are split strictly along sentence boundaries with 80 tokens overlap.
- **Lifecycle Status**: RBI 2016 is strictly preserved as `status: "withdrawn"`.

### 4. Chunk Schema
- `chunk_id`: Unique chunk identifier (e.g. `{doc_id}#p1`, `{doc_id}#c2`).
- `parent_chunk_id`: ID of parent provision chunk (or `None` for parents).
- `doc_id`: Document identifier.
- `node_id`: Hierarchy node source ID.
- `level`: Structural depth name (`section`, `clause`, `paragraph`, etc.).
- `clause`: Clause designation (`1.`, `(1)`, `(a)`).
- `section_path`: Full breadcrumb path.
- `page_start` & `page_end`: Page citation range.
- `text`: Substantive original clause text.
- `context_header`: Song et al. hierarchical context string.
- `full_content`: `context_header + "\n\n" + text`.
- `token_count`: Tokens in `full_content`.
- `text_token_count`: Tokens in `text`.
- `is_parent`: Boolean parent flag.
- `child_chunk_ids`: List of child chunk IDs (for parents).
- `metadata`: Complete document metadata (`status`, `regulator`, `reference_number`, etc.).

## CLI Usage

```powershell
# 1. Parse all processed documents into hierarchy trees
python -m src.structure.run_hierarchy

# 2. Generate parent-child chunks from hierarchy trees
python -m src.structure.run_chunking

# 3. Chunk with custom parameters
python -m src.structure.run_chunking --chunk-size 600 --chunk-overlap 80
```
