"""Isolated Insurance RAG engine: in-memory per-upload policy retrieval + read-only IRDAI Q&A."""

from collections import OrderedDict
import json
import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from config import settings
from src.indexing.bm25_indexer import BM25Indexer, tokenize_for_bm25
from src.insurance.document_processor import extract_policy_document
from src.insurance.models import (
    GENERAL_INSURANCE_DISCLAIMER,
    GeneralInsuranceAnswerResponse,
    InsuranceCitation,
    InsuranceEvidenceChunk,
    PolicyChunk,
    UploadedPolicySummary,
)

logger = logging.getLogger(__name__)

_CITATION_TAG_RE = re.compile(r"\[Citation:\s*([^\]]+?)\s*\]", re.IGNORECASE)


class PolicySessionNotFoundError(KeyError):
    """Raised when an uploaded policy session ID is missing or expired."""


class InMemoryPolicySession:
    """Thread-safe container for one uploaded insurance policy's in-memory index and bytes."""

    def __init__(
        self,
        *,
        summary: UploadedPolicySummary,
        chunks: List[PolicyChunk],
        page_texts: Dict[int, str],
        extracted_facts: Dict[str, str],
        raw_pdf_bytes: bytes,
        created_at: float,
    ) -> None:
        self.policy_id = summary.policy_id
        self.summary = summary
        self.chunks = chunks
        self.page_texts = page_texts
        self.extracted_facts = extracted_facts
        self.raw_pdf_bytes = raw_pdf_bytes
        self.created_at = created_at
        self.last_accessed = created_at

        self.bm25 = BM25Indexer()
        child_dicts: List[Dict[str, Any]] = []
        parent_map: Dict[str, Dict[str, Any]] = {}
        self.chunk_by_id: Dict[str, PolicyChunk] = {}

        for ch in chunks:
            self.chunk_by_id[ch.chunk_id] = ch
            raw = {
                "chunk_id": ch.chunk_id,
                "parent_chunk_id": ch.parent_chunk_id,
                "doc_id": ch.policy_id,
                "regulator": "POLICY",
                "title": summary.policy_name,
                "section_path": ch.section_path,
                "clause": ch.clause,
                "page_start": ch.page_start,
                "page_end": ch.page_end,
                "status": "active",
                "text": ch.text,
                "full_content": ch.full_content,
                "metadata": {
                    "doc_id": ch.policy_id,
                    "title": summary.policy_name,
                    "regulator": "POLICY",
                    "section_path": ch.section_path,
                    "clause": ch.clause,
                    "page_start": ch.page_start,
                    "page_end": ch.page_end,
                    "status": "active",
                },
            }
            if ch.is_parent:
                parent_map[ch.chunk_id] = raw
            else:
                child_dicts.append(raw)

        self.child_chunks: List[PolicyChunk] = [c for c in chunks if not c.is_parent]
        self.parent_map = parent_map
        if child_dicts:
            self.bm25.build_index(child_dicts, parent_chunks=parent_map)

    def search(self, query: str, top_k: int = 6) -> List[InsuranceEvidenceChunk]:
        """Search strictly inside this uploaded policy's in-memory BM25 index."""
        if not self.child_chunks or self.bm25.bm25 is None:
            return []

        hits = self.bm25.search(
            query=query,
            top_k=max(1, top_k),
            include_withdrawn=True,
        )
        results: List[InsuranceEvidenceChunk] = []
        seen_ids = set()

        def _append_hit(raw_chunk: Dict[str, Any], score: float) -> None:
            cid = str(raw_chunk.get("chunk_id") or "")
            if not cid or cid in seen_ids or float(score) <= 0.0:
                return
            seen_ids.add(cid)
            pid = raw_chunk.get("parent_chunk_id")
            parent_text: Optional[str] = None
            if pid and pid in self.parent_map:
                parent_text = self.parent_map[pid].get("text")
            results.append(
                InsuranceEvidenceChunk(
                    chunk_id=cid,
                    doc_id=self.policy_id,
                    title=self.summary.policy_name,
                    source_type="uploaded_policy",
                    regulator=None,
                    section_path=str(raw_chunk.get("section_path") or "Policy Document"),
                    clause=raw_chunk.get("clause"),
                    page_start=int(raw_chunk.get("page_start") or 1),
                    page_end=int(raw_chunk.get("page_end") or 1),
                    status="active",
                    text=str(raw_chunk.get("text") or ""),
                    parent_context=parent_text,
                    bm25_score=round(float(score), 4),
                    dense_score=None,
                    rrf_score=None,
                )
            )

        for raw_chunk, score in hits:
            _append_hit(raw_chunk, float(score))

        # BM25Okapi yields non-positive IDF when a compact 1-3 page PDF has few chunks.
        # Supplement with exact lexical overlap over this policy's tokens when needed.
        if len(results) < top_k and self.bm25.chunks:
            stop_words = {
                "is", "the", "a", "an", "for", "of", "and", "or", "to", "in", "it", "my",
                "this", "what", "are", "does", "how", "do", "can", "will", "if", "on", "with",
                "policy", "insurance", "plan", "cover", "covered", "coverage", "provide", "apply",
            }
            q_tokens = [t for t in tokenize_for_bm25(query) if t not in stop_words and len(t) >= 3]
            if not q_tokens:
                q_tokens = [t for t in tokenize_for_bm25(query) if t not in {"is", "the", "a", "an", "to", "of"}]
            q_set = set(q_tokens)
            overlap_scored: List[Tuple[Dict[str, Any], float]] = []
            for raw_chunk, doc_tokens in zip(self.bm25.chunks, self.bm25.corpus_tokens):
                cid = str(raw_chunk.get("chunk_id") or "")
                if not cid or cid in seen_ids:
                    continue
                doc_set = set(doc_tokens)
                matches = q_set & doc_set
                if not matches:
                    continue
                tf_sum = sum(doc_tokens.count(tok) for tok in matches)
                lexical_score = len(matches) + (0.1 * min(tf_sum, 10))
                overlap_scored.append((raw_chunk, lexical_score))
            overlap_scored.sort(key=lambda pair: pair[1], reverse=True)
            for raw_chunk, score in overlap_scored[: max(1, top_k - len(results))]:
                _append_hit(raw_chunk, score)

        return results[:top_k]


