# Structure-Aware Hybrid RAG for Indian Financial Regulations

A high-precision, structure-aware hybrid Retrieval-Augmented Generation (RAG) system tailored for Indian financial regulatory frameworks issued by **RBI**, **SEBI**, and **IRDAI**.

---

## 📌 Architecture & Design Principles

Based on findings and architectures from:
- **Song et al.** — Hierarchical node headers for tables, DTC (Document Tree Context) vs UCC (Unified Chunk Collection).
- **Hu et al. (ICCA-RAG)** — Unified multimodal parsing, sparse + dense hybrid storage, LLM query reformulation, BGE-M3 embeddings, HNSW vector indexing, and structured prompt generation.

### Strict Regulatory Rules & Grounding
1. **Strict Context Grounding**: Every answer is grounded *strictly and only* in the retrieved context with explicit citations (`doc ID`, `page`, `clause`).
2. **Rejection Safeguard**: If evidence is insufficient, the system returns exactly:
   > *"I could not find sufficient information in the available regulatory documents."*
3. **Document Lifecycle & Status Filtering**:
   - The **2016 RBI KYC Master Direction** is **WITHDRAWN**.
   - The **2025 Commercial Banks KYC Directions** is **ACTIVE** and supersedes it.
   - Status (`active` / `withdrawn`) is tracked in chunk metadata and strictly filtered during retrieval.

---

## 📁 Repository Structure

```
fin_reg_rag/
├── RULES.md                  # Project rules and invariants
├── config.py                 # Central configuration and tunable parameters
├── requirements.txt          # Core dependencies
├── requirements-optional.txt # Heavy optional parsing/evaluation packages
├── .env.example              # Sample environment configuration
├── data/
│   ├── raw_pdfs/             # Source PDFs (RBI, SEBI, IRDAI)
│   └── processed/            # Parsed structural chunks and tables
├── papers/                   # Research papers grounding the methodology
├── src/
│   ├── ingestion/            # PDF ingestion and OCR extractors
│   ├── structure/            # Table & clause hierarchical parser (Song et al.)
│   ├── indexing/             # Sparse (BM25) and Dense (Qdrant) indexing
│   ├── retrieval/            # Hybrid search, RRF fusion, and reranking
│   ├── generation/           # Query reformulation and grounded synthesis
│   ├── api/                  # FastAPI backend server
│   └── evaluation/           # RAG benchmark and citation verification
├── tests/                    # Unit and integration test suites
└── frontend/                 # Web interface
```

---

## 🧩 Module Overview

### 1. `src/ingestion`
Implements the unified multimodal parsing workflow from **ICCA-RAG (Algorithm 1)**:
- **Page Classification**: Classifies pages as `text` vs `scanned` based on character density.
- **Digital Extraction & OCR**: Extracts digital text via `pymupdf`; provides optional graceful OCR fallback (`pytesseract` -> `paddleocr` -> `needs_ocr`).
- **Table Extraction**: Uses `pdfplumber` to extract tables, captions above tables, and row records while filtering empty/tiny tables.
- **Metadata Extraction**: Extracts regulator (`RBI`, `SEBI`, `IRDAI`), `doc_type`, `reference_number`, dates, and lifecycle `status` from `data/doc_status.json`.
- **CLI**: Run with `python -m src.ingestion.run --input data/raw_pdfs`.

### 2. `src/structure`
Implements structure-aware parsing inspired by Song et al., transforming tables into hierarchical node representations and preserving regulatory hierarchy (Chapters, Sections, Subsections, Clauses).

### 3. `src/indexing`
Maintains dual index storage:
- **Sparse Index**: Inverted lexical index via `rank_bm25` for exact clause numbers, dates, and circular references.
- **Dense Index**: `qdrant-client` backed by dense vectors (`BAAI/bge-m3`) with HNSW indexing.
- Stores document metadata including document status (`active` vs. `withdrawn`).

### 4. `src/retrieval`
Performs hybrid search combining dense similarity scores with BM25 keyword matching via Reciprocal Rank Fusion (RRF, default $k=60$) and reranks candidates (default top 25 down to top 5).

### 5. `src/generation`
Grounded regulatory answer generation powered by Google Gen AI (`google-genai`, `gemini-2.5-flash`):
- **Strict Grounding**: Context-only answering; exact refusal string when evidence is insufficient (`settings.insufficient_evidence_message`).
- **Inline Citation Tags**: Generates structured citations (`[Citation: <chunk_id>]`).
- **Multi-Attribute Citation Validation**: `CitationValidator` validates existence, `doc_id`, `regulator`, `status`, page range bounds, and section paths.
- **Withdrawn Safeguards**: Strictly flags references to withdrawn regulations (e.g. RBI KYC 2016) and enforces document-level identification and non-current-law caveats.
- **CLI**: Run with `python -m src.generation.run --query "When must banks perform Customer Due Diligence?" --regulator RBI`.

