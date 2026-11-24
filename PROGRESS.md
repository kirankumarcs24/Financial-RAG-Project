# Project Progress & Roadmap: Financial Regulations Hybrid RAG

Project tracking and architectural decisions for Structure-Aware Hybrid RAG on Indian Financial Regulations (RBI, SEBI, IRDAI).

> **Note**: Update this file at the end of every task.

---

## 1. Pipeline Stages

| Stage | Status | Description |
|---|---|---|
| **Ingestion** | **DONE** | Unified multimodal parsing (ICCA-RAG Alg. 1), digital text extraction (PyMuPDF), optional OCR fallback, table extraction (pdfplumber), metadata extraction, Gazette language detection/filtering, and line-level header/Devanagari cleaning. |
| **Hierarchy** | **DONE** | Document tree extraction (`Document -> Chapter/Part -> Section/Regulation/Paragraph -> Clause -> Sub-clause`) with domain-specific heading regex matchers for RBI, SEBI, and IRDAI. Output saved to `data/processed/hierarchy/{doc_id}_tree.json`. |
| **Chunking** | **DONE** | Structure-aware parent-child chunking (500–800 tokens, 50–100 overlap) preserving clause boundaries and Song et al. context headers. Output in `data/processed/chunks/{doc_id}_chunks.json`. |
| **Table Processing** | **TODO** | Song et al. hierarchical node headers for tables (flattening rows into path-aware text representations). |
| **Indexing** | **DONE** | Dual sparse (BM25Okapi) and dense (Qdrant with 1024-dim embeddings) indexing over 2,684 child chunks, with deterministic offline fallback and metadata payload filtering (`status`, `regulator`, `doc_id`). Output in `data/bm25_index` and `data/qdrant_db`. |
| **Retrieval** | **DONE** | Structure-aware hybrid retrieval combining BM25 lexical scores and Qdrant dense vector similarity via Reciprocal Rank Fusion (RRF, $k=60$), regulatory lifecycle filtering (default exclude withdrawn), regulator filtering, parent context expansion, and optional cross-encoder reranking. CLI in `src.retrieval.run`. |
| **Generation & Citation Verification** | **DONE** | Grounded answer generation using official `google-genai` SDK (`gemini-2.5-flash`), inline citation tags (`[Citation: <chunk_id>]`), multi-attribute metadata validation against retrieved chunks, strict withdrawn-document safeguards (explicit document identification & non-current-law caveats), and distinct error handling for missing `GEMINI_API_KEY` vs evidence abstention. CLI in `src.generation.run`. |
| **API & UI** | **DONE** | FastAPI backend (`GET /health`, `POST /ask`, `POST /retrieve`) with lazy singletons, Pydantic validation, and CORS; React 18 + Vite + TypeScript frontend ("ReguLens") with institutional aesthetic, interactive citation-to-evidence navigation, real document library metrics, and 9-stage architecture explanation. |
| **Evaluation** | **TODO** | Faithfulness, context recall, citation verification benchmarks, and lifecycle status filtering tests. |

---

## 2. Key Design Decisions

1. **Separate Collections for Text, Tables, and Forms (Song et al. DTC vs UCC)**:
   - Text chunks, tabular nodes, and schedule/form records are indexed into separate Qdrant collections/namespaces rather than mixing them into an undifferentiated pool (Document Tree Context vs Unified Chunk Collection).
2. **Hybrid BM25 + BGE-M3 + RRF + Reranking (Hu et al. ICCA-RAG)**:
   - Exact circular references, section numbers, and dates require sparse BM25 indexing.
   - Conceptual legal queries require dense embeddings (`BAAI/bge-m3`).
   - Merged using Reciprocal Rank Fusion ($k=60$) and refined with a cross-encoder reranker.
3. **Lifecycle Status Filtering for Withdrawn Documents**:
   - The 2016 RBI KYC Master Direction is **withdrawn** and superseded by the 2025 Commercial Banks KYC Directions.
   - Document status (`active` / `withdrawn`) is recorded in metadata and strictly filtered at retrieval time so queries default to active regulations unless historical comparison is requested.
