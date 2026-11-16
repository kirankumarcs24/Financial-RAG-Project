PROJECT: Structure-aware hybrid RAG for Indian financial regulations (RBI, SEBI, IRDAI).
RULES:
- Python 3.11, FastAPI backend, type hints, docstrings, small modular files.
- Folder layout: src/{ingestion,structure,indexing,retrieval,generation,api,evaluation}, data/{raw_pdfs,processed}, tests/, frontend/.
- Every answer must be grounded ONLY in retrieved context and must carry citations (doc ID, page, clause).
- If evidence is insufficient, answer exactly: "I could not find sufficient information in the available regulatory documents."
- Never hardcode API keys. Use a .env file and python-dotenv.
- Every module gets a pytest file and a short README section.
- Always show a plan first, then implement. After implementing, run the tests and report results.
- Papers are in papers/: Song (hierarchical node headers for tables, DTC vs UCC collections) and Hu et al. ICCA-RAG (unified multimodal parsing, sparse+dense hybrid storage, LLM query reformulation, BGE-M3, HNSW, structured prompt).
- Document status matters: the 2016 RBI KYC Master Direction is WITHDRAWN and replaced by the 2025 Commercial Banks KYC Directions. Store status (active/withdrawn) in metadata and filter on it.
