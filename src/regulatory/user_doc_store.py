"""Isolated in-memory store for user-uploaded regulatory PDFs.

Completely separate from data/bm25_index, data/qdrant_db, data/raw_pdfs, and
RegulatorySourceRegistry so user uploads are NEVER treated as official corpus law.
"""

from collections import OrderedDict
from datetime import datetime, timezone
import logging
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

import pymupdf

from config import settings
from src.indexing.bm25_indexer import BM25Indexer, tokenize_for_bm25
from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.retrieval.hybrid_retriever import RetrievedChunk

logger = logging.getLogger(__name__)


class UserRegulatoryDocValidationError(ValueError):
    """Raised when a user-uploaded PDF fails format or size checks."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


class UserRegulatoryDocNotFoundError(KeyError):
    """Raised when a user document session does not exist or has expired."""


class UserRegulatoryDocSession:
    """In-memory BM25-indexed container for one user-provided regulatory PDF."""

    def __init__(
        self,
        *,
        user_doc_id: str,
        filename: str,
        title: str,
        page_count: int,
        raw_pdf_bytes: bytes,
        child_chunks: List[Dict[str, Any]],
        parent_map: Dict[str, Dict[str, Any]],
        created_at: float,
    ) -> None:
        self.user_doc_id = user_doc_id
        self.filename = filename
        self.title = title
        self.page_count = page_count
        self.raw_pdf_bytes = raw_pdf_bytes
        self.child_chunks = child_chunks
        self.parent_map = parent_map
        self.created_at = created_at
        self.last_accessed = created_at
        self.uploaded_at = datetime.now(timezone.utc).isoformat()
        self.bm25 = BM25Indexer()
        if child_chunks:
            self.bm25.build_index(child_chunks, parent_chunks=parent_map)

    def search(self, query: str, top_k: int = 5) -> List[RetrievedChunk]:
        if not self.child_chunks or self.bm25.bm25 is None:
            return []

        hits = self.bm25.search(query=query, top_k=max(1, top_k), include_withdrawn=True)
        seen_ids = set()
        results: List[RetrievedChunk] = []

        def _append(raw: Dict[str, Any], score: float) -> None:
            cid = str(raw.get("chunk_id") or "")
            if not cid or cid in seen_ids or score <= 0.0:
                return
            seen_ids.add(cid)
            pid = raw.get("parent_chunk_id")
            parent_ctx = self.parent_map.get(pid, {}).get("text") if pid else None
            results.append(
                RetrievedChunk(
                    chunk_id=cid,
                    parent_chunk_id=pid,
                    doc_id=self.user_doc_id,
                    node_id=str(raw.get("node_id") or cid),
                    regulator="USER_UPLOAD",
                    title=self.title,
                    reference_number="User-Provided PDF (Unverified)",
                    status="user_provided",
                    section_path=str(raw.get("section_path") or "Uploaded Document"),
                    clause=raw.get("clause"),
                    level=str(raw.get("level") or "clause"),
                    page_start=int(raw.get("page_start") or 1),
                    page_end=int(raw.get("page_end") or 1),
                    text=str(raw.get("text") or ""),
                    context_header=str(raw.get("context_header") or ""),
                    full_content=str(raw.get("full_content") or raw.get("text") or ""),
                    parent_context=parent_ctx,
                    bm25_score=round(float(score), 4),
                    final_score=round(float(score), 4),
                    metadata={
                        **dict(raw.get("metadata") or {}),
                        "source_origin": "user_uploaded",
                        "status": "user_provided",
                        "doc_type": "User-Provided PDF",
                    },
                )
            )

        for raw, score in hits:
            _append(raw, float(score))

        # Lexical overlap supplement for compact 1-3 page PDFs where BM25 IDF <= 0
        if len(results) < top_k and self.bm25.chunks:
            stop = {"is", "the", "a", "an", "for", "of", "and", "or", "to", "in", "what", "are", "this"}
            q_tokens = [t for t in tokenize_for_bm25(query) if t not in stop and len(t) >= 3]
            q_set = set(q_tokens)
            scored_overlap: List[Tuple[Dict[str, Any], float]] = []
            for raw, doc_tokens in zip(self.bm25.chunks, self.bm25.corpus_tokens):
                cid = str(raw.get("chunk_id") or "")
                if not cid or cid in seen_ids:
                    continue
                matches = q_set & set(doc_tokens)
                if matches:
                    scored_overlap.append((raw, float(len(matches))))
            scored_overlap.sort(key=lambda pair: pair[1], reverse=True)
            for raw, score in scored_overlap[: max(1, top_k - len(results))]:
                _append(raw, score)

        return results[:top_k]

    def get_chunks_by_ids(self, chunk_ids: List[str]) -> List[RetrievedChunk]:
        by_id = {c["chunk_id"]: c for c in self.child_chunks}
        out: List[RetrievedChunk] = []
        for cid in chunk_ids:
            raw = by_id.get(cid)
            if not raw:
                continue
            pid = raw.get("parent_chunk_id")
            parent_ctx = self.parent_map.get(pid, {}).get("text") if pid else None
            out.append(
                RetrievedChunk(
                    chunk_id=cid,
                    parent_chunk_id=pid,
                    doc_id=self.user_doc_id,
                    node_id=str(raw.get("node_id") or cid),
                    regulator="USER_UPLOAD",
                    title=self.title,
                    reference_number="User-Provided PDF (Unverified)",
                    status="user_provided",
                    section_path=str(raw.get("section_path") or "Uploaded Document"),
                    clause=raw.get("clause"),
                    level=str(raw.get("level") or "clause"),
                    page_start=int(raw.get("page_start") or 1),
                    page_end=int(raw.get("page_end") or 1),
                    text=str(raw.get("text") or ""),
                    context_header=str(raw.get("context_header") or ""),
                    full_content=str(raw.get("full_content") or raw.get("text") or ""),
                    parent_context=parent_ctx,
                    metadata={
                        **dict(raw.get("metadata") or {}),
                        "source_origin": "user_uploaded",
                        "status": "user_provided",
                    },
                )
            )
        return out


class InMemoryUserRegDocStore:
    """Bounded in-memory store for user-provided regulatory PDFs."""

    def __init__(
        self,
        *,
        max_sessions: int = 16,
        ttl_seconds: Optional[int] = None,
        max_upload_bytes: Optional[int] = None,
        time_fn: Callable[[], float] = time.time,
    ) -> None:
        self.max_sessions = max_sessions
        self.ttl_seconds = ttl_seconds or settings.insurance_session_ttl_seconds
        self.max_upload_bytes = (
            max_upload_bytes or (settings.regulatory_user_doc_max_upload_mb * 1024 * 1024)
        )
        self._time_fn = time_fn
        self._lock = threading.RLock()
        self._sessions: "OrderedDict[str, UserRegulatoryDocSession]" = OrderedDict()

    def _evict_expired_locked(self) -> None:
        now = self._time_fn()
        expired = [
            uid for uid, s in self._sessions.items()
            if (now - s.last_accessed) > self.ttl_seconds
        ]
        for uid in expired:
            self._sessions.pop(uid, None)

    def create_from_pdf(
        self,
        raw_bytes: bytes,
        filename: str,
        *,
        title_hint: Optional[str] = None,
    ) -> UserRegulatoryDocSession:
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename or "user_doc.pdf").name).strip("._") or "user_doc.pdf"
        if not (filename or "").strip().lower().endswith(".pdf"):
            raise UserRegulatoryDocValidationError("Only .pdf documents are supported.", status_code=422)
        if not raw_bytes:
            raise UserRegulatoryDocValidationError("Uploaded PDF is empty.", status_code=422)
        if len(raw_bytes) > self.max_upload_bytes:
            raise UserRegulatoryDocValidationError(
                f"Uploaded PDF exceeds {max(1, self.max_upload_bytes // (1024 * 1024))} MB limit.",
                status_code=413,
            )
        if not raw_bytes.lstrip().startswith(b"%PDF-"):
            raise UserRegulatoryDocValidationError("Uploaded file is not a valid PDF document.", status_code=422)

        uid = f"userdoc_{uuid.uuid4().hex[:10]}"
        title = (title_hint or "").strip() or Path(safe_name).stem.replace("_", " ").strip() or "User Uploaded Document"

        try:
            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
        except Exception as exc:
            raise UserRegulatoryDocValidationError(f"Could not open PDF: {type(exc).__name__}", status_code=422)

        child_chunks: List[Dict[str, Any]] = []
        parent_map: Dict[str, Dict[str, Any]] = {}
        try:
            if getattr(doc, "needs_pass", False) or getattr(doc, "is_encrypted", False):
                raise UserRegulatoryDocValidationError("Encrypted PDFs are not supported.", status_code=422)
            page_count = len(doc)
            if page_count == 0:
                raise UserRegulatoryDocValidationError("PDF contains zero pages.", status_code=422)

            for idx in range(page_count):
                page_num = idx + 1
                page = doc[idx]
                if detect_page_type(page) == "text":
                    page_text = (page.get_text("text") or "").strip()
                else:
                    ocr_txt, _ = run_ocr_on_page(page)
                    page_text = (ocr_txt or page.get_text("text") or "").strip()
                if not page_text:
                    continue

                pid = f"{uid}_p{page_num}_parent"
                header = f"User Document: {title} | Page {page_num}"
                parent_map[pid] = {
                    "chunk_id": pid,
                    "parent_chunk_id": None,
                    "doc_id": uid,
                    "text": page_text,
                    "page_start": page_num,
                    "page_end": page_num,
                    "section_path": f"Page {page_num}",
                }
                words = page_text.split()
                step = 160
                c_idx = 0
                start = 0
                while start < len(words):
                    c_idx += 1
                    end = min(len(words), start + 200)
                    snippet = " ".join(words[start:end]).strip()
                    cid = f"{uid}#p{page_num}_c{c_idx}"
                    child_chunks.append(
                        {
                            "chunk_id": cid,
                            "parent_chunk_id": pid,
                            "doc_id": uid,
                            "node_id": cid,
                            "level": "clause",
                            "clause": f"Page {page_num}",
                            "section_path": f"Page {page_num}",
                            "page_start": page_num,
                            "page_end": page_num,
                            "text": snippet,
                            "context_header": header,
                            "full_content": f"{header}\n\n{snippet}",
                            "metadata": {
                                "doc_id": uid,
                                "regulator": "USER_UPLOAD",
                                "title": title,
                                "status": "user_provided",
                                "source_origin": "user_uploaded",
                                "doc_type": "User-Provided PDF",
                            },
                        }
                    )
                    if end >= len(words):
                        break
                    start += step
        finally:
            doc.close()

        sess = UserRegulatoryDocSession(
            user_doc_id=uid,
            filename=safe_name,
            title=title,
            page_count=page_count,
            raw_pdf_bytes=raw_bytes,
            child_chunks=child_chunks,
            parent_map=parent_map,
            created_at=self._time_fn(),
        )
        with self._lock:
            self._evict_expired_locked()
            self._sessions[uid] = sess
            self._sessions.move_to_end(uid)
            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)
        return sess

    def get_session(self, user_doc_id: str) -> UserRegulatoryDocSession:
        with self._lock:
            self._evict_expired_locked()
            sess = self._sessions.get(user_doc_id)
            if sess is None:
                raise UserRegulatoryDocNotFoundError(
                    f"User-uploaded PDF session '{user_doc_id}' was not found or has expired."
                )
            sess.last_accessed = self._time_fn()
            self._sessions.move_to_end(user_doc_id)
            return sess

    def delete_session(self, user_doc_id: str) -> bool:
        with self._lock:
            self._evict_expired_locked()
            sess = self._sessions.pop(user_doc_id, None)
            if sess is None:
                return False
            sess.raw_pdf_bytes = b""
            sess.child_chunks.clear()
            return True
