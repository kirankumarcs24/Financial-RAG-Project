"""SQLite-backed metadata registry and official domain allowlist for regulatory sources.

Keeps track of document titles, regulators, document types, official URLs,
publication/effective/update dates, reference numbers, versions, lifecycle statuses,
amendment/replacement links, page counts, SHA-256 checksums, and ingestion statuses
without altering company or insurance databases.
"""

from datetime import datetime, timezone
import logging
from pathlib import Path
import sqlite3
import threading
from typing import Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field

from config import settings

logger = logging.getLogger(__name__)

RegulatorCode = Literal["RBI", "SEBI", "IRDAI"]
LifecycleStatus = Literal["active", "withdrawn", "superseded", "proposed"]

ALLOWED_OFFICIAL_DOMAINS: Dict[RegulatorCode, Tuple[str, ...]] = {
    "RBI": ("rbi.org.in", "www.rbi.org.in", "rbidocs.rbi.org.in"),
    "SEBI": ("sebi.gov.in", "www.sebi.gov.in"),
    "IRDAI": ("irdai.gov.in", "www.irdai.gov.in"),
}

SUPPORTED_DOC_TYPES_BY_REGULATOR: Dict[RegulatorCode, Tuple[str, ...]] = {
    "RBI": (
        "Master Directions",
        "Master Circulars",
        "Circulars",
        "Notifications",
        "Official FAQs",
        "Banking Guidance",
        "Consumer Education",
    ),
    "SEBI": (
        "Regulations",
        "Master Circulars",
        "Circulars",
        "Notifications",
        "Orders & Directions",
        "Investor Education",
        "Official FAQs",
        "Disclosure & Compliance Guidance",
    ),
    "IRDAI": (
        "Regulations",
        "Master Circulars",
        "Circulars",
        "Notifications",
        "Policyholder Protection",
        "Insurance Guidance",
        "Official FAQs",
        "Consumer Education",
    ),
}