class InMemoryPolicyStore:
    """Bounded LRU + TTL session store for uploaded insurance policies.

    Never writes uploaded user policies into regulatory or company databases/indexes.
    """

    def __init__(
        self,
        *,
        max_sessions: Optional[int] = None,
        ttl_seconds: Optional[int] = None,
        max_upload_bytes: Optional[int] = None,
        time_fn: Callable[[], float] = time.time,
    ) -> None:
        self.max_sessions = max_sessions if max_sessions is not None else settings.insurance_max_sessions
        self.ttl_seconds = ttl_seconds if ttl_seconds is not None else settings.insurance_session_ttl_seconds
        self.max_upload_bytes = (
            max_upload_bytes
            if max_upload_bytes is not None
            else settings.insurance_max_upload_mb * 1024 * 1024
        )
        self._time_fn = time_fn
        self._lock = threading.RLock()
        self._sessions: "OrderedDict[str, InMemoryPolicySession]" = OrderedDict()

    def _evict_expired_locked(self) -> None:
        now = self._time_fn()
        expired = [
            pid
            for pid, sess in self._sessions.items()
            if (now - sess.last_accessed) > self.ttl_seconds
        ]
        for pid in expired:
            self._sessions.pop(pid, None)

    def create_session_from_pdf(
        self,
        raw_bytes: bytes,
        filename: str,
        *,
        policy_name_hint: Optional[str] = None,
        insurer_hint: Optional[str] = None,
        policy_type_hint: Optional[str] = None,
    ) -> InMemoryPolicySession:
        """Validate, extract, and index an uploaded PDF into an isolated session."""
        summary, chunks, page_texts, extracted_facts = extract_policy_document(
            raw_bytes,
            filename,
            policy_name_hint=policy_name_hint,
            insurer_hint=insurer_hint,
            policy_type_hint=policy_type_hint,
            max_bytes=self.max_upload_bytes,
        )
        now = self._time_fn()
        session = InMemoryPolicySession(
            summary=summary,
            chunks=chunks,
            page_texts=page_texts,
            extracted_facts=extracted_facts,
            raw_pdf_bytes=raw_bytes,
            created_at=now,
        )
        with self._lock:
            self._evict_expired_locked()
            self._sessions[summary.policy_id] = session
            self._sessions.move_to_end(summary.policy_id)
            while len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)
        return session

    def get_session(self, policy_id: str) -> InMemoryPolicySession:
        """Retrieve an active uploaded policy session or raise PolicySessionNotFoundError."""
        with self._lock:
            self._evict_expired_locked()
            sess = self._sessions.get(policy_id)
            if sess is None:
                raise PolicySessionNotFoundError(
                    f"Uploaded policy session '{policy_id}' was not found or has expired. Please upload the PDF again."
                )
            sess.last_accessed = self._time_fn()
            self._sessions.move_to_end(policy_id)
            return sess

    def delete_session(self, policy_id: str) -> UploadedPolicySummary:
        """Delete an uploaded policy session and release its in-memory PDF/index."""
        with self._lock:
            self._evict_expired_locked()
            sess = self._sessions.pop(policy_id, None)
            if sess is None:
                raise PolicySessionNotFoundError(
                    f"Uploaded policy session '{policy_id}' was not found or has expired."
                )
            summary = sess.summary
            sess.raw_pdf_bytes = b""
            sess.chunks.clear()
            sess.page_texts.clear()
            return summary

    def session_count(self) -> int:
        with self._lock:
            self._evict_expired_locked()
            return len(self._sessions)


