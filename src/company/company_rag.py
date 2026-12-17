"""Isolated Company Document RAG engine (BM25 + Qdrant + KV-ER + Provenance).

Strictly isolated from existing regulatory RBI/SEBI/IRDAI indexes:
- Company BM25 index lives in data/company/bm25_index/
- Company Qdrant collection lives in data/company/qdrant_db/ ('company_document_chunks')
Never writes to or reads from financial_regulations_child_chunks or data/bm25_index/.
"""

import logging
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from qdrant_client import models

from config import settings
from src.company.database import CompanyDatabase
from src.company.doc_processor import (
    process_company_pdf,
    save_company_processed_chunks,
)
from src.company.models import (
    CompanyAnswerCitation,
    CompanyChunkRecord,
    CompanyDocumentRecord,
    CompanyEntityRelation,
    CompanyRAGAnswer,
    CompanyRetrievedChunk,
)
from src.generation.generator import sanitize_error_message
from src.indexing.bm25_indexer import BM25Indexer, tokenize_for_bm25
from src.indexing.dense_indexer import DenseIndexer

logger = logging.getLogger(__name__)

COMPANY_QDRANT_COLLECTION = "company_document_chunks"
_CITATION_TAG_RE = re.compile(r"\[Citation:\s*([^\]]+)\]", re.IGNORECASE)


def _normalize_fy(fy: Optional[str]) -> Optional[str]:
    if not fy or not fy.strip():
        return None
    s = fy.strip().upper().replace(" ", "")
    if re.fullmatch(r"\d{4}", s):
        return f"FY{s}"
    return s