# Verified curated catalogue of official portals and indexed corpus baseline
BASELINE_OFFICIAL_DOCUMENTS: List[Dict[str, object]] = [
    {
        "doc_id": "rbi_kyc_commercial_banks_2025",
        "title": "Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025",
        "regulator": "RBI",
        "doc_type": "Master Directions",
        "source_url": "https://www.rbi.org.in",
        "source_origin": "official_corpus",
        "publication_date": "2025-11-28",
        "effective_date": "2025-11-28",
        "last_updated_date": "2025-11-28",
        "reference_number": "RBI/DOR/2025-26/169",
        "version": "2025.1",
        "status": "active",
        "superseded_by": None,
        "amends_doc_id": "rbi_kyc_md_2016_withdrawn",
        "download_date": "2026-11-16",
        "file_path": "data/raw_pdfs/rbi_kyc_commercial_banks_2025.pdf",
        "page_count": 101,
        "child_chunk_count": 549,
        "parent_chunk_count": 0,
        "processing_status": "indexed",
        "indexing_status": "bm25_and_qdrant",
        "summary": (
            "Active Reserve Bank of India directions governing bank KYC obligations, "
            "customer due diligence (CDD), Officially Valid Documents (OVDs), beneficial ownership, "
            "periodic updation, and record retention."
        ),
    },
    {
        "doc_id": "sebi_lodr_master_circular_2024",
        "title": (
            "Master circular for compliance with the provisions of the Securities and Exchange Board "
            "of India (Listing Obligations and Disclosure Requirements) Regulations, 2015 by listed entities"
        ),
        "regulator": "SEBI",
        "doc_type": "Master Circulars",
        "source_url": "https://www.sebi.gov.in",
        "source_origin": "official_corpus",
        "publication_date": "2024-11-11",
        "effective_date": "2024-11-11",
        "last_updated_date": "2024-11-11",
        "reference_number": "SEBI/HO/CFD/PoD2/CIR/P/0155",
        "version": "2024.1",
        "status": "active",
        "superseded_by": None,
        "amends_doc_id": None,
        "download_date": "2026-11-16",
        "file_path": "data/raw_pdfs/sebi_lodr_master_circular_2024.pdf",
        "page_count": 261,
        "child_chunk_count": 1283,
        "parent_chunk_count": 0,
        "processing_status": "indexed",
        "indexing_status": "bm25_and_qdrant",
        "summary": (
            "Active SEBI Master Circular detailing disclosure standards, board & audit committee governance, "
            "related-party transactions, and periodic reporting duties for listed entities."
        ),
    },
    {
        "doc_id": "irdai_pphi_2024",
        "title": (
            "Insurance Regulatory and Development Authority of India (Protection of Policyholders’ "
            "Interests, Operations and Allied Matters of Insurers) Regulations, 2024"
        ),
        "regulator": "IRDAI",
        "doc_type": "Regulations",
        "source_url": "https://irdai.gov.in",
        "source_origin": "official_corpus",
        "publication_date": "2024-03-20",
        "effective_date": "2024-03-20",
        "last_updated_date": "2024-03-20",
        "reference_number": "F. No. IRDAI/Reg/11/205/2024",
        "version": "2024.1",
        "status": "active",
        "superseded_by": None,
        "amends_doc_id": None,
        "download_date": "2026-11-16",
        "file_path": "data/raw_pdfs/irdai_pphi_2024.pdf",
        "page_count": 32,
        "child_chunk_count": 227,
        "parent_chunk_count": 0,
        "processing_status": "indexed",
        "indexing_status": "bm25_and_qdrant",
        "summary": (
            "Active IRDAI policyholder protection rules covering free-look cancellation, prospectus disclosures, "
            "claim settlement timelines, policy servicing, and grievance redressal."
        ),
    },
    {
        "doc_id": "rbi_kyc_md_2016_withdrawn",
        "title": "Master Direction - Know Your Customer (KYC) Direction, 2016",
        "regulator": "RBI",
        "doc_type": "Master Directions",
        "source_url": "https://www.rbi.org.in",
        "source_origin": "official_corpus",
        "publication_date": "2016-02-25",
        "effective_date": "2016-02-25",
        "last_updated_date": "2025-11-28",
        "reference_number": "RBI/DBR/2015-16/18",
        "version": "2016.1",
        "status": "withdrawn",
        "superseded_by": "rbi_kyc_commercial_banks_2025",
        "amends_doc_id": None,
        "download_date": "2026-11-16",
        "file_path": "data/raw_pdfs/rbi_kyc_md_2016_withdrawn.pdf",
        "page_count": 107,
        "child_chunk_count": 625,
        "parent_chunk_count": 0,
        "processing_status": "indexed",
        "indexing_status": "bm25_and_qdrant",
        "summary": (
            "Historical 2016 RBI KYC Master Direction officially replaced by the 2025 Directions; "
            "kept strictly for historical comparison and never presented as active law."
        ),
    },
]