# ---------------------------------------------------------------------------
# General Insurance Educational Topics + Read-Only IRDAI Regulatory Q&A
# ---------------------------------------------------------------------------

_GENERAL_TOPICS: List[Tuple[Tuple[str, ...], Dict[str, Any]]] = [
    (
        ("health vs term", "difference between", "term vs life", "health insurance vs", "life vs term", "compare insurance"),
        {
            "topic": "Health vs Term vs Life Insurance",
            "everyday_explanation": (
                "**Health insurance** pays for medical and hospital treatment bills while you are alive. "
                "**Term insurance** is pure life protection that pays a fixed sum to your family if the "
                "insured person passes away during the policy term, usually with lower premiums and no maturity payout.\n\n"
                "**Traditional or savings life insurance** (such as endowment or ULIP plans) combines life cover with "
                "long-term savings or market-linked investments, so premiums are much higher for the same cover amount."
            ),
            "key_points": [
                "Health insurance protects against hospital bills, surgery costs, and pre/post-hospitalisation expenses.",
                "Term insurance provides high life cover at a relatively low annual cost, but typically pays nothing if you outlive the policy term.",
                "Savings life plans mix insurance and investing; returns depend on policy structure, bonuses, or market performance.",
                "One type does not replace the other — medical emergencies need health cover, while income dependents rely on term cover.",
            ],
            "buying_checklist": [
                "Keep protection needs (medical bills vs family income replacement) separate from savings goals.",
                "Check whether a term cover amount is enough to cover family living costs and major loans.",
                "In health plans, inspect room-rent limits, co-payment clauses, and disease waiting periods.",
                "In savings life plans, compare surrender penalties and lock-in periods before committing.",
            ],
            "example": (
                "Illustrative example (not an official rule): A person with young dependents may hold a "
                "health plan for hospitalisation bills and a separate term plan for family income protection, "
                "rather than relying on a single policy for both goals."
            ),
        },
    ),
    (
        ("waiting period", "pre-existing", "pre existing", "ped"),
        {
            "topic": "Waiting Periods & Pre-Existing Diseases (PED)",
            "everyday_explanation": (
                "A **waiting period** is the initial window after buying a health policy during which certain "
                "claims are not covered yet, even though your policy is active.\n\n"
                "There are usually three kinds: an **initial waiting period** (often 30 days for non-accidental illnesses), "
                "**specific illness waiting periods** (for listed treatments like cataract or hernia), and a "
                "**pre-existing disease (PED) waiting period** for health conditions you already had before buying the policy."
            ),
            "key_points": [
                "Accidental hospitalisation is generally covered from day one unless an exclusion states otherwise.",
                "Always declare every diagnosed condition or regular medication honestly on the proposal form.",
                "Wait times reset or reduce depending on continuous renewals and porting rules in your policy wording.",
            ],
            "buying_checklist": [
                "Check the exact number of months or years for initial, specific illness, and PED waiting periods.",
                "Confirm what counts as a pre-existing condition in the policy definitions section.",
                "Ask whether reducing the PED waiting period via an add-on changes your premium.",
            ],
            "example": (
                "Illustrative example (not an official rule): If a health policy has a 36-month PED waiting period "
                "and you declared hypertension when joining, treatments linked to hypertension become eligible only after "
                "completing 36 continuous months of cover."
            ),
        },
    ),
    (
        ("deductible", "co-pay", "copay", "co-payment", "copayment", "out of pocket"),
        {
            "topic": "Deductibles vs Co-Payments",
            "everyday_explanation": (
                "Both **deductibles** and **co-payments** mean you pay a part of the hospital or claim bill from your own pocket, "
                "usually in exchange for a lower annual premium.\n\n"
                "A **deductible** is a fixed rupee amount you must pay first before the insurer starts paying. "
                "A **co-payment (co-pay)** is a fixed percentage (for example 10% or 20%) of every eligible claim bill that you share with the insurer."
            ),
            "key_points": [
                "Deductible = fixed rupee amount paid before insurance pays.",
                "Co-payment = fixed percentage share paid on each admissible claim.",
                "Some senior-citizen plans or zone-based policies include mandatory co-payments if you get treated in a higher-cost city.",
            ],
            "buying_checklist": [
                "Check whether a co-pay is compulsory (age-based or zone-based) or optional.",
                "For super top-up health plans, check whether the deductible applies once per year (aggregate) or per claim.",
                "Make sure you can comfortably pay the deductible or co-pay share in an emergency.",
            ],
            "example": (
                "Illustrative example (not an official rule): On a ₹1,00,000 admissible bill with a ₹20,000 deductible, "
                "you pay ₹20,000 and the insurer considers the remaining ₹80,000. On a 20% co-payment with no deductible, "
                "you pay ₹20,000 and the insurer considers ₹80,000 on every claim."
            ),
        },
    ),
    (
        ("claim", "cashless", "reimbursement", "settlement", "tpa", "reject", "rejected"),
        {
            "topic": "How Insurance Claims Work & Why Delays Happen",
            "everyday_explanation": (
                "In health insurance, claims happen in two ways: **cashless** (at a network hospital, where the insurer settles "
                "approved costs directly with the hospital) or **reimbursement** (where you pay first and submit bills for refund later).\n\n"
                "Claims are most commonly delayed or partly cut due to missing documents, treatment falling under an exclusion or waiting period, "
                "room-rent caps (proportionate deductions), or late intimation."
            ),
            "key_points": [
                "Check whether nearby hospitals you actually visit are on the insurer's cashless network.",
                "Follow pre-authorisation timelines for planned admissions and notify the insurer quickly in emergencies.",
                "Keep discharge summaries, itemised bills, diagnostic reports, and payment receipts safely.",
            ],
            "buying_checklist": [
                "Look up claim intimation deadlines (e.g., 24–48 hours for emergencies, 15–30 days for reimbursement).",
                "Check if non-medical items (consumables) or room-rent proportionate deductions apply.",
                "Note the grievance redressal and Insurance Ombudsman escalation details.",
            ],
            "example": (
                "Illustrative example (not an official rule): Choosing a hospital room above your policy's allowed room-rent limit "
                "can trigger proportionate deductions on doctor and surgery fees, not just the extra room charge."
            ),
        },
    ),
    (
        ("exclusion", "not covered", "sub-limit", "sublimit", "room rent"),
        {
            "topic": "Exclusions, Sub-Limits & Room Rent Caps",
            "everyday_explanation": (
                "**Exclusions** are illnesses, treatments, or situations the policy refuses to pay for — either temporarily during waiting periods "
                "or permanently (such as cosmetic procedures unless medically necessary after an accident).\n\n"
                "**Sub-limits** (including room-rent caps or disease-wise caps) put a smaller ceiling inside your overall Sum Insured."
            ),
            "key_points": [
                "Permanent exclusions apply throughout the policy life; waiting-period exclusions lift after the stated period.",
                "Room-rent caps often reduce associated medical bills proportionately if you choose a costlier room.",
                "A large Sum Insured is less useful if major procedures have tight rupee sub-limits.",
            ],
            "buying_checklist": [
                "Read the Permanent Exclusions and Disease Sub-Limits sections before relying on headline cover.",
                "Prefer clear, high or no room-rent caps if your budget permits.",
            ],
            "example": (
                "Illustrative example (not an official rule): Even with a ₹10 lakh cover, a ₹50,000 sub-limit on a listed procedure "
                "caps payout for that procedure at ₹50,000."
            ),
        },
    ),
    (
        ("renew", "expiry", "expire", "grace", "free look", "free-look", "cancel", "port", "moratorium"),
        {
            "topic": "Policy Expiry, Renewal, Grace Period & Free-Look",
            "everyday_explanation": (
                "If you miss your renewal payment date, policies normally give a short **grace period** to pay without losing continuity, "
                "though claims during an unpaid break may be affected.\n\n"
                "After buying a new policy, a **free-look period** allows you to review the full policy wording and cancel for a refund "
                "(minus permitted charges) if terms do not match what you expected."
            ),
            "key_points": [
                "Never rely on claims occurring during an unpaid grace period — check exact policy rules.",
                "Continuous renewal preserves accrued waiting-period credits and No Claim Bonus.",
                "Use the free-look window immediately after receiving policy documents to verify every clause.",
            ],
            "buying_checklist": [
                "Confirm the exact free-look cancellation window and refund deductions in writing.",
                "Note your renewal due date and grace period length.",
                "Check portability notice timelines if switching insurers later.",
            ],
            "example": None,
        },
    ),
    (
        ("term", "pure life", "death benefit"),
        {
            "topic": "What Is Term Insurance?",
            "everyday_explanation": (
                "**Term insurance** is a straightforward life protection plan. You pay a regular premium for a chosen number of years "
                "(the policy term), and if the insured person passes away during that term, the insurer pays the Sum Assured to the nominee.\n\n"
                "Because standard term plans do not include an investment or maturity return if you survive the term, "
                "you usually get much larger family protection per rupee of premium compared to savings life plans."
            ),
            "key_points": [
                "Pure protection: designed to replace lost family income or pay off liabilities if death occurs during the term.",
                "Usually offers lump-sum, monthly income, or combined payout choices for nominees.",
                "Honest disclosure of health, smoking/alcohol habits, occupation, and existing cover is critical so claims are not disputed later.",
            ],
            "buying_checklist": [
                "Check the policy term (coverage age) and exact exclusions (such as initial suicide clause rules).",
                "Verify nominee details cleanly on the policy schedule.",
                "Compare riders carefully (accidental death, critical illness, waiver of premium) for exact definitions.",
            ],
            "example": None,
        },
    ),
    (
        ("health insurance", "mediclaim", "hospital"),
        {
            "topic": "What Is Health Insurance?",
            "everyday_explanation": (
                "**Health insurance** covers eligible medical expenses — such as hospital room charges, surgery fees, diagnostics, "
                "daycare procedures, and pre/post-hospitalisation costs — up to your chosen Sum Insured.\n\n"
                "Instead of draining emergency savings during an unexpected hospital stay, you pay an annual premium so the insurer shares or bears eligible medical bills."
            ),
            "key_points": [
                "Covers hospitalisation and listed daycare treatments, subject to waiting periods and exclusions.",
                "Can be bought individually or as a family floater sharing one cover limit.",
                "Key things to inspect: Sum Insured, waiting periods, co-payments, room-rent limits, and cashless hospitals.",
            ],
            "buying_checklist": [
                "Check initial, specific-disease, and pre-existing disease waiting periods.",
                "Verify room-rent eligibility, co-payment %, and deductible terms.",
                "Check restoration benefits and No Claim Bonus rules.",
            ],
            "example": None,
        },
    ),
    (
        ("life insurance", "endowment", "ulip", "surrender", "benefit illustration"),
        {
            "topic": "What Is Life Insurance?",
            "everyday_explanation": (
                "**Life insurance** promises to pay a benefit to your nominee if the insured person passes away, and some plans also pay "
                "a benefit if you survive until the end of the policy term.\n\n"
                "Pure protection plans (**term insurance**) focus solely on life cover, while **savings/investment life plans** "
                "(endowment, money-back, ULIP) combine life cover with long-term savings or market-linked funds."
            ),
            "key_points": [
                "Always separate guaranteed benefits from non-guaranteed projected returns in benefit illustrations.",
                "Early exit (surrender) in savings policies can lead to lower payouts or surrender charges.",
                "Check premium-paying term versus policy term clearly.",
            ],
            "buying_checklist": [
                "Read the Benefit Illustration carefully — distinguish guaranteed vs projected columns.",
                "Verify lock-in periods, surrender charges, and paid-up rules.",
                "Check free-look period rights right after receiving the policy bond.",
            ],
            "example": None,
        },
    ),
]