class CompanyRAG:
    """Isolated hybrid retrieval and grounded Q&A for company annual reports & filings."""

    def __init__(
        self,
        bm25_dir: Optional[Union[str, Path]] = None,
        qdrant_path: Optional[str] = None,
        collection_name: str = COMPANY_QDRANT_COLLECTION,
        embedder: Optional[Callable[[List[str]], List[List[float]]]] = None,
        allow_dense_fallback: bool = False,
        db: Optional[CompanyDatabase] = None,
        rrf_k: int = 60,
        max_seq_length: Optional[int] = 512,
        embedding_cache_path: Optional[Union[str, Path]] = None,
        upsert_batch_size: int = 48,
    ) -> None:
        self.bm25_dir = Path(bm25_dir) if bm25_dir is not None else Path(settings.company_bm25_dir)
        self.qdrant_path = qdrant_path if qdrant_path is not None else settings.company_qdrant_path
        self.collection_name = collection_name
        self.db = db
        self.rrf_k = max(1, int(rrf_k))
        self.max_seq_length = max_seq_length
        self.upsert_batch_size = max(4, int(upsert_batch_size))

        resolved_cache_path: Optional[Path] = None
        if embedding_cache_path is not None:
            resolved_cache_path = Path(embedding_cache_path)
        elif self.qdrant_path != ":memory:" and embedder is None:
            resolved_cache_path = Path(settings.company_data_dir) / "embedding_cache.db"

        self.bm25_indexer = BM25Indexer()
        self.dense_indexer: Optional[DenseIndexer] = None
        self.dense_available = True
        self.last_dense_error: Optional[str] = None

        try:
            self.dense_indexer = DenseIndexer(
                qdrant_path=self.qdrant_path,
                collection_name=self.collection_name,
                embedder=embedder,
                allow_fallback=allow_dense_fallback,
                max_seq_length=self.max_seq_length,
                cache_path=resolved_cache_path,
            )
        except Exception as exc:
            self.dense_available = False
            self.last_dense_error = str(exc)
            logger.warning("Company dense Qdrant setup unavailable (%s); using BM25 fallback.", exc)

        # Try loading existing persisted BM25 index if present
        if (self.bm25_dir / "bm25_model.pkl").exists() and (self.bm25_dir / "indexed_chunks.json").exists():
            try:
                self.bm25_indexer.load(self.bm25_dir)
            except Exception as exc:
                logger.warning("Could not load existing company BM25 index (%s).", exc)

    def _matches_filters(
        self,
        meta: Dict[str, Any],
        symbol: Optional[str],
        fiscal_year: Optional[str],
        doc_type: Optional[str],
    ) -> bool:
        if symbol:
            if (meta.get("symbol") or "").strip().upper() != symbol.strip().upper():
                return False
        if fiscal_year:
            target_fy = _normalize_fy(fiscal_year)
            chunk_fy = _normalize_fy(meta.get("fiscal_year"))
            if chunk_fy != target_fy:
                return False
        if doc_type:
            if (meta.get("doc_type") or "").strip().lower() != doc_type.strip().lower():
                return False
        return True

    def _chunk_to_dict(self, c: CompanyChunkRecord) -> Dict[str, Any]:
        d = c.model_dump()
        # Keep top-level metadata dict synchronized for BM25Indexer and Qdrant filters
        d["metadata"] = {
            **c.metadata,
            "symbol": c.symbol.upper(),
            "company_name": c.company_name,
            "title": c.title,
            "doc_id": c.doc_id,
            "doc_type": c.doc_type,
            "fiscal_year": _normalize_fy(c.fiscal_year) or c.fiscal_year,
            "reporting_period": c.reporting_period,
            "section_path": c.section_path,
            "chunk_type": c.chunk_type,
            "currency": c.currency,
            "unit": c.unit,
            "source_name": c.source_name,
            "document_reference": c.document_reference,
            "source_url": c.source_url,
            "kv_evidence": list(c.kv_evidence),
            "er_evidence": [er.model_dump() for er in c.er_evidence],
            "status": "active",
        }
        return d

    def index_chunks(
        self,
        chunks: List[CompanyChunkRecord],
        persist_bm25: bool = True,
    ) -> Dict[str, Any]:
        """Index company parent/child chunks into isolated BM25 and Qdrant stores."""
        if not chunks:
            return {"indexed_children": 0, "indexed_parents": 0, "dense_indexed": False}

        # Merge with existing chunks by chunk_id so indexing multiple companies/years is incremental
        child_by_id: Dict[str, Dict[str, Any]] = {
            c["chunk_id"]: c for c in (self.bm25_indexer.chunks or []) if c.get("chunk_id")
        }
        parent_by_id: Dict[str, Dict[str, Any]] = dict(self.bm25_indexer.parent_chunks or {})

        new_children: List[Dict[str, Any]] = []
        new_parents = 0
        for rec in chunks:
            raw_dict = self._chunk_to_dict(rec)
            if rec.is_parent:
                parent_by_id[rec.chunk_id] = raw_dict
                new_parents += 1
            else:
                child_by_id[rec.chunk_id] = raw_dict
                new_children.append(raw_dict)

        all_children = list(child_by_id.values())
        if all_children:
            self.bm25_indexer.build_index(all_children, parent_chunks=parent_by_id)
            if persist_bm25:
                self.bm25_indexer.save(self.bm25_dir)

        dense_indexed = False
        dense_error: Optional[str] = None
        dense_stats: Dict[str, int] = {}
        dense_candidates = [
            c for c in new_children if not bool((c.get("metadata") or {}).get("skip_dense"))
        ]
        if self.dense_indexer is not None and dense_candidates:
            try:
                self.dense_indexer.index_chunks(
                    dense_candidates,
                    batch_size=4,
                    resume=True,
                    upsert_batch_size=self.upsert_batch_size,
                    sort_by_length=True,
                )
                dense_stats = dict(getattr(self.dense_indexer, "last_index_stats", {}) or {})
                for field_key in ("metadata.symbol", "metadata.fiscal_year", "metadata.doc_type"):
                    try:
                        self.dense_indexer.client.create_payload_index(
                            collection_name=self.collection_name,
                            field_name=field_key,
                            field_schema=models.PayloadSchemaType.KEYWORD,
                        )
                    except Exception:
                        pass
                dense_indexed = True
                self.dense_available = True
                self.last_dense_error = None
            except Exception as exc:
                # Degrade gracefully to BM25-only when BGE-M3 weights/embeddings are unavailable
                self.dense_available = False
                self.last_dense_error = str(exc)
                dense_error = str(exc)
                logger.warning(
                    "Company dense embedding failed (%s); BM25 index remains active.", exc
                )

        return {
            "indexed_children": len(new_children),
            "indexed_parents": new_parents,
            "total_children": len(all_children),
            "dense_targeted": len(dense_candidates),
            "dense_skipped": len(new_children) - len(dense_candidates),
            "dense_indexed": dense_indexed,
            "dense_error": dense_error,
            **dense_stats,
        }

    def ingest_pdf(
        self,
        pdf_path: Union[str, Path],
        *,
        symbol: str,
        company_name: str,
        title: Optional[str] = None,
        doc_type: str = "Annual Report",
        fiscal_year: str = "FY2025",
        reporting_period: Optional[str] = None,
        source_name: Optional[str] = None,
        source_url: Optional[str] = None,
        processed_dir: Optional[Union[str, Path]] = None,
        max_pages: Optional[int] = None,
        ocr_fn: Optional[Callable[[Any], Tuple[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Process a company PDF, save processed JSON under data/company/, register DB row, and index."""
        try:
            doc_rec, chunks, proc_stats = process_company_pdf(
                pdf_path,
                symbol=symbol,
                company_name=company_name,
                title=title,
                doc_type=doc_type,
                fiscal_year=fiscal_year,
                reporting_period=reporting_period,
                source_name=source_name,
                source_url=source_url,
                max_pages=max_pages,
                ocr_fn=ocr_fn,
            )
        except (FileNotFoundError, ValueError) as exc:
            logger.warning("Company PDF ingestion failed gracefully: %s", exc)
            return {"success": False, "error": str(exc), "chunks": 0}

        proc_out = (
            Path(processed_dir)
            if processed_dir is not None
            else Path(settings.company_data_dir) / "processed"
        )
        saved_json = save_company_processed_chunks(doc_rec, chunks, proc_out)

        if self.db is not None:
            if self.db.get_company(doc_rec.symbol) is not None:
                self.db.upsert_document(doc_rec)

        idx_stats = self.index_chunks(chunks, persist_bm25=True)
        return {
            "success": True,
            "document": doc_rec,
            "processed_path": str(saved_json),
            **proc_stats,
            **idx_stats,
        }

    def _search_bm25(
        self,
        query: str,
        top_k: int,
        symbol: Optional[str],
        fiscal_year: Optional[str],
        doc_type: Optional[str],
    ) -> List[Tuple[Dict[str, Any], float]]:
        if self.bm25_indexer.bm25 is None or not self.bm25_indexer.chunks:
            return []
        q_tokens = tokenize_for_bm25(query)
        if not q_tokens:
            return []
        raw_scores = self.bm25_indexer.bm25.get_scores(q_tokens)
        scored: List[Tuple[Dict[str, Any], float]] = []
        for chunk, score in zip(self.bm25_indexer.chunks, raw_scores):
            if score <= 0.0:
                continue
            meta = chunk.get("metadata") or chunk
            if not self._matches_filters(meta, symbol=symbol, fiscal_year=fiscal_year, doc_type=doc_type):
                continue
            scored.append((chunk, float(score)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def _search_dense(
        self,
        query: str,
        top_k: int,
        symbol: Optional[str],
        fiscal_year: Optional[str],
        doc_type: Optional[str],
    ) -> List[Tuple[Dict[str, Any], float]]:
        if self.dense_indexer is None or not self.dense_available:
            return []
        if not self.dense_indexer.client.collection_exists(self.collection_name):
            return []

        try:
            q_vecs = self.dense_indexer.embed_texts([query])
        except Exception as exc:
            self.dense_available = False
            self.last_dense_error = str(exc)
            logger.warning("Company dense query embedding failed (%s); falling back to BM25.", exc)
            return []

        if not q_vecs or not q_vecs[0]:
            return []

        must_conds: List[models.Condition] = []
        if symbol:
            must_conds.append(
                models.FieldCondition(
                    key="metadata.symbol",
                    match=models.MatchValue(value=symbol.strip().upper()),
                )
            )
        if fiscal_year:
            norm_fy = _normalize_fy(fiscal_year)
            if norm_fy:
                must_conds.append(
                    models.FieldCondition(
                        key="metadata.fiscal_year",
                        match=models.MatchValue(value=norm_fy),
                    )
                )
        if doc_type:
            must_conds.append(
                models.FieldCondition(
                    key="metadata.doc_type",
                    match=models.MatchValue(value=doc_type.strip()),
                )
            )

        q_filter = models.Filter(must=must_conds) if must_conds else None
        response = self.dense_indexer.client.query_points(
            collection_name=self.collection_name,
            query=q_vecs[0],
            query_filter=q_filter,
            score_threshold=0.0001,
            limit=top_k,
        )
        return [(pt.payload, float(pt.score)) for pt in response.points]

    def _build_retrieved_chunk(
        self,
        raw: Dict[str, Any],
        bm25_score: Optional[float],
        dense_score: Optional[float],
        rrf_score: float,
    ) -> CompanyRetrievedChunk:
        meta = raw.get("metadata") or {}
        pid = raw.get("parent_chunk_id")
        parent_ctx: Optional[str] = None
        if pid and pid in self.bm25_indexer.parent_chunks:
            p = self.bm25_indexer.parent_chunks[pid]
            parent_ctx = p.get("text") or p.get("full_content")

        raw_kv = raw.get("kv_evidence") if raw.get("kv_evidence") is not None else meta.get("kv_evidence", [])
        raw_er = raw.get("er_evidence") if raw.get("er_evidence") is not None else meta.get("er_evidence", [])
        er_objs = [
            er if isinstance(er, CompanyEntityRelation) else CompanyEntityRelation(**er)
            for er in (raw_er or [])
        ]

        return CompanyRetrievedChunk(
            chunk_id=raw.get("chunk_id", ""),
            parent_chunk_id=pid,
            doc_id=raw.get("doc_id") or meta.get("doc_id", ""),
            symbol=meta.get("symbol") or raw.get("symbol", ""),
            company_name=meta.get("company_name") or raw.get("company_name", ""),
            title=meta.get("title") or raw.get("title", ""),
            doc_type=meta.get("doc_type") or raw.get("doc_type", "Annual Report"),
            fiscal_year=meta.get("fiscal_year") or raw.get("fiscal_year", ""),
            reporting_period=meta.get("reporting_period") or raw.get("reporting_period", ""),
            section_path=raw.get("section_path") or meta.get("section_path", ""),
            page_start=int(raw.get("page_start", 1)),
            page_end=int(raw.get("page_end", 1)),
            chunk_type=raw.get("chunk_type") or meta.get("chunk_type", "narrative"),
            text=raw.get("text", ""),
            context_header=raw.get("context_header", ""),
            full_content=raw.get("full_content", ""),
            parent_context=parent_ctx,
            kv_evidence=list(raw_kv or []),
            er_evidence=er_objs,
            currency=raw.get("currency") or meta.get("currency"),
            unit=raw.get("unit") or meta.get("unit"),
            source_name=raw.get("source_name") or meta.get("source_name", ""),
            document_reference=raw.get("document_reference") or meta.get("document_reference", ""),
            source_url=raw.get("source_url") or meta.get("source_url"),
            bm25_score=bm25_score,
            dense_score=dense_score,
            rrf_score=rrf_score,
            final_score=rrf_score,
        )

    def retrieve(
        self,
        query: str,
        *,
        symbol: Optional[str] = None,
        fiscal_year: Optional[str] = None,
        doc_type: Optional[str] = None,
        top_k: int = 5,
    ) -> List[CompanyRetrievedChunk]:
        """Hybrid company retrieval (BM25 + Dense RRF), deduplicated with parent context."""
        if not query or not query.strip():
            return []

        fetch_limit = max(top_k * 3, 25)
        bm25_hits = self._search_bm25(query, fetch_limit, symbol, fiscal_year, doc_type)
        dense_hits = self._search_dense(query, fetch_limit, symbol, fiscal_year, doc_type)

        candidates: Dict[str, Dict[str, Any]] = {}
        for rank_idx, (raw, score) in enumerate(bm25_hits, start=1):
            cid = raw.get("chunk_id", "")
            if not cid:
                continue
            candidates[cid] = {
                "raw": raw,
                "bm25_score": float(score),
                "dense_score": None,
                "rrf_score": 1.0 / (self.rrf_k + rank_idx),
            }

        for rank_idx, (payload, score) in enumerate(dense_hits, start=1):
            cid = payload.get("chunk_id", "")
            if not cid:
                continue
            if cid not in candidates:
                candidates[cid] = {
                    "raw": payload,
                    "bm25_score": None,
                    "dense_score": float(score),
                    "rrf_score": 0.0,
                }
            else:
                candidates[cid]["dense_score"] = float(score)
            candidates[cid]["rrf_score"] += 1.0 / (self.rrf_k + rank_idx)

        if not candidates:
            return []

        ranked = sorted(candidates.values(), key=lambda x: x["rrf_score"], reverse=True)
        results: List[CompanyRetrievedChunk] = []
        for entry in ranked:
            chunk = self._build_retrieved_chunk(
                raw=entry["raw"],
                bm25_score=entry["bm25_score"],
                dense_score=entry["dense_score"],
                rrf_score=entry["rrf_score"],
            )
            # Defensive post-filter enforcement
            if not self._matches_filters(chunk.model_dump(), symbol, fiscal_year, doc_type):
                continue
            results.append(chunk)
            if len(results) >= top_k:
                break

        return results

    def answer_question(
        self,
        question: str,
        *,
        symbol: Optional[str] = None,
        fiscal_year: Optional[str] = None,
        doc_type: Optional[str] = None,
        top_k: int = 5,
        generator: Optional[Any] = None,
    ) -> CompanyRAGAnswer:
        """Retrieve company evidence and optionally synthesize a cited answer via existing Gemini client."""
        chunks = self.retrieve(
            question,
            symbol=symbol,
            fiscal_year=fiscal_year,
            doc_type=doc_type,
            top_k=top_k,
        )
        warnings: List[str] = []
        if not self.dense_available and self.last_dense_error:
            warnings.append("Dense embedding service unavailable; retrieved using lexical BM25 fallback.")

        if not chunks:
            return CompanyRAGAnswer(
                question=question,
                symbol=symbol.upper() if symbol else None,
                fiscal_year=_normalize_fy(fiscal_year),
                answer=(
                    "I could not find enough information in the available official documents for this "
                    "company to answer this confidently."
                ),
                retrieved_chunks=[],
                abstained=True,
                is_fully_verified=False,
                warnings=warnings,
            )

        if generator is None or not getattr(generator, "has_key", False) or getattr(generator, "client", None) is None:
            return CompanyRAGAnswer(
                question=question,
                symbol=symbol.upper() if symbol else None,
                fiscal_year=_normalize_fy(fiscal_year),
                answer="",
                retrieved_chunks=chunks,
                abstained=False,
                is_fully_verified=False,
                warnings=warnings + ["LLM synthesis skipped or unconfigured; retrieved company evidence is attached."],
            )

        permitted_ids = [c.chunk_id for c in chunks]
        context_blocks = []
        for idx, c in enumerate(chunks, start=1):
            kv_block = ("\nKV Evidence: " + "; ".join(c.kv_evidence)) if c.kv_evidence else ""
            context_blocks.append(
                f"--- SOURCE {idx} ---\n"
                f"Chunk ID: {c.chunk_id}\n"
                f"Company: {c.company_name} ({c.symbol}) | Doc: {c.title} ({c.fiscal_year})\n"
                f"Section: {c.section_path} | Pages: {c.page_start}-{c.page_end}{kv_block}\n"
                f"Verbatim Text:\n{c.text}\n"
            )

        prompt = (
            "You are explaining a company's official report to a reader with no finance or accounting background.\n"
            "STRICT RULES:\n"
            "1. Answer ONLY using the retrieved report sources below. NEVER invent, estimate, or alter any financial figures or facts.\n"
            "2. Lead with the most important result in 2-3 simple sentences under `### Simple answer`.\n"
            "3. Explain any financial or accounting terms (such as profit margin, debt, cash flow, or NPA) in plain everyday English under `### What this means`.\n"
            "4. List key verified facts as short bullets under `### Key points from the report`.\n"
            "5. If a figure or topic is missing from the sources, say clearly what could not be confirmed from the available report.\n"
            "6. Use short sentences, small paragraphs, and never repeat the user's question.\n"
            f"7. Cite every factual claim inline using exact tags [Citation: <chunk_id>] from permitted IDs: {permitted_ids}\n\n"
            + "\n".join(context_blocks)
            + f"\nQuestion: {question}"
        )

        if hasattr(generator, "generate_text"):
            answer_text, _used_model, err_cat, err_msg = generator.generate_text(
                prompt,
                temperature=0.0,
                use_fallbacks=True,
            )
            if err_msg:
                return CompanyRAGAnswer(
                    question=question,
                    symbol=symbol.upper() if symbol else None,
                    fiscal_year=_normalize_fy(fiscal_year),
                    answer="",
                    retrieved_chunks=chunks,
                    abstained=False,
                    is_fully_verified=False,
                    error=err_msg,
                    warnings=warnings,
                )
        else:
            from src.generation.generator import classify_gemini_error, _error_tag_for_category

            try:
                resp = generator.client.models.generate_content(
                    model=generator.model_name,
                    contents=prompt,
                )
                answer_text = (resp.text or "").strip()
            except Exception as exc:
                sanitized = sanitize_error_message(
                    str(exc), getattr(generator, "api_key", None)
                )
                tag = _error_tag_for_category(classify_gemini_error(exc))
                return CompanyRAGAnswer(
                    question=question,
                    symbol=symbol.upper() if symbol else None,
                    fiscal_year=_normalize_fy(fiscal_year),
                    answer="",
                    retrieved_chunks=chunks,
                    abstained=False,
                    is_fully_verified=False,
                    error=f"[{tag}] {sanitized}",
                    warnings=warnings,
                )

        chunk_map = {c.chunk_id: c for c in chunks}
        citations: List[CompanyAnswerCitation] = []
        seen_cids = set()
        all_valid = True

        for match in _CITATION_TAG_RE.finditer(answer_text):
            cid = match.group(1).strip()
            if cid in seen_cids:
                continue
            seen_cids.add(cid)
            if cid in chunk_map:
                ch = chunk_map[cid]
                citations.append(
                    CompanyAnswerCitation(
                        chunk_id=cid,
                        doc_id=ch.doc_id,
                        symbol=ch.symbol,
                        title=ch.title,
                        fiscal_year=ch.fiscal_year,
                        section_path=ch.section_path,
                        page_start=ch.page_start,
                        page_end=ch.page_end,
                        source_name=ch.source_name,
                        is_valid=True,
                    )
                )
            else:
                all_valid = False
                citations.append(
                    CompanyAnswerCitation(
                        chunk_id=cid,
                        doc_id="",
                        symbol="",
                        title="",
                        fiscal_year="",
                        section_path="",
                        page_start=0,
                        page_end=0,
                        source_name="",
                        is_valid=False,
                    )
                )

        return CompanyRAGAnswer(
            question=question,
            symbol=symbol.upper() if symbol else None,
            fiscal_year=_normalize_fy(fiscal_year),
            answer=answer_text,
            citations=citations,
            retrieved_chunks=chunks,
            is_fully_verified=(bool(citations) and all_valid),
            abstained=False,
            warnings=warnings,
        )

    def close(self) -> None:
        if self.dense_indexer is not None:
            self.dense_indexer.close()