# Curated approved official regulator source catalog portals (used by Source Manager UI)
APPROVED_OFFICIAL_PORTAL_LINKS: List[Dict[str, object]] = [
    {
        "regulator": "RBI",
        "label": "RBI Master Directions & KYC Portal",
        "portal_url": "https://www.rbi.org.in/commonman/English/Scripts/Notification.aspx",
        "doc_types": ["Master Directions", "Master Circulars", "Circulars", "Notifications"],
        "allowed_hosts": list(ALLOWED_OFFICIAL_DOMAINS["RBI"]),
    },
    {
        "regulator": "RBI",
        "label": "RBI Consumer Education & Financial Literacy",
        "portal_url": "https://www.rbi.org.in/commonperson/English/Scripts/Home.aspx",
        "doc_types": ["Official FAQs", "Banking Guidance", "Consumer Education"],
        "allowed_hosts": list(ALLOWED_OFFICIAL_DOMAINS["RBI"]),
    },
    {
        "regulator": "SEBI",
        "label": "SEBI Regulations, Master Circulars & Orders",
        "portal_url": "https://www.sebi.gov.in/legal.html",
        "doc_types": ["Regulations", "Master Circulars", "Circulars", "Notifications", "Orders & Directions"],
        "allowed_hosts": list(ALLOWED_OFFICIAL_DOMAINS["SEBI"]),
    },
    {
        "regulator": "SEBI",
        "label": "SEBI Investor Education & FAQs",
        "portal_url": "https://investor.sebi.gov.in",
        "doc_types": ["Investor Education", "Official FAQs", "Disclosure & Compliance Guidance"],
        "allowed_hosts": list(ALLOWED_OFFICIAL_DOMAINS["SEBI"]),
    },
    {
        "regulator": "IRDAI",
        "label": "IRDAI Regulations, Circulars & Policyholder Protection",
        "portal_url": "https://irdai.gov.in/regulations",
        "doc_types": ["Regulations", "Master Circulars", "Circulars", "Notifications", "Policyholder Protection"],
        "allowed_hosts": list(ALLOWED_OFFICIAL_DOMAINS["IRDAI"]),
    },
]