_DEFAULT_GENERAL_TOPIC: Dict[str, Any] = {
    "topic": "Understanding Insurance Basics & What to Check Before Buying",
    "everyday_explanation": (
        "Insurance works by transferring large unexpected financial risks — such as major hospital bills (**health insurance**), "
        "loss of family income (**term/life insurance**), or vehicle damage (**motor insurance**) — to an insurer in exchange for a regular premium.\n\n"
        "Every policy is governed by two things: what it promises to pay (**Sum Insured / Benefits**) and the conditions attached to it "
        "(**waiting periods, exclusions, deductibles, co-payments, and sub-limits**)."
    ),
    "key_points": [
        "Read what is covered AND what is excluded before relying on any brochure highlight.",
        "Always declare medical history, habits, and existing policies truthfully on the proposal form.",
        "Check free-look cancellation, renewal grace periods, and claim-filing timelines.",
    ],
    "buying_checklist": [
        "1. Coverage vs Exclusions: confirm what illnesses or events are covered or excluded.",
        "2. Cost sharing: check co-payments, deductibles, and room-rent or procedure caps.",
        "3. Waiting periods: note initial, specific illness, and pre-existing disease wait times.",
        "4. Claims & Renewal: verify cashless network hospitals, documents required, and free-look / grace windows.",
    ],
    "example": None,
}