4. **English-Only Filtering of Bilingual Gazette PDFs**:
   - Bilingual Gazette notifications (e.g. IRDAI) feature Hindi and English text in a single file.
   - Per-page Devanagari share detection excludes non-English pages downstream (`"excluded": true`).
   - Mixed boundary pages with substantial English body text (e.g. IRDAI Page 18) are preserved as English.
   - Line-level cleaning strips Devanagari lines, running Gazette headers/footers, and bare page numbers, tracking them in `removed_lines` for complete auditability.
5. **Grounded Answer Generation & Multi-Attribute Citation Verification**:
   - Built on the official `google-genai` SDK with configurable model (`gemini-2.5-flash`).
   - Strict Grounding: Strict context prompt mandates that all factual statements carry inline `[Citation: <chunk_id>]` tags.
   - Multi-Attribute Verification: Validates citation chunk existence, regulator, document ID, status, page bounds, and section paths against retrieved chunks.
   - Withdrawn-Document Safeguards: Enforces explicit document-level identification and non-current-law disclaimers whenever superseded regulations are referenced.
   - Clean Error Separation: Distinguishes missing `GEMINI_API_KEY` configuration errors from regulatory evidence abstention.

---

## 3. Documents in `data/raw_pdfs` and Lifecycle Status

| Document File | Regulator | Doc Type | Status | Total Pages | English Pages | Hindi Pages | First English Page | Tables Detected |
|---|---|---|---|---|---|---|---|---|
| `rbi_kyc_commercial_banks_2025.pdf` | RBI | Directions | **active** | 101 | 101 | 0 | 1 | 3 |
| `rbi_kyc_md_2016_withdrawn.pdf` | RBI | Master Direction | **withdrawn** | 107 | 107 | 0 | 1 | 15 |
| `sebi_lodr_master_circular_2024.pdf` | SEBI | Master Circular | **active** | 261 | 261 | 0 | 1 | 179 |
| `irdai_pphi_2024.pdf` | IRDAI | Regulation | **active** | 32 | 15 | 17 | 18 | 0 |

---

## 4. Execution & Testing Commands

All commands run with the `.venv` Python environment:

- **Ingestion Pipeline**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.ingestion.run --input data/raw_pdfs
  ```
- **Structure / Hierarchy Extraction**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.structure.run_hierarchy
  ```
- **Chunking Pipeline**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.structure.run_chunking
  ```
- **Indexing Pipeline**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.indexing.run
  ```
- **Hybrid Retrieval CLI**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.retrieval.run --query "Customer Due Diligence procedure" --regulator RBI
  ```
- **Generation & Citation CLI**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.generation.run --query "When must banks perform Customer Due Diligence?" --regulator RBI
  ```
- **FastAPI Backend**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload --port 8000
  ```
- **React Frontend Development Server**:
  ```powershell
  cd C:\Mini_project\fin_reg_rag\frontend
  npm run dev
  ```
- **React Frontend Production Build**:
  ```powershell
  cd C:\Mini_project\fin_reg_rag\frontend
  npm run build
  npm run preview
  ```
- **Evaluation Benchmark** (Upcoming):
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m src.evaluation.run
  ```
- **Test Suite**:
  ```powershell
  C:\Mini_project\fin_reg_rag\.venv\Scripts\python.exe -m pytest
  ```

---

## 5. Known Issues & Investigation Items

1. **SEBI Table Over-Detection**:
   - `sebi_lodr_master_circular_2024.pdf` reports 179 detected tables across 261 pages.
   - Heuristics in `pdfplumber` capture bordered layout boxes and procedural formatting as tables; table validation and filtering rules in `src/structure` will need post-filtering.
2. **IRDAI Table Extraction**:
   - `irdai_pphi_2024.pdf` reports 0 detected tables. The schedules in this Gazette notification use borderless or dotted-line layouts not recognized by standard grid detection; specialized schedule parsers in `src/structure` will address this.