### 6. `src/api`
FastAPI backend with three endpoints, lazy-loaded retriever/generator, Pydantic validation, and configurable CORS:

| Endpoint | Method | Description |
|---|---|---|
| `/health` | `GET` | Service readiness, index status, and Gemini configuration. Never exposes secrets. |
| `/ask` | `POST` | Full RAG pipeline: retrieve → generate → validate citations. |
| `/retrieve` | `POST` | Retrieve evidence chunks without LLM generation. |

**Example — `GET /health`:**
```bash
curl http://localhost:8000/health
```
```json
{
  "status": "ok",
  "version": "1.0.0",
  "gemini_configured": true,
  "gemini_model": "gemini-2.5-flash",
  "bm25_index_exists": true,
  "qdrant_db_exists": true,
  "documents": ["irdai_pphi_2024_chunks.json", "rbi_kyc_commercial_banks_2025_chunks.json", ...],
  "warnings": []
}
```

**Example — `POST /ask`:**
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "When must banks perform Customer Due Diligence?", "regulator": "RBI", "top_k": 5}'
```
```json
{
  "question": "When must banks perform Customer Due Diligence?",
  "answer": "Banks must carry out CDD at account commencement [Citation: rbi_kyc_commercial_banks_2025_c_0042].",
  "citations": [
    {
      "chunk_id": "rbi_kyc_commercial_banks_2025_c_0042",
      "doc_id": "rbi_kyc_commercial_banks_2025",
      "regulator": "RBI",
      "title": "Reserve Bank of India (Know Your Customer) Directions, 2025",
      "section_path": "Chapter IV / Section 15",
      "page_start": 14,
      "page_end": 15,
      "status": "active",
      "is_valid": true,
      "validation_errors": []
    }
  ],
  "abstained": false,
  "is_fully_verified": true,
  "citation_validation": {"total_citations": 1, "valid_citations": 1, "all_valid": true, ...},
  "retrieved_chunk_ids": ["rbi_kyc_commercial_banks_2025_c_0042"],
  "warnings": [],
  "model_name": "gemini-2.5-flash",
  "error": null
}
```

**Example — `POST /retrieve`:**
```bash
curl -X POST http://localhost:8000/retrieve \
  -H "Content-Type: application/json" \
  -d '{"question": "SEBI disclosure obligations", "regulator": "SEBI", "top_k": 3}'
```
```json
{
  "question": "SEBI disclosure obligations",
  "regulator_filter": "SEBI",
  "include_withdrawn": false,
  "total_retrieved": 3,
  "chunks": [{"chunk_id": "...", "regulator": "SEBI", "title": "...", "status": "active", ...}]
}
```

**Input validation:**
- `question` — required, non-blank, max 2000 chars.
- `regulator` — optional; must be `RBI`, `SEBI`, or `IRDAI` (case-insensitive).
- `include_withdrawn` — boolean, default `false`; withdrawn documents excluded unless explicitly requested.
- `top_k` — integer 1–25, default 5.

**CORS:** Set `CORS_ALLOW_ORIGINS=http://localhost:3000` in `.env` for local React development. Default is empty (no cross-origin access).

**Start the server:**
```powershell
.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload --port 8000
```

### 7. `src/evaluation`
Provides testing harness for citation verification, retrieval recall, and faithfulness benchmarks.

---

## ⚙️ Windows Setup Instructions

### 1. Prerequisites
- **Windows 10 / 11**
- **Python 3.11+** installed and available in PATH.
- **Git** (optional, for version control)

### 2. Create Virtual Environment
Open PowerShell in the project root (`c:\Mini_project\fin_reg_rag`):

```powershell
# Create a virtual environment named .venv
python -m venv .venv
```

### 3. Activate Virtual Environment
```powershell
# Set execution policy if script execution is restricted
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process

# Activate the virtual environment
.\.venv\Scripts\Activate.ps1
```

### 4. Install Dependencies
Install only the core dependencies:
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*(Optional heavy packages for OCR and evaluation can be installed when needed via `pip install -r requirements-optional.txt`)*

### 5. Environment Configuration
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` to supply `GEMINI_API_KEY` for generation and optionally `CORS_ALLOW_ORIGINS` for the React frontend. See `.env.example` for all variables.

### 6. Run Test Suite
```powershell
pytest -v
```

---

## 🎛️ Tunable Parameters (`config.py`)

| Parameter | Default | Range / Description |
| :--- | :---: | :--- |
| `chunk_size` | `600` | Allowed: 500–800 tokens |
| `chunk_overlap` | `80` | Allowed: 50–100 tokens |
| `top_k` | `25` | Initial candidate retrieval limit |
| `rerank_top_n` | `5` | Top reranked chunks retained for generation |
| `rrf_k` | `60` | Reciprocal Rank Fusion smoothing parameter |