def _match_general_topic(question: str, category: Optional[str]) -> Dict[str, Any]:
    low = f"{category or ''} {question}".lower()
    for keywords, info in _GENERAL_TOPICS:
        if any(kw in low for kw in keywords):
            return info
    return _DEFAULT_GENERAL_TOPIC


def _map_regulatory_chunk_to_insurance_evidence(rc: Any) -> InsuranceEvidenceChunk:
    return InsuranceEvidenceChunk(
        chunk_id=str(getattr(rc, "chunk_id", "")),
        doc_id=str(getattr(rc, "doc_id", "")),
        title=str(getattr(rc, "title", "")),
        source_type="irdai_regulation",
        regulator=str(getattr(rc, "regulator", "IRDAI")),
        section_path=str(getattr(rc, "section_path", "")),
        clause=getattr(rc, "clause", None),
        page_start=int(getattr(rc, "page_start", 1) or 1),
        page_end=int(getattr(rc, "page_end", 1) or 1),
        status=str(getattr(rc, "status", "active")),
        text=str(getattr(rc, "text", "")),
        parent_context=getattr(rc, "parent_context", None),
        bm25_score=getattr(rc, "bm25_score", None),
        dense_score=getattr(rc, "dense_score", None),
        rrf_score=getattr(rc, "rrf_score", None),
    )


