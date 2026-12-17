"""Expanded Regulatory Intelligence package for ReguLens.

Provides:
- SQLite lifecycle & source metadata registry (src/regulatory/source_registry.py)
- Official domain allowlist, SSRF validation, and incremental PDF ingestion (src/regulatory/ingestion_pipeline.py)
- Isolated in-memory user-uploaded regulatory PDF store (src/regulatory/user_doc_store.py)
- Synonym/typo query normalization, lifecycle ranking, and general education vs regulatory interpretation helpers (src/regulatory/query_enhancer.py)
"""
