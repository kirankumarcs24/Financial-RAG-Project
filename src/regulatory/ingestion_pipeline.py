"""Safe official URL downloader (SSRF-hardened) and incremental regulatory PDF indexer."""

from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import logging
from pathlib import Path
import re
import socket
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request

from config import settings
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer
from src.ingestion.parser import parse_pdf, save_parsed_doc
from src.regulatory.source_registry import (
    ALLOWED_OFFICIAL_DOMAINS,
    RegulatorySourceRecord,
    RegulatorySourceRegistry,
)
from src.structure.chunking import create_chunks_from_tree, save_chunks_to_json
from src.structure.hierarchy import (
    build_document_hierarchy,
    calculate_document_coverage,
    save_hierarchy_tree,
)

logger = logging.getLogger(__name__)

# Single writer lock preventing concurrent mutations against local BM25/Qdrant storage
_regulatory_write_lock = threading.Lock()


class RegulatoryIngestionError(ValueError):
    """Raised when an official source URL or PDF fails validation or safety checks."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


def _is_host_in_allowlist(hostname: str, regulator: Optional[str] = None) -> bool:
    host = (hostname or "").strip().lower().rstrip(".")
    if not host:
        return False

    if regulator and regulator.upper() in ALLOWED_OFFICIAL_DOMAINS:
        allowed = ALLOWED_OFFICIAL_DOMAINS[regulator.upper()]  # type: ignore[index]
    else:
        allowed = tuple(
            dom for doms in ALLOWED_OFFICIAL_DOMAINS.values() for dom in doms
        )

    for domain in allowed:
        d = domain.lower()
        if host == d or host.endswith(f".{d}"):
            return True
    return False


def _assert_public_dns_ips(hostname: str) -> None:
    """Resolve DNS addresses and block loopback, private, link-local, or reserved IPs (SSRF protection)."""
    try:
        infos = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise RegulatoryIngestionError(
            f"Unable to resolve official domain '{hostname}': {exc}",
            status_code=422,
        )

    if not infos:
        raise RegulatoryIngestionError(
            f"Domain '{hostname}' resolved to zero IP addresses.",
            status_code=422,
        )

    for info in infos:
        sockaddr = info[4]
        raw_ip = sockaddr[0].split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(raw_ip)
        except ValueError:
            raise RegulatoryIngestionError("Invalid resolved IP address.", status_code=422)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
            or ip_obj.is_unspecified
        ):
            raise RegulatoryIngestionError(
                f"Blocked unsafe non-public IP resolution for '{hostname}'.",
                status_code=403,
            )


def validate_official_regulator_url(
    url: str,
    regulator: Optional[str] = None,
    *,
    check_dns: bool = True,
) -> urllib.parse.ParseResult:
    """Validate an HTTPS official RBI/SEBI/IRDAI URL against allowlist and SSRF hazards."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise RegulatoryIngestionError("Official URL must not be empty.", status_code=422)

    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() != "https":
        raise RegulatoryIngestionError(
            "Only HTTPS URLs on official RBI, SEBI, or IRDAI domains are permitted.",
            status_code=422,
        )
    if parsed.username or parsed.password:
        raise RegulatoryIngestionError("Embedded URL credentials are not permitted.", status_code=422)
    if parsed.port not in (None, 443):
        raise RegulatoryIngestionError("Non-standard URL ports are not permitted.", status_code=422)

    hostname = (parsed.hostname or "").strip().lower()
    if not _is_host_in_allowlist(hostname, regulator=regulator):
        raise RegulatoryIngestionError(
            f"Domain '{hostname}' is not on the approved official RBI, SEBI, or IRDAI allowlist.",
            status_code=403,
        )

    if check_dns:
        _assert_public_dns_ips(hostname)

    return parsed


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that validates every redirect destination against the official allowlist."""

    def __init__(self, regulator: Optional[str], max_redirects: int = 3) -> None:
        super().__init__()
        self.regulator = regulator
        self.max_redirects = max_redirects
        self._seen = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._seen += 1
        if self._seen > self.max_redirects:
            raise RegulatoryIngestionError("Too many HTTP redirects while downloading PDF.", status_code=422)
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        validate_official_regulator_url(resolved, regulator=self.regulator, check_dns=True)
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def download_official_pdf(
    url: str,
    *,
    regulator: Optional[str] = None,
    max_bytes: Optional[int] = None,
    timeout_seconds: float = 25.0,
    opener: Optional[Callable[..., Any]] = None,
) -> Tuple[bytes, str]:
    """Safely download an official regulatory PDF from an allowlisted RBI/SEBI/IRDAI URL."""
    validate_official_regulator_url(url, regulator=regulator, check_dns=(opener is None))
    limit_bytes = max_bytes or (settings.regulatory_max_upload_mb * 1024 * 1024)

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ReguLens-Regulatory-Verifier/1.0 (+https://github.com/regulens)",
            "Accept": "application/pdf,application/octet-stream",
        },
        method="GET",
    )

    try:
        if opener is not None:
            resp = opener(req, timeout=timeout_seconds)
        else:
            url_opener = urllib.request.build_opener(_SafeRedirectHandler(regulator=regulator))
            resp = url_opener.open(req, timeout=timeout_seconds)
    except RegulatoryIngestionError:
        raise
    except urllib.error.HTTPError as exc:
        raise RegulatoryIngestionError(
            f"Official portal returned HTTP {exc.code}: {exc.reason}",
            status_code=502,
        )
    except Exception as exc:
        raise RegulatoryIngestionError(
            f"Could not download official document: {type(exc).__name__} — {exc}",
            status_code=502,
        )

    try:
        final_url = getattr(resp, "geturl", lambda: url)()
        if final_url and final_url != url:
            validate_official_regulator_url(final_url, regulator=regulator, check_dns=(opener is None))

        chunks: List[bytes] = []
        total_read = 0
        while True:
            part = resp.read(65536)
            if not part:
                break
            total_read += len(part)
            if total_read > limit_bytes:
                raise RegulatoryIngestionError(
                    f"Downloaded file exceeds the {limit_bytes // (1024 * 1024)} MB safety limit.",
                    status_code=413,
                )
            chunks.append(part)
    finally:
        close_fn = getattr(resp, "close", None)
        if callable(close_fn):
            close_fn()

    raw_bytes = b"".join(chunks)
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise RegulatoryIngestionError(
            "Downloaded resource is not a valid PDF document (missing %PDF- header).",
            status_code=422,
        )

    parsed_final = urllib.parse.urlparse(final_url or url)
    suggested_name = Path(parsed_final.path).name or "official_regulatory_document.pdf"
    if not suggested_name.lower().endswith(".pdf"):
        suggested_name = f"{suggested_name}.pdf"
    return raw_bytes, suggested_name


def make_regulatory_doc_id(
    regulator: str,
    title: str,
    doc_id: Optional[str] = None,
) -> str:
    """Create a deterministic, filesystem-safe doc_id."""
    if doc_id and doc_id.strip():
        cleaned = re.sub(r"[^a-z0-9_]+", "_", doc_id.strip().lower()).strip("_")
        if cleaned:
            return cleaned[:72]
    prefix = re.sub(r"[^a-z0-9]+", "", regulator.lower()) or "reg"
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:48] or "document"
    digest = hashlib.sha1(f"{regulator}:{title}".encode("utf-8")).hexdigest()[:6]
    return f"{prefix}_{slug}_{digest}"


def validate_regulatory_pdf_bytes(
    raw_bytes: bytes,
    filename: str,
    max_bytes: Optional[int] = None,
) -> str:
    limit = max_bytes or (settings.regulatory_max_upload_mb * 1024 * 1024)
    base = Path(filename or "document.pdf").name
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "document.pdf"
    if not (filename or "").strip().lower().endswith(".pdf"):
        raise RegulatoryIngestionError("Only .pdf regulatory documents are supported.", status_code=422)
    if not raw_bytes:
        raise RegulatoryIngestionError("Uploaded regulatory PDF is empty.", status_code=422)
    if len(raw_bytes) > limit:
        raise RegulatoryIngestionError(
            f"Uploaded PDF exceeds {max(1, limit // (1024 * 1024))} MB size limit.",
            status_code=413,
        )
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise RegulatoryIngestionError("Uploaded file is not a valid PDF document.", status_code=422)
    return safe_name


def _attach_table_text_to_pages(parsed_doc: Dict[str, Any]) -> None:
    """Preserve structured table headers/rows inside page text before hierarchy & chunking."""
    tables = parsed_doc.get("tables") or []
    pages = parsed_doc.get("pages") or []
    if not tables or not pages:
        return
    page_by_no = {int(p["page_no"]): p for p in pages if not p.get("excluded")}
    for tbl in tables:
        pno = int(tbl.get("page_no") or 0)
        page_obj = page_by_no.get(pno)
        if not page_obj:
            continue
        headers = tbl.get("headers") or []
        rows = tbl.get("rows") or []
        if not headers or not rows:
            continue
        header_line = "Table Header: " + " | ".join(str(h or "-").strip() for h in headers)
        if header_line in (page_obj.get("text") or ""):
            continue
        row_lines = []
        for row in rows[:30]:
            pairs = [
                f"{str(headers[i] or f'Col {i + 1}').strip()}: {str(val).strip()}"
                for i, val in enumerate(row)
                if i < len(headers) and str(val or "").strip()
            ]
            if pairs:
                row_lines.append("Row: " + " ; ".join(pairs))
        if row_lines:
            addition = f"\n\n{header_line}\n" + "\n".join(row_lines)
            page_obj["text"] = (page_obj.get("text") or "").rstrip() + addition


def ingest_official_regulatory_pdf(
    raw_bytes: bytes,
    *,
    filename: str,
    title: str,
    regulator: str,
    doc_type: str = "Regulatory Document",
    registry: RegulatorySourceRegistry,
    source_url: Optional[str] = None,
    publication_date: Optional[str] = None,
    effective_date: Optional[str] = None,
    last_updated_date: Optional[str] = None,
    reference_number: Optional[str] = None,
    version: str = "1.0",
    status: str = "active",
    superseded_by: Optional[str] = None,
    amends_doc_id: Optional[str] = None,
    supersedes_doc_id: Optional[str] = None,
    doc_id: Optional[str] = None,
    summary: Optional[str] = None,
    raw_dir: Optional[Path] = None,
    processed_dir: Optional[Path] = None,
    bm25_dir: Optional[Path] = None,
    qdrant_path: Optional[str] = None,
    doc_status_path: Optional[Path] = None,
    dense_indexer: Optional[DenseIndexer] = None,
    live_retriever: Optional[Any] = None,
    allow_fallback_embeddings: bool = False,
    allow_duplicate_override: bool = False,
) -> Dict[str, Any]:
    """Validate, parse, structure-chunk, and incrementally index an official regulatory PDF.

    Preserves all existing corpus chunks and Qdrant points cleanly without regenerating
    existing vectors and guards against duplicate documents or concurrent Qdrant writers.
    """
    reg_upper = regulator.strip().upper()
    if reg_upper not in ("RBI", "SEBI", "IRDAI"):
        raise RegulatoryIngestionError(
            f"Unsupported regulator '{regulator}'. Allowed: RBI, SEBI, IRDAI.",
            status_code=422,
        )
    status_lower = status.strip().lower()
    if status_lower not in ("active", "withdrawn", "superseded", "proposed"):
        raise RegulatoryIngestionError(
            f"Unsupported lifecycle status '{status}'.",
            status_code=422,
        )

    validate_regulatory_pdf_bytes(raw_bytes, filename)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    target_doc_id = make_regulatory_doc_id(reg_upper, title, doc_id=doc_id)

    raw_base = Path(raw_dir) if raw_dir is not None else settings.data_raw_dir
    proc_base = Path(processed_dir) if processed_dir is not None else settings.data_processed_dir
    bm25_base = Path(bm25_dir) if bm25_dir is not None else (settings.base_dir / "data" / "bm25_index")
    qdrant_target = qdrant_path or str(settings.qdrant_path)
    status_json_path = doc_status_path or (settings.base_dir / "data" / "doc_status.json")

    download_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    with _regulatory_write_lock:
        if not allow_duplicate_override:
            dup = registry.find_duplicate(
                file_sha256=sha256,
                doc_id=target_doc_id,
                reference_number=reference_number,
                regulator=reg_upper,
            )
            if dup is not None:
                return {
                    "success": True,
                    "duplicate_skipped": True,
                    "record": dup,
                    "message": f"Duplicate detected: '{dup.title}' ({dup.doc_id}) is already indexed.",
                }

        raw_base.mkdir(parents=True, exist_ok=True)
        pdf_path = raw_base / f"{target_doc_id}.pdf"
        pdf_path.write_bytes(raw_bytes)
        try:
            rel_pdf = str(pdf_path.relative_to(settings.base_dir)).replace("\\", "/")
        except ValueError:
            rel_pdf = str(pdf_path)

        pending_rec = RegulatorySourceRecord(
            doc_id=target_doc_id,
            title=title.strip(),
            regulator=reg_upper,
            doc_type=doc_type.strip() or "Regulatory Document",
            source_url=source_url,
            source_origin="official_corpus",
            publication_date=publication_date,
            effective_date=effective_date or publication_date,
            last_updated_date=last_updated_date or download_date,
            reference_number=reference_number,
            version=version.strip() or "1.0",
            status=status_lower,
            superseded_by=superseded_by,
            amends_doc_id=amends_doc_id,
            download_date=download_date,
            file_path=rel_pdf,
            file_sha256=sha256,
            processing_status="pending",
            indexing_status="pending",
            summary=summary,
        )
        registry.upsert_source(pending_rec)

        try:
            # 1. Update doc_status.json safely (never overwrite other documents)
            status_map: Dict[str, str] = {}
            if status_json_path.exists():
                try:
                    status_map = json.loads(status_json_path.read_text(encoding="utf-8"))
                except Exception:
                    status_map = {}
            status_map[pdf_path.name] = status_lower
            status_json_path.parent.mkdir(parents=True, exist_ok=True)
            status_json_path.write_text(json.dumps(status_map, indent=2, ensure_ascii=False), encoding="utf-8")

            # 2. Parse PDF (PyMuPDF + OCR fallback + pdfplumber tables + language filtering)
            parsed = parse_pdf(pdf_path, doc_status_path=status_json_path)
            meta = parsed["metadata"]
            meta["doc_id"] = target_doc_id
            meta["regulator"] = reg_upper
            meta["doc_type"] = doc_type.strip() or meta.get("doc_type") or "Regulatory Document"
            meta["title"] = title.strip()
            meta["status"] = status_lower
            if reference_number:
                meta["reference_number"] = reference_number.strip()
            if publication_date:
                meta["publication_date"] = publication_date
            meta["effective_date"] = effective_date or publication_date or meta.get("effective_date")
            meta["last_updated_date"] = last_updated_date or download_date
            meta["version"] = version.strip() or "1.0"
            meta["source_url"] = source_url
            meta["source_origin"] = "official_corpus"
            if superseded_by:
                meta["superseded_by"] = superseded_by
            if amends_doc_id:
                meta["amends_doc_id"] = amends_doc_id

            _attach_table_text_to_pages(parsed)
            save_parsed_doc(parsed, output_dir=proc_base)

            # 3. Hierarchy extraction & save
            tree_root = build_document_hierarchy(parsed)
            coverage = calculate_document_coverage(parsed, tree_root)
            hierarchy_dir = proc_base / "hierarchy"
            tree_path = save_hierarchy_tree(tree_root, output_dir=hierarchy_dir, coverage_info=coverage)
            tree_data = json.loads(tree_path.read_text(encoding="utf-8"))

            # 4. Parent-child chunking & metadata enrichment
            chunks = create_chunks_from_tree(parsed, tree_data)
            for ch in chunks:
                ch.metadata.update(
                    {
                        "source_origin": "official_corpus",
                        "source_url": source_url,
                        "version": meta["version"],
                        "superseded_by": superseded_by,
                        "amends_doc_id": amends_doc_id,
                    }
                )
            chunks_dir = proc_base / "chunks"
            save_chunks_to_json(chunks, output_dir=chunks_dir)

            child_dicts = [c.to_dict() for c in chunks if not c.is_parent]
            parent_dicts = {c.chunk_id: c.to_dict() for c in chunks if c.is_parent}

            # 5. Incremental BM25 update (preserve all other documents untouched)
            bm25 = BM25Indexer()
            if (bm25_base / "indexed_chunks.json").exists():
                bm25.load(bm25_base)
            kept_children = [
                c for c in (bm25.chunks or [])
                if (c.get("doc_id") or c.get("metadata", {}).get("doc_id")) != target_doc_id
            ]
            kept_parents = {
                pid: p for pid, p in (bm25.parent_chunks or {}).items()
                if (p.get("doc_id") or p.get("metadata", {}).get("doc_id")) != target_doc_id
            }
            merged_children = kept_children + child_dicts
            merged_parents = {**kept_parents, **parent_dicts}
            bm25.build_index(merged_children, parent_chunks=merged_parents)
            bm25.save(bm25_base)

            # Persist updated parent_chunks.json in processed/chunks as well
            parent_json_path = chunks_dir / "parent_chunks.json"
            parent_json_path.write_text(
                json.dumps(merged_parents, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

            # 6. Incremental Qdrant update (ONLY new document child chunks — never regenerate existing vectors!)
            indexing_status = "bm25_only"
            owned_dense = False
            dense = dense_indexer
            if dense is None and live_retriever is not None:
                dense = getattr(live_retriever, "dense_indexer", None)
            if dense is None:
                dense = DenseIndexer(
                    qdrant_path=qdrant_target,
                    allow_fallback=allow_fallback_embeddings,
                )
                owned_dense = True

            try:
                if child_dicts:
                    dense.index_chunks(
                        chunks=child_dicts,
                        batch_size=8,
                        recreate=False,
                        resume=True,
                    )
                indexing_status = "bm25_and_qdrant"
            finally:
                if owned_dense:
                    dense.close()

            # 7. Refresh live retriever BM25/parents in-memory so queries see the new doc immediately
            if live_retriever is not None:
                live_retriever.bm25_indexer = bm25
                live_retriever.parent_chunks = merged_parents

            # 8. Mark superseded document if requested
            if supersedes_doc_id:
                old_rec = registry.get_source(supersedes_doc_id.strip())
                if old_rec is not None:
                    old_rec.status = "superseded"
                    old_rec.superseded_by = target_doc_id
                    old_rec.last_updated_date = download_date
                    registry.upsert_source(old_rec)

            final_rec = RegulatorySourceRecord(
                doc_id=target_doc_id,
                title=meta["title"],
                regulator=reg_upper,
                doc_type=str(meta["doc_type"]),
                source_url=source_url,
                source_origin="official_corpus",
                publication_date=meta.get("publication_date"),
                effective_date=meta.get("effective_date"),
                last_updated_date=meta.get("last_updated_date"),
                reference_number=meta.get("reference_number"),
                version=str(meta.get("version") or "1.0"),
                status=status_lower,
                superseded_by=superseded_by,
                amends_doc_id=amends_doc_id,
                download_date=download_date,
                file_path=rel_pdf,
                file_sha256=sha256,
                page_count=int(meta.get("total_pages") or len(parsed.get("pages") or [])),
                child_chunk_count=len(child_dicts),
                parent_chunk_count=len(parent_dicts),
                processing_status="indexed",
                indexing_status=indexing_status,
                error_message=None,
                summary=summary,
                created_at=pending_rec.created_at,
            )
            registry.upsert_source(final_rec)

            return {
                "success": True,
                "duplicate_skipped": False,
                "record": final_rec,
                "bm25_total_chunks": len(merged_children),
                "new_child_chunks": len(child_dicts),
                "new_parent_chunks": len(parent_dicts),
                "coverage": coverage,
                "message": f"Successfully indexed '{final_rec.title}' ({len(child_dicts)} chunks).",
            }
        except Exception as exc:
            pending_rec.processing_status = "failed"
            pending_rec.indexing_status = "failed"
            pending_rec.error_message = f"{type(exc).__name__}: {exc}"
            registry.upsert_source(pending_rec)
            logger.error("Regulatory ingestion failed for %s: %s", target_doc_id, exc, exc_info=True)
            raise