def _extract_valid_citations_from_text(
    text: str,
    chunks: List[InsuranceEvidenceChunk],
) -> List[InsuranceCitation]:
    by_id = {c.chunk_id: c for c in chunks}
    cited: List[InsuranceCitation] = []
    seen = set()
    for m in _CITATION_TAG_RE.finditer(text or ""):
        raw_id = m.group(1).strip()
        if raw_id in by_id and raw_id not in seen:
            ch = by_id[raw_id]
            seen.add(raw_id)
            cited.append(
                InsuranceCitation(
                    chunk_id=ch.chunk_id,
                    doc_id=ch.doc_id,
                    title=ch.title,
                    source_type=ch.source_type,
                    regulator=ch.regulator,
                    section_path=ch.section_path,
                    page_start=ch.page_start,
                    page_end=ch.page_end,
                    status=ch.status,
                    quote_snippet=(ch.text or "")[:320],
                    is_valid=True,
                )
            )
    if not cited and chunks:
        # Attach verified top retrieved chunks as supporting citations without claiming inline tags existed
        for ch in chunks[:4]:
            if ch.chunk_id not in seen:
                seen.add(ch.chunk_id)
                cited.append(
                    InsuranceCitation(
                        chunk_id=ch.chunk_id,
                        doc_id=ch.doc_id,
                        title=ch.title,
                        source_type=ch.source_type,
                        regulator=ch.regulator,
                        section_path=ch.section_path,
                        page_start=ch.page_start,
                        page_end=ch.page_end,
                        status=ch.status,
                        quote_snippet=(ch.text or "")[:320],
                        is_valid=True,
                    )
                )
    return cited