class RegulatorySourceRecord(BaseModel):
    """Metadata and ingestion status record for one regulatory source document."""

    doc_id: str
    title: str
    regulator: str
    doc_type: str = "Regulatory Document"
    source_url: Optional[str] = None
    source_origin: str = "official_corpus"
    publication_date: Optional[str] = None
    effective_date: Optional[str] = None
    last_updated_date: Optional[str] = None
    reference_number: Optional[str] = None
    version: str = "1.0"
    status: str = "active"
    superseded_by: Optional[str] = None
    amends_doc_id: Optional[str] = None
    download_date: Optional[str] = None
    file_path: Optional[str] = None
    file_sha256: Optional[str] = None
    page_count: int = 0
    child_chunk_count: int = 0
    parent_chunk_count: int = 0
    processing_status: str = "indexed"
    indexing_status: str = "bm25_and_qdrant"
    error_message: Optional[str] = None
    summary: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RegulatorySourceRegistry:
    """Thread-safe SQLite registry tracking regulatory documents, versions, and indexing status."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = str(db_path or settings.regulatory_sources_db_path)
        self._lock = threading.RLock()
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self.seed_baseline_if_empty()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS regulatory_sources (
                    doc_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    regulator TEXT NOT NULL,
                    doc_type TEXT NOT NULL DEFAULT 'Regulatory Document',
                    source_url TEXT,
                    source_origin TEXT NOT NULL DEFAULT 'official_corpus',
                    publication_date TEXT,
                    effective_date TEXT,
                    last_updated_date TEXT,
                    reference_number TEXT,
                    version TEXT NOT NULL DEFAULT '1.0',
                    status TEXT NOT NULL DEFAULT 'active',
                    superseded_by TEXT,
                    amends_doc_id TEXT,
                    download_date TEXT,
                    file_path TEXT,
                    file_sha256 TEXT,
                    page_count INTEGER NOT NULL DEFAULT 0,
                    child_chunk_count INTEGER NOT NULL DEFAULT 0,
                    parent_chunk_count INTEGER NOT NULL DEFAULT 0,
                    processing_status TEXT NOT NULL DEFAULT 'pending',
                    indexing_status TEXT NOT NULL DEFAULT 'pending',
                    error_message TEXT,
                    summary TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reg_sources_sha ON regulatory_sources(file_sha256)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_reg_sources_reg ON regulatory_sources(regulator, status)"
            )
            self._conn.commit()

    def seed_baseline_if_empty(self) -> None:
        """Populate the 4 baseline official documents idempotently without disturbing added docs."""
        import hashlib

        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            for item in BASELINE_OFFICIAL_DOCUMENTS:
                existing = self.get_source(str(item["doc_id"]))
                if existing is not None:
                    continue
                rel_path = str(item.get("file_path") or "")
                sha = None
                full_path = settings.base_dir / rel_path
                if rel_path and full_path.exists():
                    try:
                        sha = hashlib.sha256(full_path.read_bytes()).hexdigest()
                    except Exception:
                        sha = None
                rec = RegulatorySourceRecord(
                    doc_id=str(item["doc_id"]),
                    title=str(item["title"]),
                    regulator=str(item["regulator"]),
                    doc_type=str(item["doc_type"]),
                    source_url=str(item["source_url"]),
                    source_origin=str(item["source_origin"]),
                    publication_date=str(item["publication_date"]),
                    effective_date=str(item["effective_date"]),
                    last_updated_date=str(item["last_updated_date"]),
                    reference_number=str(item["reference_number"]),
                    version=str(item["version"]),
                    status=str(item["status"]),
                    superseded_by=item.get("superseded_by"),  # type: ignore[arg-type]
                    amends_doc_id=item.get("amends_doc_id"),  # type: ignore[arg-type]
                    download_date=str(item["download_date"]),
                    file_path=rel_path,
                    file_sha256=sha,
                    page_count=int(item["page_count"]),  # type: ignore[arg-type]
                    child_chunk_count=int(item["child_chunk_count"]),  # type: ignore[arg-type]
                    parent_chunk_count=int(item["parent_chunk_count"]),  # type: ignore[arg-type]
                    processing_status=str(item["processing_status"]),
                    indexing_status=str(item["indexing_status"]),
                    summary=str(item["summary"]),
                    created_at=now,
                    updated_at=now,
                )
                self.upsert_source(rec)

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> RegulatorySourceRecord:
        return RegulatorySourceRecord(**dict(row))

    def get_source(self, doc_id: str) -> Optional[RegulatorySourceRecord]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM regulatory_sources WHERE doc_id = ?",
                (doc_id,),
            ).fetchone()
            return self._row_to_record(row) if row is not None else None

    def find_duplicate(
        self,
        *,
        file_sha256: Optional[str] = None,
        doc_id: Optional[str] = None,
        reference_number: Optional[str] = None,
        regulator: Optional[str] = None,
    ) -> Optional[RegulatorySourceRecord]:
        """Detect duplicate official documents by SHA-256, doc_id, or regulator+reference_number."""
        with self._lock:
            if file_sha256:
                row = self._conn.execute(
                    "SELECT * FROM regulatory_sources WHERE file_sha256 = ? AND processing_status = 'indexed' LIMIT 1",
                    (file_sha256,),
                ).fetchone()
                if row is not None:
                    return self._row_to_record(row)
            if doc_id:
                row = self._conn.execute(
                    "SELECT * FROM regulatory_sources WHERE doc_id = ? AND processing_status = 'indexed' LIMIT 1",
                    (doc_id,),
                ).fetchone()
                if row is not None:
                    return self._row_to_record(row)
            if reference_number and regulator:
                norm_ref = reference_number.strip().upper()
                if norm_ref:
                    row = self._conn.execute(
                        "SELECT * FROM regulatory_sources WHERE UPPER(TRIM(COALESCE(reference_number,''))) = ? "
                        "AND UPPER(regulator) = ? AND processing_status = 'indexed' LIMIT 1",
                        (norm_ref, regulator.strip().upper()),
                    ).fetchone()
                    if row is not None:
                        return self._row_to_record(row)
            return None

    def upsert_source(self, record: RegulatorySourceRecord) -> RegulatorySourceRecord:
        now = datetime.now(timezone.utc).isoformat()
        record.updated_at = now
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO regulatory_sources (
                    doc_id, title, regulator, doc_type, source_url, source_origin,
                    publication_date, effective_date, last_updated_date, reference_number,
                    version, status, superseded_by, amends_doc_id, download_date,
                    file_path, file_sha256, page_count, child_chunk_count, parent_chunk_count,
                    processing_status, indexing_status, error_message, summary, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    title = excluded.title,
                    regulator = excluded.regulator,
                    doc_type = excluded.doc_type,
                    source_url = excluded.source_url,
                    source_origin = excluded.source_origin,
                    publication_date = excluded.publication_date,
                    effective_date = excluded.effective_date,
                    last_updated_date = excluded.last_updated_date,
                    reference_number = excluded.reference_number,
                    version = excluded.version,
                    status = excluded.status,
                    superseded_by = excluded.superseded_by,
                    amends_doc_id = excluded.amends_doc_id,
                    download_date = excluded.download_date,
                    file_path = excluded.file_path,
                    file_sha256 = excluded.file_sha256,
                    page_count = excluded.page_count,
                    child_chunk_count = excluded.child_chunk_count,
                    parent_chunk_count = excluded.parent_chunk_count,
                    processing_status = excluded.processing_status,
                    indexing_status = excluded.indexing_status,
                    error_message = excluded.error_message,
                    summary = excluded.summary,
                    updated_at = excluded.updated_at
                """,
                (
                    record.doc_id,
                    record.title,
                    record.regulator.upper(),
                    record.doc_type,
                    record.source_url,
                    record.source_origin,
                    record.publication_date,
                    record.effective_date,
                    record.last_updated_date,
                    record.reference_number,
                    record.version,
                    record.status,
                    record.superseded_by,
                    record.amends_doc_id,
                    record.download_date,
                    record.file_path,
                    record.file_sha256,
                    record.page_count,
                    record.child_chunk_count,
                    record.parent_chunk_count,
                    record.processing_status,
                    record.indexing_status,
                    record.error_message,
                    record.summary,
                    record.created_at,
                    record.updated_at,
                ),
            )
            self._conn.commit()
            return record

    def list_sources(
        self,
        *,
        regulator: Optional[str] = None,
        status: Optional[str] = None,
        doc_type: Optional[str] = None,
        indexed_only: bool = False,
    ) -> List[RegulatorySourceRecord]:
        clauses: List[str] = []
        params: List[object] = []
        if regulator and regulator.upper() != "ALL":
            clauses.append("UPPER(regulator) = ?")
            params.append(regulator.strip().upper())
        if status and status.lower() != "all":
            clauses.append("LOWER(status) = ?")
            params.append(status.strip().lower())
        if doc_type and doc_type.lower() != "all":
            clauses.append("LOWER(doc_type) = ?")
            params.append(doc_type.strip().lower())
        if indexed_only:
            clauses.append("processing_status = 'indexed'")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM regulatory_sources {where_sql} ORDER BY regulator ASC, COALESCE(publication_date, '') DESC, doc_id ASC"
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
            return [self._row_to_record(r) for r in rows]

    def summary_counts(self) -> Dict[str, object]:
        sources = self.list_sources(indexed_only=True)
        by_reg: Dict[str, int] = {"RBI": 0, "SEBI": 0, "IRDAI": 0}
        by_status: Dict[str, int] = {"active": 0, "withdrawn": 0, "superseded": 0, "proposed": 0}
        doc_types: set[str] = set()
        total_pages = 0
        total_child_chunks = 0
        for s in sources:
            reg = s.regulator.upper()
            by_reg[reg] = by_reg.get(reg, 0) + 1
            st = s.status.lower()
            by_status[st] = by_status.get(st, 0) + 1
            doc_types.add(s.doc_type)
            total_pages += s.page_count
            total_child_chunks += s.child_chunk_count
        return {
            "total_indexed_documents": len(sources),
            "by_regulator": by_reg,
            "by_status": by_status,
            "doc_types": sorted(doc_types),
            "total_pages": total_pages,
            "total_child_chunks": total_child_chunks,
        }

    def close(self) -> None:
        with self._lock:
            self._conn.close()
