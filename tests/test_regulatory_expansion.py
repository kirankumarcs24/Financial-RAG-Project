"""Comprehensive tests for the Expanded Multi-Source Financial Regulatory RAG upgrade.

Covers:
1. Official Source Registry baseline seeding & duplicate detection
2. SSRF & official domain allowlist protection for URL imports
3. Isolated incremental PDF ingestion (BM25 merge + Qdrant upsert without rebuilding existing chunks)
4. Lifecycle status handling (active > proposed > superseded/withdrawn) & doc_type filtering
5. Query enhancement (typos, Indian regulatory abbreviations/synonyms, follow-up rewriting)
6. Cross-regulator isolation (RBI vs SEBI vs IRDAI)
7. Ephemeral user-uploaded PDF isolation, labeling, retrieval, and cleanup
8. Admin-key authentication protection for /regulatory/admin/*
9. Dual answer modes (General Financial Education vs strict Regulatory Interpretation + abstention)
10. Expanded Evaluation Benchmark v3 execution
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import fitz
import pytest
from fastapi.testclient import TestClient

from config import settings
from src.api.dependencies import (
    get_generator,
    get_query_generator,
    get_regulatory_registry,
    get_retriever,
    get_user_reg_doc_store,
    reset_singletons,
)
from src.api.main import create_app
from src.evaluation.expanded_eval import evaluate_expanded_cases
from src.indexing.bm25_indexer import BM25Indexer
from src.indexing.dense_indexer import DenseIndexer
from src.regulatory.ingestion_pipeline import (
    RegulatoryIngestionError,
    download_official_pdf,
    ingest_official_regulatory_pdf,
    validate_official_regulator_url,
)
from src.regulatory.query_enhancer import (
    classify_regulatory_answer_mode,
    expand_regulatory_query,
    filter_and_rank_by_lifecycle,
    normalize_typos,
    rewrite_regulatory_followup,
)
from src.regulatory.source_registry import RegulatorySourceRegistry
from src.regulatory.user_doc_store import InMemoryUserRegDocStore
from src.retrieval.hybrid_retriever import HybridRetriever, RetrievedChunk


def _make_pdf_bytes(pages: List[str]) -> bytes:
    """Create a valid PDF in memory via PyMuPDF."""
    doc = fitz.open()
    for page_text in pages:
        page = doc.new_page()
        page.insert_text((50, 72), page_text)
    data = doc.tobytes()
    doc.close()
    return data


def _deterministic_vec(text: str, dim: int = 1024) -> List[float]:
    """Deterministic unit-norm hash embedding for isolated dense index tests (no HF download)."""
    vec = [0.0] * dim
    tokens = [t.strip(".,:;()[]").lower() for t in text.split() if t.strip()]
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        vec[idx] += 1.0
    norm = sum(x * x for x in vec) ** 0.5 or 1.0
    return [x / norm for x in vec]


def _make_stub_dense_indexer(tmp_path: Path, collection_name: str = "test_reg_exp") -> DenseIndexer:
    dense = DenseIndexer(
        collection_name=collection_name,
        qdrant_path=str(tmp_path / "qdrant_db"),
        device="cpu",
    )
    dense.embed_texts = lambda texts, **kwargs: [_deterministic_vec(t) for t in texts]  # type: ignore[method-assign]
    return dense


# ---------------------------------------------------------------------------
# 1. Registry baseline & duplicate detection
# ---------------------------------------------------------------------------

def test_registry_seeds_four_baseline_docs_without_mutating_existing_index(tmp_path: Path) -> None:
    db_path = tmp_path / "reg_sources.db"
    reg = RegulatorySourceRegistry(db_path=db_path)

    all_sources = reg.list_sources(indexed_only=False)
    doc_ids = {s.doc_id for s in all_sources}
    assert {
        "rbi_kyc_commercial_banks_2025",
        "sebi_lodr_master_circular_2024",
        "irdai_pphi_2024",
        "rbi_kyc_md_2016_withdrawn",
    }.issubset(doc_ids)

    # Idempotent re-init does not duplicate
    reg2 = RegulatorySourceRegistry(db_path=db_path)
    assert len(reg2.list_sources(indexed_only=False)) == len(all_sources)

    dup = reg2.find_duplicate(regulator="RBI", reference_number="RBI/DOR/2025-26/169")
    assert dup is not None
    assert dup.doc_id == "rbi_kyc_commercial_banks_2025"


# ---------------------------------------------------------------------------
# 2. SSRF & Allowlist Validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_url",
    [
        "http://www.rbi.org.in/file.pdf",  # non-HTTPS
        "https://evil-mirror.example.com/rbi.pdf",  # unapproved host
        "https://127.0.0.1/internal.pdf",  # loopback IP
        "https://169.254.169.254/latest/meta-data",  # cloud metadata IP
        "https://10.0.0.5/secret.pdf",  # RFC1918
        "https://www.sebi.gov.in/file.pdf",  # domain belongs to SEBI when regulator=RBI below
    ],
)
def test_ssrf_and_allowlist_rejects_untrusted_urls(bad_url: str) -> None:
    with pytest.raises(RegulatoryIngestionError):
        validate_official_regulator_url(bad_url, regulator="RBI", check_dns=False)


def test_download_rejects_redirect_to_untrusted_domain_and_non_pdf() -> None:
    class _FakeResp:
        def __init__(self, final_url: str, body: bytes) -> None:
            self._url = final_url
            self._stream = io.BytesIO(body)

        def geturl(self) -> str:
            return self._url

        def read(self, n: int = -1) -> bytes:
            return self._stream.read(n)

        def close(self) -> None:
            pass

    # Redirected outside allowlist
    with pytest.raises(RegulatoryIngestionError):
        download_official_pdf(
            "https://www.rbi.org.in/redirect.pdf",
            regulator="RBI",
            opener=lambda req, timeout: _FakeResp("https://untrusted.attacker.org/doc.pdf", b"%PDF-1.4\n"),
        )

    # Valid portal domain returning HTML instead of PDF
    with pytest.raises(RegulatoryIngestionError):
        download_official_pdf(
            "https://www.rbi.org.in/not_a_pdf.pdf",
            regulator="RBI",
            opener=lambda req, timeout: _FakeResp("https://www.rbi.org.in/not_a_pdf.pdf", b"<html>404</html>"),
        )


# ---------------------------------------------------------------------------
# 3. Incremental BM25 + Qdrant Ingestion Without Wiping Existing Chunks
# ---------------------------------------------------------------------------

def test_incremental_official_pdf_ingestion_preserves_existing_corpus_and_blocks_duplicates(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "reg_sources.db"
    registry = RegulatorySourceRegistry(db_path=db_path)

    bm25_dir = tmp_path / "bm25_index"
    dense = _make_stub_dense_indexer(tmp_path)

    # Pre-seed 2 baseline chunks in temp BM25 & Qdrant (representing existing 2,684 baseline chunks)
    baseline_chunk = {
        "chunk_id": "rbi_kyc_commercial_banks_2025#c001",
        "parent_chunk_id": "rbi_kyc_commercial_banks_2025#p001",
        "doc_id": "rbi_kyc_commercial_banks_2025",
        "node_id": "n1",
        "section_path": "Chapter I > OVD",
        "clause": "3(e)",
        "level": "clause",
        "page_start": 8,
        "page_end": 8,
        "text": "Officially Valid Document (OVD) means Passport, Driving Licence, Voter ID, or Aadhaar.",
        "context_header": "[RBI KYC Directions 2025]",
        "full_content": "[RBI KYC Directions 2025]\nOfficially Valid Document (OVD) means Passport.",
        "metadata": {
            "doc_id": "rbi_kyc_commercial_banks_2025",
            "regulator": "RBI",
            "title": "Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025",
            "reference_number": "RBI/DOR/2025-26/169",
            "status": "active",
            "doc_type": "master_direction",
            "publication_date": "November 28, 2025",
        },
    }
    bm25 = BM25Indexer()
    bm25.build_index([baseline_chunk])
    bm25.save(bm25_dir)
    dense.index_chunks([baseline_chunk], batch_size=4, recreate=True, resume=False)

    retriever = HybridRetriever(bm25_indexer=bm25, dense_indexer=dense)

    pdf_bytes = _make_pdf_bytes([
        "Chapter 1 Digital Lending Directions\n1. Loan Disbursal\nAll loan disbursals and repayments shall be executed directly between the bank account of the borrower and the regulated entity without any pass-through pool account of the Lending Service Provider.\n2. Cooling-Off Period\nBorrowers shall be given an explicit cooling-off or look-up period during which they can exit a digital loan by paying principal and proportionate APR without penalty.",
        "Chapter 2 Key Fact Statement\n3. KFS Disclosure\nRegulated entities must provide a standardized Key Fact Statement (KFS) to the borrower before execution of the contract.",
    ])

    result = ingest_official_regulatory_pdf(
        pdf_bytes,
        filename="rbi_digital_lending_2022.pdf",
        title="RBI Guidelines on Digital Lending, 2022",
        regulator="RBI",
        doc_type="guideline",
        registry=registry,
        reference_number="RBI/2022-23/111",
        publication_date="September 2, 2022",
        effective_date="September 2, 2022",
        status="active",
        doc_id="rbi_digital_lending_guidelines_2022",
        raw_dir=tmp_path / "raw_pdfs",
        processed_dir=tmp_path / "processed",
        bm25_dir=bm25_dir,
        qdrant_path=str(tmp_path / "qdrant_db"),
        doc_status_path=tmp_path / "doc_status.json",
        dense_indexer=dense,
        live_retriever=retriever,
    )

    assert result["success"] is True
    assert result["duplicate_skipped"] is False
    assert result["record"].processing_status == "indexed"
    assert result["record"].page_count == 2
    assert result["new_child_chunks"] >= 1

    # Baseline chunk MUST still be present alongside newly added chunks
    reloaded_bm25 = BM25Indexer().load(bm25_dir)
    doc_ids_in_bm25 = {c["doc_id"] for c in reloaded_bm25.chunks}
    assert "rbi_kyc_commercial_banks_2025" in doc_ids_in_bm25
    assert "rbi_digital_lending_guidelines_2022" in doc_ids_in_bm25

    # Qdrant collection count grew cleanly without losing baseline point
    total_qdrant = dense.client.count(collection_name="test_reg_exp", exact=True).count
    assert total_qdrant == 1 + result["new_child_chunks"]

    # Live retriever immediately retrieves BOTH baseline & new doc
    hits_kyc = retriever.retrieve("Passport OVD KYC", top_k=5, regulator="RBI")
    assert any(c.doc_id == "rbi_kyc_commercial_banks_2025" for c in hits_kyc)

    hits_dl = retriever.retrieve("cooling-off Key Fact Statement digital lending", top_k=5, regulator="RBI")
    assert any(c.doc_id == "rbi_digital_lending_guidelines_2022" for c in hits_dl)

    # Re-uploading identical PDF must trigger duplicate prevention cleanly
    dup_res = ingest_official_regulatory_pdf(
        pdf_bytes,
        filename="rbi_digital_lending_copy.pdf",
        title="Duplicate Digital Lending Upload",
        regulator="RBI",
        doc_type="guideline",
        registry=registry,
        raw_dir=tmp_path / "raw_pdfs",
        processed_dir=tmp_path / "processed",
        bm25_dir=bm25_dir,
        qdrant_path=str(tmp_path / "qdrant_db"),
        doc_status_path=tmp_path / "doc_status.json",
        dense_indexer=dense,
    )
    assert dup_res["duplicate_skipped"] is True
    assert dup_res["record"].doc_id == "rbi_digital_lending_guidelines_2022"


# ---------------------------------------------------------------------------
# 4. Query Enhancement, Lifecycle Filtering, & Cross-Regulator Isolation
# ---------------------------------------------------------------------------

def test_query_enhancement_handles_typos_abbreviations_and_followups() -> None:
    norm, corrections = normalize_typos("What are kyK and policyhodler omubdsman regualtions?")
    assert "kyc" in norm.lower()
    assert "policyholder" in norm.lower()
    assert "ombudsman" in norm.lower()
    assert len(corrections) >= 3

    expanded = expand_regulatory_query("Check OVD requirements for kyK")
    assert "Officially Valid Document" in expanded
    assert "Know Your Customer" in expanded

    rewritten = rewrite_regulatory_followup(
        "What about NRIs for it?",
        [{"role": "user", "content": "What are the V-CIP video KYC rules for banks?"}],
    )
    assert "V-CIP" in rewritten and "NRIs" in rewritten


def test_lifecycle_ranking_prefers_active_over_superseded_and_respects_doc_type() -> None:
    superseded_chunk = RetrievedChunk(
        chunk_id="old#c1", parent_chunk_id=None, doc_id="rbi_it_outsourcing_2017_superseded",
        node_id="n1", regulator="RBI", title="2017 IT Outsourcing Circular",
        reference_number="RBI/2017/1", status="superseded", section_path="S1", clause="1",
        level="clause", page_start=1, page_end=1, text="Old outsourcing rules",
        context_header="", full_content="Old outsourcing rules", final_score=0.95,
        metadata={"doc_type": "circular"},
    )
    active_chunk = RetrievedChunk(
        chunk_id="new#c1", parent_chunk_id=None, doc_id="rbi_it_outsourcing_md_2023",
        node_id="n1", regulator="RBI", title="2023 IT Outsourcing Master Direction",
        reference_number="RBI/2023/1", status="active", section_path="S1", clause="1",
        level="clause", page_start=1, page_end=1, text="Active IT outsourcing Master Direction",
        context_header="", full_content="Active IT outsourcing Master Direction", final_score=0.70,
        metadata={"doc_type": "master_direction"},
    )
    proposed_chunk = RetrievedChunk(
        chunk_id="prop#c1", parent_chunk_id=None, doc_id="sebi_consultation_retail_algo_2025",
        node_id="n1", regulator="SEBI", title="SEBI Consultation Paper 2025",
        reference_number="SEBI/CP/2025", status="proposed", section_path="S1", clause="1",
        level="clause", page_start=1, page_end=1, text="Proposed retail algo rule",
        context_header="", full_content="Proposed retail algo rule", final_score=0.65,
        metadata={"doc_type": "consultation_paper"},
    )

    # Default excludes superseded/withdrawn completely
    default_ranked = filter_and_rank_by_lifecycle(
        [superseded_chunk, active_chunk, proposed_chunk],
        include_withdrawn=False,
    )
    assert [c.doc_id for c in default_ranked] == [
        "rbi_it_outsourcing_md_2023",
        "sebi_consultation_retail_algo_2025",
    ]

    # When historical included, active MUST still outrank superseded
    with_hist = filter_and_rank_by_lifecycle(
        [superseded_chunk, active_chunk],
        include_withdrawn=True,
        prefer_active_first=True,
    )
    assert [c.doc_id for c in with_hist] == [
        "rbi_it_outsourcing_md_2023",
        "rbi_it_outsourcing_2017_superseded",
    ]

    # doc_type filter isolates consultation_paper
    only_cp = filter_and_rank_by_lifecycle(
        [superseded_chunk, active_chunk, proposed_chunk],
        doc_type="consultation_paper",
    )
    assert [c.doc_id for c in only_cp] == ["sebi_consultation_retail_algo_2025"]


# ---------------------------------------------------------------------------
# 5. User Uploaded PDF Isolation + Admin Auth Gate + Dual Answer Modes
# ---------------------------------------------------------------------------

def test_user_pdf_isolation_admin_auth_and_dual_answer_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_singletons()
    registry = RegulatorySourceRegistry(db_path=tmp_path / "reg_sources.db")
    user_store = InMemoryUserRegDocStore()

    class _FakeRetriever:
        def __init__(self) -> None:
            self.dense_indexer = None
            self.bm25_indexer = None
            self.chunks = [
                RetrievedChunk(
                    chunk_id="rbi_kyc_commercial_banks_2025#c1",
                    parent_chunk_id=None,
                    doc_id="rbi_kyc_commercial_banks_2025",
                    node_id="n1",
                    regulator="RBI",
                    title="Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025",
                    reference_number="RBI/DOR/2025-26/169",
                    status="active",
                    section_path="Chapter III > CDD",
                    clause="16",
                    level="clause",
                    page_start=12,
                    page_end=12,
                    text="Banks must obtain an OVD before opening an account.",
                    context_header="[RBI KYC 2025]",
                    full_content="Banks must obtain an OVD before opening an account.",
                    final_score=0.8,
                    metadata={"doc_type": "master_direction", "source_origin": "official_corpus"},
                )
            ]

        def retrieve(
            self,
            query: str,
            top_k: int = 5,
            regulator: Optional[str] = None,
            include_withdrawn: bool = False,
            **kwargs: Any,
        ) -> List[RetrievedChunk]:
            if "gst" in query.lower() or "insider trading" in query.lower():
                return []
            if regulator and regulator != "RBI":
                return []
            return self.chunks[:top_k]

        def get_chunks_by_ids(self, chunk_ids: List[str], include_withdrawn: bool = False) -> List[RetrievedChunk]:
            return [c for c in self.chunks if c.chunk_id in chunk_ids]

    class _FakeGenerator:
        model_name = "fake-gemini"
        client = None
        has_key = True

        def generate_text(self, prompt: str, **kwargs: Any) -> Any:
            return ("", "fake-gemini", None, None)

        def generate_answer(self, question: str, retrieved_chunks: List[RetrievedChunk]) -> Any:
            from src.generation.models import Citation, CitationValidationResult, RegulatoryAnswer

            if not retrieved_chunks:
                return RegulatoryAnswer(
                    question=question,
                    answer="I could not find enough information in the available official documents to answer this confidently.",
                    citations=[],
                    abstained=True,
                    abstention_reason="No supporting official chunks.",
                    is_fully_verified=False,
                    citation_validation=None,
                    retrieved_chunk_ids=[],
                    model_name=self.model_name,
                )
            first = retrieved_chunks[0]
            return RegulatoryAnswer(
                question=question,
                answer=f"Grounded answer from {first.title} [Citation: {first.chunk_id}].",
                citations=[
                    Citation(
                        chunk_id=first.chunk_id,
                        doc_id=first.doc_id,
                        regulator=first.regulator,
                        title=first.title,
                        section_path=first.section_path,
                        clause=first.clause,
                        page_start=first.page_start,
                        page_end=first.page_end,
                        status=first.status,
                        inline_tag=f"[Citation: {first.chunk_id}]",
                        is_valid=True,
                        reference_number=first.reference_number,
                    )
                ],
                abstained=False,
                is_fully_verified=True,
                citation_validation=CitationValidationResult(
                    total_citations=1,
                    valid_citations=1,
                    invalid_citations=0,
                    all_valid=True,
                    is_fully_verified=True,
                ),
                retrieved_chunk_ids=[c.chunk_id for c in retrieved_chunks],
                model_name=self.model_name,
            )

    app = create_app()
    fake_retriever = _FakeRetriever()
    app.dependency_overrides[get_regulatory_registry] = lambda: registry
    app.dependency_overrides[get_user_reg_doc_store] = lambda: user_store
    app.dependency_overrides[get_retriever] = lambda: fake_retriever
    app.dependency_overrides[get_generator] = lambda: _FakeGenerator()
    app.dependency_overrides[get_query_generator] = lambda: None

    client = TestClient(app)

    # A. Public sources catalog excludes internal paths and exposes the 4 baseline docs
    pub_res = client.get("/regulatory/sources")
    assert pub_res.status_code == 200
    pub_data = pub_res.json()
    assert len(pub_data["sources"]) == 4

    # B. Admin endpoints refuse access when REGULATORY_ADMIN_KEY is empty -> 403
    monkeypatch.setattr(settings, "regulatory_admin_key", "")
    assert client.get("/regulatory/admin/sources").status_code == 403

    # C. Admin endpoints reject wrong key -> 401 and accept valid X-Admin-Key -> 200
    monkeypatch.setattr(settings, "regulatory_admin_key", "super-secret-admin-key-987")
    assert client.get("/regulatory/admin/sources", headers={"X-Admin-Key": "wrong"}).status_code == 401
    admin_ok = client.get("/regulatory/admin/sources", headers={"X-Admin-Key": "super-secret-admin-key-987"})
    assert admin_ok.status_code == 200

    # D. Ephemeral User PDF Upload -> stays strictly out of official registry!
    user_pdf = _make_pdf_bytes([
        "Custom Internal Circular Draft\nSection 4.1 Tokenization Threshold\nMerchants processing recurring card payments must store network tokens only with explicit customer consent."
    ])
    up_res = client.post(
        "/regulatory/user-docs/upload",
        json={
            "filename": "merchant_token_circular.pdf",
            "content_base64": base64.b64encode(user_pdf).decode("ascii"),
            "title": "Merchant Card Tokenization Draft",
        },
    )
    assert up_res.status_code == 200
    up_body = up_res.json()
    assert up_body["source_origin"] == "user_uploaded"
    assert up_body["status"] == "user_provided"
    uid = up_body["user_doc_id"]

    # Official source count MUST remain 4 (no contamination!)
    assert len(client.get("/regulatory/sources").json()["sources"]) == 4

    # Querying with user_doc_id retrieves the user chunks clearly tagged user_uploaded
    ret_user = client.post(
        "/retrieve",
        json={"question": "recurring card network tokens", "user_doc_id": uid, "top_k": 5},
    )
    assert ret_user.status_code == 200
    ret_chunks = ret_user.json()["chunks"]
    assert any(
        c["source_origin"] == "user_uploaded" and c["status"] == "user_provided"
        for c in ret_chunks
    )

    ask_user = client.post(
        "/ask",
        json={"question": "What does my uploaded PDF say about network tokens?", "user_doc_id": uid, "top_k": 5},
    )
    assert ask_user.status_code == 200
    assert ask_user.json()["citations"][0]["source_origin"] == "user_uploaded"

    # Deleting user doc session succeeds and PDF endpoint returns 404 thereafter
    assert client.get(f"/regulatory/user-docs/{uid}/pdf").status_code == 200
    assert client.delete(f"/regulatory/user-docs/{uid}").status_code == 200
    assert client.get(f"/regulatory/user-docs/{uid}/pdf").status_code == 404

    # E. General Financial Education vs Out-of-Corpus Abstention
    edu_res = client.post("/ask", json={"question": "What is an IPO?"})
    assert edu_res.status_code == 200
    edu_data = edu_res.json()
    assert edu_data["resolved_mode"] == "general_education"
    assert edu_data["abstained"] is False
    assert "Initial Public Offering" in edu_data["answer"]

    gst_res = client.post("/ask", json={"question": "What is the GST tax rate on motorcycles?"})
    assert gst_res.status_code == 200
    gst_data = gst_res.json()
    assert gst_data["resolved_mode"] == "regulatory_interpretation"
    assert gst_data["abstained"] is True

    pit_res = client.post(
        "/ask",
        json={"question": "What are SEBI insider trading penalties under PIT Regulations 2015?", "regulator": "SEBI"},
    )
    assert pit_res.status_code == 200
    assert pit_res.json()["resolved_mode"] == "regulatory_interpretation"
    assert pit_res.json()["abstained"] is True

    reset_singletons()


# ---------------------------------------------------------------------------
# 6. Expanded Evaluation Benchmark v3 Execution
# ---------------------------------------------------------------------------

def test_expanded_benchmark_v3_metrics_on_multi_source_corpus() -> None:
    docs = [
        ("rbi_kyc_commercial_banks_2025", "RBI", "active", "master_direction",
         "Officially Valid Document OVD Passport Driving Licence Aadhaar KYC identity verification."),
        ("sebi_lodr_master_circular_2024", "SEBI", "active", "master_circular",
         "Listed entity Related Party Transaction RPT Audit Committee financial results disclosure."),
        ("irdai_pphi_2024", "IRDAI", "active", "regulation",
         "Policyholder protection free look cancellation period Insurance Ombudsman grievance redressal."),
        ("rbi_kyc_md_2016_withdrawn", "RBI", "withdrawn", "master_direction",
         "Replaced 2016 RBI Master Direction Small Account simplified KYC checks withdrawn."),
        ("rbi_digital_lending_guidelines_2022", "RBI", "active", "guideline",
         "Digital Lending Guidelines 2022 loan disbursement bank account borrower cooling-off period Key Fact Statement KFS."),
        ("sebi_consultation_retail_algo_2025", "SEBI", "proposed", "consultation_paper",
         "SEBI 2025 consultation paper proposed retail algorithmic trading disclosure."),
        ("rbi_it_outsourcing_md_2023", "RBI", "active", "master_direction",
         "Current RBI Master Direction Outsourcing of Information Technology IT Services 2023."),
        ("rbi_it_outsourcing_2017_superseded", "RBI", "superseded", "circular",
         "Old 2017 IT outsourcing circular framework superseded by 2023 Master Direction."),
    ]

    class _BenchmarkRetriever:
        def retrieve(
            self,
            query: str,
            top_k: int = 5,
            regulator: Optional[str] = None,
            include_withdrawn: bool = False,
            **kwargs: Any,
        ) -> List[RetrievedChunk]:
            q_tokens = set(query.lower().replace("(", " ").replace(")", " ").replace(",", " ").split())
            scored: List[RetrievedChunk] = []
            for idx, (doc_id, reg, status, dtype, text) in enumerate(docs):
                if not include_withdrawn and status in {"withdrawn", "superseded"}:
                    continue
                if regulator and reg != regulator:
                    continue
                d_tokens = set(text.lower().split())
                overlap = len(q_tokens & d_tokens)
                if overlap <= 0:
                    continue
                # Notice superseded intentionally ties or slightly beats active score before lifecycle ranker
                score = float(overlap) + (0.05 if status == "superseded" else 0.0)
                scored.append(
                    RetrievedChunk(
                        chunk_id=f"{doc_id}#c1",
                        parent_chunk_id=None,
                        doc_id=doc_id,
                        node_id=f"n{idx}",
                        regulator=reg,
                        title=text[:50],
                        reference_number=doc_id.upper(),
                        status=status,
                        section_path="Section 1",
                        clause="1",
                        level="clause",
                        page_start=1,
                        page_end=1,
                        text=text,
                        context_header=f"[{reg}]",
                        full_content=text,
                        final_score=score,
                        metadata={"doc_type": dtype},
                    )
                )
            scored.sort(key=lambda c: c.final_score, reverse=True)
            return scored[:top_k]

    raw_report = evaluate_expanded_cases(retriever=_BenchmarkRetriever(), use_query_expansion=False)
    expanded_report = evaluate_expanded_cases(retriever=_BenchmarkRetriever(), use_query_expansion=True)

    assert expanded_report["total_cases"] == 12
    assert expanded_report["mode_classification_accuracy"] == 1.0
    assert expanded_report["lifecycle_pass_rate"] == 1.0
    assert expanded_report["abstention_pass_rate"] == 1.0
    assert expanded_report["mean_recall_at_k"] >= raw_report["mean_recall_at_k"]
    assert expanded_report["mean_recall_at_k"] >= 0.9
    assert expanded_report["mean_mrr"] >= 0.9