def _strip_unknown_citations(text: str, valid_ids: set[str]) -> str:
    # Normalize bare [<chunk_id>] or [<id1>, <id2>] tags into [Citation: <chunk_id>] when valid
    def _normalize_bare(m: re.Match[str]) -> str:
        raw_inner = m.group(1)
        parts = [p.strip() for p in raw_inner.split(",") if p.strip()]
        if parts and all(p in valid_ids for p in parts):
            return " ".join(f"[Citation: {p}]" for p in parts)
        return m.group(0)

    normalized = re.sub(r"\[([A-Za-z0-9_.,\s-]+)\]", _normalize_bare, text or "")

    def _repl(m: re.Match[str]) -> str:
        cid = m.group(1).strip()
        return m.group(0) if cid in valid_ids else ""

    cleaned = _CITATION_TAG_RE.sub(_repl, normalized)
    # Collapse excess spaces/tabs within lines while preserving markdown newlines (\n / \n\n)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def answer_general_insurance_question(
    question: str,
    *,
    policy_category: Optional[str] = None,
    top_k: int = 6,
    retriever: Optional[Any] = None,
    generator: Optional[Any] = None,
) -> GeneralInsuranceAnswerResponse:
    """Answer beginner general insurance questions, backed read-only by IRDAI rules."""
    topic = _match_general_topic(question, policy_category)
    warnings: List[str] = []
    evidence_chunks: List[InsuranceEvidenceChunk] = []

    # Read-only lookup into existing IRDAI regulatory index (withdrawn excluded)
    if retriever is not None:
        try:
            search_q = f"{question} IRDAI policyholder" if not policy_category else f"{policy_category} insurance {question}"
            raw_hits = retriever.retrieve(
                query=search_q,
                top_k=top_k,
                regulator="IRDAI",
                include_withdrawn=False,
            )
            evidence_chunks = [_map_regulatory_chunk_to_insurance_evidence(rc) for rc in (raw_hits or [])]
        except Exception as exc:
            logger.warning("IRDAI regulatory lookup skipped/failed: %s", exc)
            warnings.append("Official IRDAI regulatory search is currently unavailable; showing general educational guidance only.")
    else:
        warnings.append("IRDAI regulatory retriever was not provided; showing general educational overview only.")

    insufficient_irdai = len(evidence_chunks) == 0
    everyday_explanation = topic["everyday_explanation"]
    key_points = list(topic["key_points"])
    buying_checklist = list(topic["buying_checklist"])
    example_text = topic.get("example")
    irdai_summary = ""
    ai_used = False
    model_used: Optional[str] = None
    error_msg: Optional[str] = None

    if insufficient_irdai:
        irdai_summary = (
            "No matching official clause was found in the available IRDAI regulatory documents "
            "(IRDAI PPHI Regulations, 2024) for this exact question. The explanation above is "
            "general beginner guidance only."
        )
    else:
        # Build clean deterministic IRDAI summary as immediate reliable baseline
        excerpt_lines = []
        for ch in evidence_chunks[:3]:
            snippet = re.sub(r"\s+", " ", ch.text).strip()[:220]
            excerpt_lines.append(
                f"- **{ch.section_path or 'Policyholder Regulation'}** (p. {ch.page_start}): "
                f"{snippet}… [Citation: {ch.chunk_id}]"
            )
        irdai_summary = (
            "Relevant provisions from **IRDAI (Protection of Policyholders' Interests, Operations and Allied Matters of Insurers) Regulations, 2024**:\n\n"
            + "\n".join(excerpt_lines)
        )

    # Dynamically answer any insurance question with Gemini when available (with or without IRDAI hits)
    can_try_llm = (
        generator is not None
        and getattr(generator, "has_key", False)
        and getattr(generator, "client", None) is not None
        and hasattr(generator, "generate_text")
    )
    if can_try_llm:
        permitted_ids = [c.chunk_id for c in evidence_chunks]
        ctx_blocks = []
        for idx, c in enumerate(evidence_chunks, 1):
            ctx_blocks.append(
                f"--- IRDAI SOURCE {idx} ---\n"
                f"Chunk ID: {c.chunk_id}\n"
                f"Document: {c.title} (Regulator: {c.regulator}, Section: {c.section_path}, Pages: {c.page_start}-{c.page_end})\n"
                f"Text:\n{c.text}\n"
            )
        irdai_ctx_text = (
            "\n".join(ctx_blocks)
            if ctx_blocks
            else "(No IRDAI regulatory clauses matched this query.)"
        )
        prompt = (
            "You are ReguLens's friendly Indian insurance guide.\n"
            "Answer the user's question directly in plain everyday English (even if the topic is tax, surrender, riders, motor, term, or family floater).\n"
            "Return valid JSON ONLY (no markdown fences) with keys:\n"
            '  "everyday_explanation": 2-5 simple sentences (or short bullets) in everyday English explaining this insurance topic (never pretend general concepts are IRDAI regulations),\n'
            '  "irdai_rules_summary": summarize ONLY what the provided IRDAI sources say with exact tags [Citation: <chunk_id>] from permitted IDs. If no IRDAI sources are provided or they do not cover this topic, state honestly that no matching official rule was found in the available IRDAI documents.\n'
            f"Permitted Chunk IDs: {permitted_ids}\n\n"
            + irdai_ctx_text
            + f"\nUser Question: {question}\nCategory Hint: {policy_category or 'general'}"
        )
        raw_text, used_model, _err_cat, err = generator.generate_text(
            prompt,
            temperature=0.1,
            use_fallbacks=True,
        )
        if err:
            error_msg = err
        elif raw_text:
            try:
                cleaned_json = re.sub(r"^```json\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE)
                parsed = json.loads(cleaned_json)
                if isinstance(parsed, dict):
                    valid_ids = set(permitted_ids)
                    ev_txt = str(parsed.get("everyday_explanation") or "").strip()
                    ir_txt = str(parsed.get("irdai_rules_summary") or "").strip()
                    if ev_txt:
                        everyday_explanation = ev_txt
                    if ir_txt and evidence_chunks:
                        irdai_summary = _strip_unknown_citations(ir_txt, valid_ids)
                    ai_used = True
                    model_used = used_model
            except Exception as parse_exc:
                logger.debug("General insurance JSON parse fallback: %s", parse_exc)

    citations = _extract_valid_citations_from_text(irdai_summary, evidence_chunks)

    return GeneralInsuranceAnswerResponse(
        question=question,
        topic_detected=topic["topic"],
        everyday_explanation=everyday_explanation,
        irdai_rules_summary=irdai_summary,
        key_points=key_points,
        buying_checklist=buying_checklist,
        example=example_text,
        citations=citations,
        retrieved_chunks=evidence_chunks,
        insufficient_irdai_evidence=insufficient_irdai,
        ai_used=ai_used,
        model_used=model_used,
        warnings=warnings,
        error=error_msg,
        disclaimer=GENERAL_INSURANCE_DISCLAIMER,
    )
