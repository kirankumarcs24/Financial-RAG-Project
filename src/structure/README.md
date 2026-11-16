# Structure Module (`src/structure`)

The structure module implements structure-aware hierarchical decomposition of regulatory documents inspired by **Song et al.** (Document Tree Context) and **ICCA-RAG (Hu et al., 2025)**.

## Capabilities & Architecture

1. **Document Hierarchy Extraction (`hierarchy.py`)**:
   - Parses cleaned English text from `data/processed/{doc_id}.json` into structural trees.
   - Skips excluded pages (e.g. Hindi Gazette pages).
   - Filters layout noise, bare page numbers, and Table of Contents dot leaders.
   - Preserves legal hierarchy: `Document -> Chapter/Part -> Section/Regulation/Paragraph -> Clause -> Sub-clause`.

2. **Per-Regulator Heading Matchers**:
   - **RBI**: `Chapter I – Preliminary`, `Part I - CDD`, alphabetical sections (`A. Short Title`), numbered sections (`1.`, `6.`), clauses (`(1)`, `(2)`, `(a)`, `(b)`), and sub-clauses (`(i)`, `(ii)`).
   - **SEBI**: `CHAPTER I: UNIFORM LISTING AGREEMENT`, `Section II-A: Holding of specified securities`, paragraphs (`1.`, `2.`), sub-paragraphs (`2.1`, `2.2`), and clauses (`(a)`, `(b)`, `(i)`).
   - **IRDAI**: `Part - A`, `Chapter 1`, `1. Short Title...`, clauses (`(1)`, `(2)`, `a.`, `b.`), and sub-clauses (`(i)`, `(ii)`).

3. **Node Schema**:
   - `node_id`: Unique identifier (e.g., `{doc_id}#n{count}`).
   - `parent_id`: Identifier of parent node (or `None` for Document root).
   - `level`: Structural depth name (`document`, `chapter`, `part`, `section`, `regulation`, `paragraph`, `subparagraph`, `clause`, `subclause`).
   - `number`: Heading designation (e.g., `"Chapter II"`, `"1."`, `"(1)"`, `"Section II-A"`).
   - `title`: Explicit heading title if present.
   - `text`: Text content directly associated with this node.
   - `page_start` & `page_end`: Span of original page numbers.
   - `children`: List of child `HierarchyNode` objects.

4. **JSON Output**:
   - Hierarchy trees are written to `data/processed/hierarchy/{doc_id}_tree.json`.

## CLI Usage

```powershell
# Parse all processed documents into hierarchy trees
python -m src.structure.run_hierarchy

# Parse with custom directories
python -m src.structure.run_hierarchy --input data/processed --output data/processed/hierarchy
```
