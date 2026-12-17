"""Conversational Insurance AI Assistant supporting multi-turn chat, query rewriting,
step-by-step policy calculations, combined policy + IRDAI comparisons, and off-topic safety.
"""

from collections import OrderedDict
from datetime import datetime, timezone
import json
import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Literal, Optional, Tuple
import uuid

from config import settings
from src.insurance.insurance_rag import (
    InMemoryPolicySession,
    _extract_valid_citations_from_text,
    _map_regulatory_chunk_to_insurance_evidence,
    _strip_unknown_citations,
)
from src.insurance.models import (
    GENERAL_INSURANCE_DISCLAIMER,
    NOT_FOUND_IN_POLICY,
    POLICY_SUITABILITY_DISCLAIMER,
    InsuranceChatResponse,
    InsuranceChatTurn,
    InsuranceCitation,
    InsuranceEvidenceChunk,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# In-memory bounded conversation store
# ---------------------------------------------------------------------------


class InMemoryInsuranceChatStore:
    """Thread-safe bounded LRU + TTL conversation history store for Insurance chat."""

    def __init__(
        self,
        *,
        max_sessions: int = 24,
        ttl_seconds: Optional[int] = None,
        time_fn: Callable[[], float] = time.time,
    ) -> None:
        self.max_sessions = max(4, max_sessions)
        self.ttl_seconds = (
            ttl_seconds
            if ttl_seconds is not None
            else settings.insurance_session_ttl_seconds
        )
        self._time_fn = time_fn
        self._lock = threading.RLock()
        self._conversations: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()

    def _evict_expired_locked(self) -> None:
        now = self._time_fn()
        expired = [
            sid
            for sid, data in self._conversations.items()
            if (now - data["last_accessed"]) > self.ttl_seconds
        ]
        for sid in expired:
            self._conversations.pop(sid, None)

    def get_history(
        self,
        session_id: Optional[str],
        client_history: Optional[List[InsuranceChatTurn]] = None,
    ) -> Tuple[str, List[InsuranceChatTurn]]:
        """Resolve or create a conversation session and return `(session_id, turns)`."""
        sid = (session_id or "").strip() or f"chat_{uuid.uuid4().hex[:12]}"
        with self._lock:
            self._evict_expired_locked()
            entry = self._conversations.get(sid)
            if entry is None:
                turns = list(client_history or [])[-16:]
                now = self._time_fn()
                self._conversations[sid] = {
                    "turns": turns,
                    "last_accessed": now,
                }
            else:
                entry["last_accessed"] = self._time_fn()
                self._conversations.move_to_end(sid)
                turns = list(entry["turns"])
                if not turns and client_history:
                    turns = list(client_history)[-16:]
                    entry["turns"] = list(turns)
            while len(self._conversations) > self.max_sessions:
                self._conversations.popitem(last=False)
            return sid, turns

    def append_turns(
        self,
        session_id: str,
        user_turn: InsuranceChatTurn,
        assistant_turn: InsuranceChatTurn,
    ) -> List[InsuranceChatTurn]:
        """Append the latest user/assistant turn pair and return bounded history."""
        with self._lock:
            self._evict_expired_locked()
            entry = self._conversations.get(session_id)
            if entry is None:
                entry = {"turns": [], "last_accessed": self._time_fn()}
                self._conversations[session_id] = entry
            turns: List[InsuranceChatTurn] = entry["turns"]
            turns.extend([user_turn, assistant_turn])
            if len(turns) > 20:
                turns = turns[-20:]
                entry["turns"] = turns
            entry["last_accessed"] = self._time_fn()
            self._conversations.move_to_end(session_id)
            return list(turns)

    def clear_session(self, session_id: str) -> bool:
        """Delete stored turns for a conversation session."""
        with self._lock:
            self._evict_expired_locked()
            return self._conversations.pop(session_id, None) is not None


# ---------------------------------------------------------------------------
# Intent classification, query rewriting, and step-by-step math helpers
# ---------------------------------------------------------------------------

_INSURANCE_KEYWORDS = (
    "insurance",
    "insurer",
    "insured",
    "policy",
    "policies",
    "policyholder",
    "premium",
    "sum insured",
    "sum assured",
    "cover",
    "coverage",
    "floater",
    "family floater",
    "health plan",
    "mediclaim",
    "term plan",
    "term life",
    "life cover",
    "motor",
    "car insurance",
    "bike insurance",
    "own damage",
    "third party",
    "third-party",
    "idv",
    "hospital",
    "hospitalisation",
    "hospitalization",
    "medical",
    "doctor",
    "surgeon",
    "fees",
    "icu",
    "room",
    "suite",
    "treatment",
    "illness",
    "disease",
    "surgery",
    "operation",
    "diagnostic",
    "discharge",
    "bill",
    "expenses",
    "accident",
    "accidental",
    "injury",
    "payout",
    "claim",
    "cashless",
    "reimbursement",
    "tpa",
    "waiting period",
    "pre-existing",
    "pre existing",
    "ped",
    "exclusion",
    "excluded",
    "deductible",
    "co-pay",
    "copay",
    "co-payment",
    "copayment",
    "sub-limit",
    "sublimit",
    "room rent",
    "proportionate",
    "restoration",
    "restore",
    "no claim bonus",
    "ncb",
    "renewal",
    "renew",
    "grace period",
    "free look",
    "free-look",
    "cancel",
    "cancellation",
    "surrender",
    "maturity",
    "rider",
    "add-on",
    "critical illness",
    "nominee",
    "death benefit",
    "endowment",
    "ulip",
    "annuity",
    "portability",
    "moratorium",
    "ombudsman",
    "irdai",
    "80d",
    "80c",
    "10(10d)",
    "tax",
    "clause",
    "benefit",
    "maternity",
    "daycare",
    "day care",
    "ambulance",
    "top-up",
    "super top-up",
    "health",
    "life",
    "spouse",
    "parents",
    "elderly",
    "family",
    # Expanded Life & Motor
    "whole life",
    "whole-life",
    "money back",
    "money-back",
    "paid-up",
    "lapse",
    "lapsed",
    "zero dep",
    "zero depreciation",
    "bumper to bumper",
    "engine protect",
    "vehicle",
    "car",
    "bike",
    "two-wheeler",
    "two wheeler",
    "road accident",
    "heavy rain",
    "waterlogged",
    # Travel Insurance
    "travel",
    "trip",
    "flight",
    "baggage",
    "luggage",
    "evacuation",
    "abroad",
    "overseas",
    "passport",
    "delay",
    # Home & Property Insurance
    "home",
    "house",
    "property",
    "fire",
    "theft",
    "stolen",
    "burglary",
    "flood",
    "earthquake",
    "cyclone",
    "natural disaster",
    "contents",
    "tenant",
    "renter",
    # Business & Specialty Insurance
    "business",
    "commercial",
    "professional indemnity",
    "public liability",
    "indemnity",
    "liability",
    "cyber",
    "data breach",
    "ransomware",
    "personal accident",
    "crop",
    "fasal",
    "marine",
    "cargo",
    "transit",
    "shopkeeper",
    "group cover",
    # Universal Mechanics, Live Quote Boundaries & Scenarios
    "underwriting",
    "underwriter",
    "actuary",
    "disclose",
    "disclosed",
    "non-disclosure",
    "misstatement",
    "switch",
    "change my insurance",
    "two policies",
    "both policies",
    "multiple policies",
    "quote",
    "price",
    "cost",
    "bima bharosa",
    "igms",
    "reject",
    "rejected",
    "rejection",
    "expire",
    "expired",
    "expiry",
    "underinsured",
    "risk pool",
)

_PURCHASE_GUIDANCE_MARKERS = (
    "planning to buy",
    "plan to buy",
    "want to buy",
    "looking to buy",
    "which insurance",
    "which policy",
    "what insurance",
    "what policy",
    "should we compare",
    "should our family compare",
    "should i compare",
    "options should",
    "compare policy types",
    "compare insurance",
    "what options",
    "choosing insurance",
    "choose insurance",
    "buying insurance",
    "consider buying",
    "protection should i consider",
    "eldery",
    "elderly",
    "parents",
    "starting a business",
    "small business",
)

_OFF_TOPIC_MARKERS = (
    "python",
    "javascript",
    "react",
    "java ",
    "sql query",
    "sort a dictionary",
    "binary search",
    "recipe",
    "biryani",
    "cook ",
    "cooking",
    "cricket",
    "football",
    "world cup",
    "ipl",
    "weather",
    "temperature tomorrow",
    "movie",
    "song lyrics",
    "poem",
    "write a story",
    "capital of ",
    "prime minister of ",
    "president of ",
    "solve x",
    "quadratic",
    "photosynthesis",
    "bitcoin",
    "crypto",
    "stock tip",
    "nifty target",
)

_COMPARISON_MARKERS = (
    "normal",
    "standard",
    "typical",
    "common",
    "usually",
    "generally",
    "average",
    "compared to",
    "compare with",
    "industry",
    "market",
    "irdai",
    "regulator",
    "regulation",
    "rule say",
    "rules say",
    "allowed under irdai",
    "is that good",
    "is this waiting period",
    "fair",
)

_FOLLOWUP_MARKERS = (
    "what if",
    "and if",
    "how about",
    "what about",
    "does the second",
    "second person",
    "third person",
    "another person",
    "remaining",
    "left",
    "that ",
    "this ",
    "it ",
    "they ",
    "them ",
    "those ",
    "same ",
    "earlier",
    "previous",
    "above",
    "explain more",
    "why",
    "example",
    "calculate",
    "how much",
)

_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(crore|crores|cr|lakh|lakhs|lac|lacs|k|thousand)?\b"
    r"|\b([\d,]+(?:\.\d+)?)\s*(crore|crores|lakh|lakhs|lac|lacs)\b",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)


def _has_insurance_terms(text: str) -> bool:
    low = (text or "").lower()
    return any(kw in low for kw in _INSURANCE_KEYWORDS)


def is_unrelated_question(
    message: str,
    history: List[InsuranceChatTurn],
    *,
    policy_session: Optional[InMemoryPolicySession] = None,
) -> bool:
    """Detect non-insurance queries cleanly while respecting uploaded policy terms and multi-turn follow-ups."""
    low = (message or "").strip().lower()
    if not low:
        return True

    # Explicit off-topic topics (coding, cooking, sports, trivia) unless framed with insurance policy context
    if any(marker in low for marker in _OFF_TOPIC_MARKERS) and not any(
        w in low for w in ("insurance", "policy", "irdai", "claim", "premium")
    ):
        return True

    if _has_insurance_terms(low):
        return False

    # If a policy PDF is uploaded, check whether the user's question matches actual wording inside the PDF
    if policy_session is not None and policy_session.search(message, top_k=1):
        return False

    # Follow-up question inside an active insurance conversation or uploaded policy session
    recent_context = " ".join(t.content for t in history[-4:] if t.mode != "unrelated").lower()
    has_ins_history = bool(recent_context and _has_insurance_terms(recent_context))

    if has_ins_history or policy_session is not None:
        if (
            any(m in low for m in _FOLLOWUP_MARKERS)
            or bool(_AMOUNT_RE.search(low))
            or bool(_PERCENT_RE.search(low))
            or len(low.split()) <= 18
        ):
            non_ins_signals = (
                "capital",
                "king",
                "queen",
                "planet",
                "earth",
                "moon",
                "math",
                "code",
                "program",
                "translate",
                "pasta",
                "pizza",
            )
            if any(w in low for w in non_ins_signals):
                return True
            return False

    # Greeting only
    if low in {"hi", "hello", "hey", "good morning", "good evening", "thanks", "thank you"}:
        return False

    return True


def classify_answer_mode(
    message: str,
    history: List[InsuranceChatTurn],
    policy_session: Optional[InMemoryPolicySession],
) -> Literal["general", "guidance", "policy", "combined", "unrelated"]:
    """Determine whether the turn requires general/IRDAI, guidance, uploaded policy, combined, or off-topic response."""
    if is_unrelated_question(message, history, policy_session=policy_session):
        return "unrelated"

    low = (message or "").lower()

    if policy_session is None:
        is_purchase_guidance = any(marker in low for marker in _PURCHASE_GUIDANCE_MARKERS) or (
            any(w in low for w in ("travelling abroad", "traveling abroad", "for our family", "for my family", "for my business"))
            and any(w in low for w in ("insurance", "cover", "protection", "compare", "options", "consider"))
        )
        if is_purchase_guidance:
            return "guidance"
        return "general"
    # Combined if comparing policy conditions with general standards / IRDAI regulations
    if any(marker in low for marker in _COMPARISON_MARKERS):
        return "combined"

    # Regulatory rights questions while a policy is uploaded benefit from BOTH contract + IRDAI
    if any(w in low for w in ("free look", "free-look", "moratorium", "portability", "ombudsman", "grievance")):
        return "combined"

    # Purely conceptual product questions unrelated to the uploaded file when explicitly general
    if any(w in low for w in ("what is a family floater", "what is term insurance", "section 80d")) and "my policy" not in low and "this policy" not in low:
        return "combined"

    return "policy"


def rewrite_standalone_query(
    message: str,
    history: List[InsuranceChatTurn],
    policy_session: Optional[InMemoryPolicySession] = None,
) -> str:
    """Expand ambiguous conversational follow-ups into a standalone retrieval query."""
    cleaned = re.sub(r"\s+", " ", (message or "")).strip()
    if not history:
        return cleaned

    low = cleaned.lower()
    needs_expansion = (
        len(cleaned.split()) <= 12
        or any(marker in low for marker in _FOLLOWUP_MARKERS)
        or not _has_insurance_terms(low)
    )
    if not needs_expansion:
        return cleaned

    # Gather salient insurance terms and recent context from prior non-unrelated user turns
    prior_user_msgs = [
        t.content.strip()
        for t in history[-6:]
        if t.role == "user" and t.mode != "unrelated"
    ]
    if not prior_user_msgs:
        return cleaned

    anchor_parts: List[str] = []
    # Prioritize the most recent substantive insurance topic from prior user questions
    for prev in reversed(prior_user_msgs):
        if _has_insurance_terms(prev) or len(prev.split()) >= 4:
            anchor_parts.append(prev)
            if len(anchor_parts) >= 2:
                break

    if not anchor_parts:
        return cleaned

    anchor = " ".join(reversed(anchor_parts))
    combined = f"{anchor} — follow-up: {cleaned}"
    if policy_session is not None and policy_session.summary.policy_type:
        combined = f"{policy_session.summary.policy_type}: {combined}"
    return combined[:500]


def _parse_rupees(raw_num: str, unit: Optional[str]) -> float:
    val = float(raw_num.replace(",", ""))
    u = (unit or "").strip().lower()
    if u in ("crore", "crores", "cr"):
        return val * 10_000_000.0
    if u in ("lakh", "lakhs", "lac", "lacs"):
        return val * 100_000.0
    if u in ("k", "thousand"):
        return val * 1_000.0
    return val


def _extract_amounts_rupees(text: str) -> List[Tuple[str, float]]:
    out: List[Tuple[str, float]] = []
    for m in _AMOUNT_RE.finditer(text or ""):
        num = m.group(1) or m.group(3)
        unit = m.group(2) or m.group(4)
        if not num:
            continue
        try:
            rupees = _parse_rupees(num, unit)
            if rupees > 0:
                out.append((m.group(0).strip(), rupees))
        except ValueError:
            continue
    return out


def _fmt_inr(amount: float) -> str:
    whole = int(round(amount))
    s = str(abs(whole))
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        formatted = ",".join(reversed(parts)) + "," + last3
    else:
        formatted = s
    prefix = "-₹" if whole < 0 else "₹"
    if amount >= 100_000 and amount % 100_000 == 0:
        lakhs = int(amount // 100_000)
        return f"{prefix}{formatted} ({lakhs} lakh)"
    return f"{prefix}{formatted}"


def compute_policy_math_steps(
    message: str,
    history: List[InsuranceChatTurn],
    policy_session: Optional[InMemoryPolicySession],
) -> List[str]:
    """Compute step-by-step illustrative arithmetic grounded in policy facts and conversation numbers."""
    low = (message or "").lower()
    hist_text = " ".join(t.content for t in history[-6:])
    hist_user_text = " ".join(t.content for t in history[-6:] if t.role == "user")
    combined_low = f"{hist_text} {message}".lower()

    curr_amounts = _extract_amounts_rupees(message)
    hist_amounts = _extract_amounts_rupees(hist_user_text)

    steps: List[str] = []

    # Resolve baseline sum insured from uploaded policy first, then conversation context
    policy_sum_val: Optional[float] = None
    policy_copay_pct: Optional[float] = None
    policy_deductible_val: Optional[float] = None

    if policy_session is not None:
        si_str = policy_session.extracted_facts.get("sum_insured") or ""
        si_parsed = _extract_amounts_rupees(si_str)
        if si_parsed:
            policy_sum_val = si_parsed[0][1]

        cp_str = policy_session.extracted_facts.get("co_payment") or ""
        cp_m = _PERCENT_RE.search(cp_str)
        if cp_m:
            policy_copay_pct = float(cp_m.group(1))

        ded_str = policy_session.extracted_facts.get("deductible") or ""
        ded_parsed = _extract_amounts_rupees(ded_str)
        if ded_parsed:
            policy_deductible_val = ded_parsed[0][1]

    # Resolve co-pay % or deductible from current query if specified explicitly
    pct_match = _PERCENT_RE.search(message)
    explicit_copay_pct = float(pct_match.group(1)) if pct_match and ("co-pay" in low or "copay" in low or "co-payment" in low or "share" in low) else None
    active_copay_pct = explicit_copay_pct if explicit_copay_pct is not None else policy_copay_pct

    # Scenario 1: Remaining coverage / floater usage math
    is_remaining_q = any(
        w in low
        for w in ("remain", "left", "after using", "uses ", "used ", "separate", "second person", "balance cover")
    )
    if is_remaining_q:
        # Determine total cover & used amount
        total_cover = policy_sum_val
        used_amt: Optional[float] = None

        all_vals = [val for _, val in curr_amounts]
        if total_cover is None:
            if len(all_vals) >= 2:
                total_cover = max(all_vals)
                used_amt = min(all_vals)
            else:
                # Check explicit cover in prior user turns (prefer larger value >= used amount)
                hist_vals = [val for _, val in hist_amounts]
                candidates = sorted(set(hist_vals + all_vals), reverse=True)
                if len(candidates) >= 2:
                    total_cover = candidates[0]
                    used_amt = all_vals[0] if all_vals else candidates[-1]
                elif len(candidates) == 1 and all_vals:
                    used_amt = all_vals[0]
        else:
            if all_vals:
                used_amt = all_vals[0]
            elif hist_amounts:
                used_amt = hist_amounts[-1][1]

        if total_cover is not None and used_amt is not None and used_amt <= total_cover:
            rem = total_cover - used_amt
            is_floater = (
                "floater" in combined_low
                or (policy_session is not None and "floater" in " ".join(policy_session.page_texts.values()).lower())
            )
            steps.append(f"Base Sum Insured considered: {_fmt_inr(total_cover)}")
            steps.append(f"Amount utilised in the claim: {_fmt_inr(used_amt)}")
            steps.append(f"Remaining Sum Insured: {_fmt_inr(total_cover)} - {_fmt_inr(used_amt)} = {_fmt_inr(rem)}")
            if is_floater:
                steps.append(
                    "In a family floater policy, all covered members share one pool — other members do NOT get a separate full Sum Insured unless an automatic restoration clause applies to an eligible subsequent claim."
                )
        elif used_amt is not None and total_cover is None:
            steps.append(f"Utilised claim mentioned: {_fmt_inr(used_amt)}")
            steps.append(
                f"Total Sum Insured: {NOT_FOUND_IN_POLICY if policy_session else 'Not specified yet in the conversation'} — exact remaining balance requires your policy's Sum Insured."
            )

    # Scenario 2: Claim payout breakdown with Deductible and/or Co-payment
    is_claim_calc_q = (
        any(w in low for w in ("co-pay", "copay", "co-payment", "deductible", "how much do i pay", "how much will insurer pay", "bill of", "claim of", "out of pocket"))
        and bool(curr_amounts or active_copay_pct is not None or policy_deductible_val is not None)
    )
    if is_claim_calc_q and curr_amounts:
        claim_amt = curr_amounts[0][1]
        deductible_amt = policy_deductible_val or 0.0
        # Check if message states both bill and deductible (e.g., "bill ₹1,00,000 and ₹20,000 deductible")
        if "deductible" in low and len(curr_amounts) >= 2:
            claim_amt = max(curr_amounts[0][1], curr_amounts[1][1])
            deductible_amt = min(curr_amounts[0][1], curr_amounts[1][1])

        steps.append(f"1. Admissible hospitalisation claim considered (example/scenario): {_fmt_inr(claim_amt)}")
        remaining_after_ded = max(0.0, claim_amt - deductible_amt)
        if deductible_amt > 0:
            steps.append(
                f"2. Subtract deductible ({_fmt_inr(deductible_amt)} borne by you): {_fmt_inr(claim_amt)} - {_fmt_inr(deductible_amt)} = {_fmt_inr(remaining_after_ded)}"
            )
        if active_copay_pct is not None and active_copay_pct > 0:
            copay_share = remaining_after_ded * (active_copay_pct / 100.0)
            insurer_share = remaining_after_ded - copay_share
            steps.append(
                f"3. Apply {active_copay_pct:g}% co-payment on {_fmt_inr(remaining_after_ded)}: you pay {_fmt_inr(copay_share)}, and the maximum insurer share before exclusions/sub-limits is {_fmt_inr(insurer_share)}"
            )
            steps.append(f"4. Total estimated out-of-pocket share (deductible + co-pay): {_fmt_inr(deductible_amt + copay_share)}")
        elif deductible_amt > 0:
            steps.append(f"3. Remaining amount considered by insurer (subject to exclusions, room-rent limits, and sub-limits): {_fmt_inr(remaining_after_ded)}")

        if steps:
            steps.append(
                "Important note: Actual claim settlement depends on whether all items are admissible without non-payable consumables, room-rent proportionate deductions, or disease sub-limits."
            )

    return steps


# ---------------------------------------------------------------------------
# Retrieval + Conversational Synthesis
# ---------------------------------------------------------------------------


def _retrieve_policy_context(
    policy_session: InMemoryPolicySession,
    standalone_query: str,
    raw_message: str,
    top_k: int,
) -> List[InsuranceEvidenceChunk]:
    queries = [standalone_query]
    if raw_message.strip() != standalone_query.strip():
        queries.append(raw_message.strip())

    low = standalone_query.lower()
    if any(w in low for w in ("remain", "floater", "sum insured", "restoration", "co-pay", "copay", "deductible", "room rent", "calculate", "pay")):
        queries.append("sum insured floater restoration co-payment deductible room rent limit")
    if any(w in low for w in ("wait", "pre-existing", "ped", "normal", "exclusion", "not covered")):
        queries.append("waiting period pre-existing disease exclusions sub-limit")
    if any(w in low for w in ("claim", "cashless", "reimbursement", "reject", "renew", "cancel", "surrender", "maturity", "free look")):
        queries.append("claim cashless reimbursement renewal grace period free look surrender maturity")

    merged: Dict[str, InsuranceEvidenceChunk] = {}
    for q in queries:
        for ch in policy_session.search(q, top_k=top_k):
            if ch.chunk_id not in merged:
                merged[ch.chunk_id] = ch
            if len(merged) >= max(top_k, 8):
                break
        if len(merged) >= max(top_k, 8):
            break

    return list(merged.values())[: max(top_k, 8)]


def _query_has_policy_support(
    raw_message: str,
    policy_chunks: List[InsuranceEvidenceChunk],
) -> bool:
    """Return True if key distinctive terms from the question actually appear in matched policy text."""
    if not policy_chunks:
        return False
    low = (raw_message or "").lower()
    # Broad evaluative questions or follow-ups are always supported when any chunks retrieved
    if any(w in low for w in ("good", "bad", "disadvantage", "risk", "suitable", "check", "summary", "overview", "does this", "how much")):
        return True
    generic = {
        "does", "this", "that", "what", "which", "where", "when", "with", "from", "have",
        "policy", "plan", "insurance", "cover", "covered", "coverage", "apply", "under",
        "include", "included", "provide", "allow", "allowed", "much", "many", "there",
    }
    words = [w for w in re.findall(r"[a-z]{3,}", low) if w not in generic]
    if not words:
        return True
    combined_chunks = " ".join(c.text.lower() for c in policy_chunks)
    matched = sum(1 for w in words if w in combined_chunks)
    if len(words) >= 3:
        # Avoid false positives when only one generic word like "emergency" appears in an unrelated section
        return matched >= ((len(words) + 1) // 2)
    return matched >= 1


def _dedupe_evidence_chunks(chunks: List[InsuranceEvidenceChunk]) -> List[InsuranceEvidenceChunk]:
    """Remove duplicate or near-identical retrieved passages before prompt construction."""
    deduped: List[InsuranceEvidenceChunk] = []
    seen_ids: set[str] = set()
    seen_sigs: set[str] = set()
    for ch in chunks:
        if not ch.chunk_id or ch.chunk_id in seen_ids:
            continue
        norm_sig = re.sub(r"\s+", " ", (ch.text or "")).strip().lower()[:140]
        if norm_sig and norm_sig in seen_sigs:
            continue
        seen_ids.add(ch.chunk_id)
        if norm_sig:
            seen_sigs.add(norm_sig)
        deduped.append(ch)
    return deduped


def _retrieve_irdai_context(
    retriever: Optional[Any],
    standalone_query: str,
    top_k: int,
    warnings: List[str],
) -> Tuple[List[InsuranceEvidenceChunk], bool]:
    if retriever is None:
        return [], False
    try:
        hits = retriever.retrieve(
            query=f"{standalone_query} IRDAI policyholder insurance",
            top_k=min(max(1, top_k), 5),
            regulator="IRDAI",
            include_withdrawn=False,
        )
        chunks = _dedupe_evidence_chunks(
            [_map_regulatory_chunk_to_insurance_evidence(rc) for rc in (hits or [])]
        )
        return chunks[:4], False
    except Exception as exc:
        logger.warning("IRDAI read-only retrieval failed in chat assistant: %s", exc)
        warnings.append("Official IRDAI regulatory search is temporarily unavailable.")
        return [], True


def _format_history_for_prompt(history: List[InsuranceChatTurn], max_turns: int = 6) -> str:
    recent = [t for t in history[-max_turns:] if t.mode != "unrelated"]
    if not recent:
        return "(No prior turns in this conversation.)"
    lines = []
    for t in recent:
        role_label = "User" if t.role == "user" else "Assistant"
        snippet = re.sub(r"\s+", " ", t.content).strip()[:320]
        lines.append(f"{role_label}: {snippet}")
    return "\n".join(lines)


def _detect_live_quote_request(message: str) -> bool:
    low = (message or "").lower()
    has_price_term = any(
        w in low
        for w in (
            "current premium",
            "exact premium",
            "today's price",
            "exact price",
            "live quote",
            "get a quote",
            "premium quote",
            "cheapest plan",
            "cheapest policy",
            "best insurer right now",
            "how much will hdfc",
            "how much will star",
            "how much will icici",
            "exact cost of ",
            "current rate for",
            "hospital network list",
            "cashless hospital list",
        )
    )
    return has_price_term


def _build_offline_conversational_fallback(
    *,
    message: str,
    answer_mode: Literal["general", "guidance", "policy", "combined", "unrelated"],
    policy_session: Optional[InMemoryPolicySession],
    policy_chunks: List[InsuranceEvidenceChunk],
    irdai_chunks: List[InsuranceEvidenceChunk],
    math_steps: List[str],
    history: List[InsuranceChatTurn],
    policy_category: Optional[str] = None,
) -> Tuple[str, Optional[str], Optional[str], bool]:
    """Produce a helpful conversational Markdown fallback across all insurance domains when Gemini is unavailable."""
    parts: List[str] = []
    policy_summary: Optional[str] = None
    general_summary: Optional[str] = None
    insufficient = False
    low = f"{policy_category or ''} {message}".lower()

    if answer_mode in ("policy", "combined") and policy_session is not None:
        if policy_chunks and _query_has_policy_support(message, policy_chunks):
            snippets = []
            for ch in policy_chunks[:3]:
                clean_snip = re.sub(r"\s+", " ", ch.text).strip()[:220]
                snippets.append(f"- **Page {ch.page_start} ({ch.section_path})**: {clean_snip} [Citation: {ch.chunk_id}]")
            policy_summary = (
                f"From your uploaded policy **{policy_session.summary.policy_name}**:\n\n"
                + "\n".join(snippets)
            )
            parts.append(policy_summary)
        else:
            insufficient = True
            policy_summary = (
                f"{NOT_FOUND_IN_POLICY} I could not find clauses matching `{message}` in "
                f"`{policy_session.summary.filename}`. That detail cannot be confirmed from the uploaded PDF."
            )
            parts.append(policy_summary)

    if math_steps:
        parts.append("**Step-by-step calculation:**\n\n" + "\n".join(f"- {s}" for s in math_steps))

    if answer_mode in ("general", "guidance", "combined"):
        if answer_mode == "general" and _detect_live_quote_request(message):
            parts.append(
                "**Verified Live Pricing / Network Notice:**\n\n"
                "ReguLens does not have access to live insurer pricing, current premium quotes, or real-time hospital network directories, so I cannot state an exact rupee quote or confirm current insurer rates.\n\n"
                "In general practice, insurers set premiums based on age, sum insured, location/city zone, vehicle IDV or property value, claim history (No Claim Bonus), and chosen add-ons or deductibles. Check official insurer quote calculators or policy brochures for live verified rates."
            )

        if answer_mode in ("general", "guidance") and not math_steps:
            fallback_edu = _build_broad_category_or_scenario_guidance(low, history, is_guidance=(answer_mode == "guidance"))
            if fallback_edu:
                parts.append(fallback_edu)

        if irdai_chunks:
            irdai_lines = []
            for ch in irdai_chunks[:3]:
                clean_snip = re.sub(r"\s+", " ", ch.text).strip()[:200]
                irdai_lines.append(f"- **IRDAI PPHI Regulations 2024 (p. {ch.page_start})**: {clean_snip} [Citation: {ch.chunk_id}]")
            general_summary = (
                "**Official IRDAI Regulatory Reference (Separated from General Guidance):**\n\n"
                + "\n".join(irdai_lines)
            )
        else:
            general_summary = (
                "**General Insurance Practice & Unconfirmed Scope:**\n\n"
                "In general Indian insurance practice, waiting periods, deductibles, add-ons, and exclusions vary by insurer and plan tier. "
                + ("No matching IRDAI circular passage specifically confirms exact product-level terms." if answer_mode == "combined" else "")
            ).strip()

        if answer_mode == "combined":
            parts.append(general_summary)
        elif answer_mode == "guidance" and irdai_chunks:
            parts.append(general_summary)
        elif answer_mode == "general" and irdai_chunks and any(w in low for w in ("irdai", "rule", "regulation", "ombudsman", "free look", "grievance", "claim")):
            parts.append(general_summary)

    if not parts:
        insufficient = True
        parts.append(
            "I could not find enough evidence in the available documents to answer that specifically."
        )

    return "\n\n".join(parts).strip(), policy_summary, general_summary, insufficient


def _build_broad_category_or_scenario_guidance(
    low: str,
    history: List[InsuranceChatTurn],
    *,
    is_guidance: bool = False,
) -> str:
    """Domain-aware educational/guidance helper strictly for offline fallback when Gemini is unavailable."""
    hist_ctx = " ".join(t.content.lower() for t in history[-4:])
    merged = f"{hist_ctx} {low}"

    # Specific real-life scenarios & cross-cutting concepts first
    if any(w in low for w in ("two health", "two insurance", "two policies", "multiple policies", "use both")):
        return (
            "Yes, you can hold and claim under **two insurance policies** (for example, an employer group plan and a personal health policy), though total reimbursement cannot exceed your actual admissible hospital bill.\n\n"
            "- **How coordination works:** If one policy hits its Sum Insured, co-pay, or sub-limit, you can submit certified copies of bills and the settlement letter from the first insurer to claim the remaining eligible balance from the second insurer.\n"
            "- **Cashless vs Reimbursement:** Typically, one insurer processes cashless directly with the hospital while the balance goes through reimbursement with the second insurer.\n"
            "- **Important caveat:** Tell both insurers about your existing cover during claims or proposal disclosures."
        )
    if any(w in low for w in ("make money", "profit", "calculate premium", "how do insurance", "premiums increase")):
        return (
            "Insurance companies combine **risk pooling** (collecting premiums from many policyholders so only the fraction facing losses receives payouts) with **investment income** earned on collected reserves before claims come due.\n\n"
            "- **How premiums are priced:** Underwriters consider age, sum insured, health or asset history, location, claim frequency, inflation in repair/medical costs, and deductibles or co-pays.\n"
            "- **Why premiums rise:** Medical inflation, entering a higher age band, recent claims, or added riders commonly increase renewal premiums."
        )
    if any(w in low for w in ("forget to pay", "missed premium", "afford my premium", "lost my job", "lapse", "lapsed", "expires", "expired")):
        return (
            "If you miss a premium due date or policy expiry, most insurers provide a short **grace period** (usually 15–30 days depending on policy type) to pay before benefits lapse — though claims during an unpaid gap are often affected.\n\n"
            "- **What to check when money is tight:** Look at grace-period deadlines, whether a life savings policy can become **paid-up**, or whether you can lower cover/add a deductible at renewal instead of cancelling completely.\n"
            "- **Risk of full lapse:** Letting a health policy lapse beyond the grace period can wipe out accumulated waiting-period credits and No Claim Bonus."
        )
    if any(w in low for w in ("reject", "rejected", "rejection", "non-disclosure", "not disclosed", "misstatement")):
        return (
            "Claims are most commonly rejected due to **non-disclosure of material facts** (like an existing illness or habit omitted on the proposal form), waiting periods, permanent exclusions, expired policies, or late intimation.\n\n"
            "- **If your claim was rejected:** Request the exact written rejection reason and clause citation, gather hospital/supporting records, submit a formal review to the insurer's Grievance Redressal Officer (GRO), and escalate to the **Insurance Ombudsman** or **IRDAI Bima Bharosa** if unresolved."
        )
    if any(w in low for w in ("change my insurance", "switch", "portability", "port ")):
        return (
            "Yes, you can switch insurers — especially in **health** (through **portability**, typically requested 45–60 days before renewal so your accrued waiting-period credits carry over) and **motor** (carrying over your **No Claim Bonus**).\n\n"
            "- Check proposal disclosures carefully because insurers still underwrite fresh additions or higher sum insured."
        )
    if any(w in merged for w in ("travel", "flight", "baggage", "abroad", "overseas", "evacuation", "trip")):
        return (
            "**Travel insurance** protects against unexpected medical and trip emergencies during domestic or international journeys.\n\n"
            "- **Common coverage areas:** Emergency overseas hospitalisation and medical evacuation, lost or delayed check-in baggage/passport, flight delays, and trip cancellation or interruption.\n"
            "- **What to check before buying:** Check destination medical caps (especially for countries with high hospital costs), adventure sports or pre-existing disease exclusions, and claim deductibles per incident."
        )
    if any(w in merged for w in ("home", "house", "property", "fire", "flood", "earthquake", "cyclone", "burglary", "contents")):
        return (
            "**Home and property insurance** protects the physical structure of a house (**building cover**) and/or belongings inside (**contents cover**) against specified perils such as fire, lightning, storm/flood, earthquake, and burglary or theft.\n\n"
            "- **Tenants vs Owners:** Tenants typically insure household contents and liability even without owning the building.\n"
            "- **Check before buying:** Confirm whether jewellery, electronics, or water damage are covered under standard perils or need add-ons, and check whether payouts follow reinstatement value or depreciated value."
        )
    if any(w in merged for w in ("business", "commercial", "cyber", "professional indemnity", "public liability", "crop", "marine", "personal accident")):
        return (
            "**Business and specialty insurance** protects companies and professionals from operational, legal, and asset losses that personal policies exclude.\n\n"
            "- **Common types:** Commercial property (fire/theft on stock & offices), **Public Liability** (injury/property damage to visitors), **Professional Indemnity** (errors or negligence claims against consultants/doctors), **Cyber Insurance** (data breaches, ransomware, legal response), **Marine/Cargo** (goods in transit), **Crop** (yield/weather loss), and **Personal Accident** (accidental death or disability).\n"
            "- **What to compare:** Policy limits per occurrence vs aggregate, retroactive dates, and cyber/legal defence cost coverage."
        )
    if any(w in merged for w in ("motor", "car", "bike", "vehicle", "third-party", "third party", "comprehensive", "own damage", "zero dep", "ncb", "heavy rain", "road accident")):
        if "road accident" in low:
            return (
                "After a road accident: **(1)** prioritise medical help and safety, **(2)** notify local police/take an FIR where third-party injury or major damage occurred, **(3)** photograph vehicle damage/spot, **(4)** inform your insurer promptly and use a network garage before unauthorised repairs.\n\n"
                "- **Check your policy:** Third-party cover handles injury/damage to other people, while Own-Damage / Comprehensive covers repairs to your own vehicle (subject to IDV, depreciation, consumables, and deductible)."
            )
        if "heavy rain" in low or "flood" in low:
            return (
                "If your car was damaged in heavy rain or waterlogging, inspect **Comprehensive / Own-Damage coverage** carefully:\n\n"
                "- **Hydrostatic lock & Engine Protect:** Standard comprehensive policies often exclude engine damage caused by trying to restart a flooded car unless you bought an **Engine Protect** add-on.\n"
                "- **Zero Depreciation & Consumables:** Check whether plastic/rubber/oil replacements attract standard depreciation.\n"
                "- Avoid cranking the engine in standing water and inform the insurer immediately with location photos."
            )
        return (
            "**Motor insurance** covers vehicles under two main structures in India:\n\n"
            "- **Third-Party Liability (mandatory by law):** Covers injury, death, or property damage caused to other people — it does *not* pay to repair your own vehicle.\n"
            "- **Comprehensive (Third-Party + Own Damage):** Covers third-party liability *plus* damage to or **theft** of your own vehicle, natural disasters, and fire, up to the Insured Declared Value (IDV).\n"
            "- **Key features to compare:** Zero Depreciation add-on (avoids part-wise depreciation cuts), Engine Protect, Roadside Assistance, deductibles, and No Claim Bonus (NCB)."
        )
    if is_guidance or any(w in low for w in ("elderly", "parents", "family", "options", "compare", "three members", "wife", "child")):
        if any(w in low for w in ("elderly", "senior", "parents", "mother", "father")) and "child" not in low:
            return (
                "**Family & Senior Health Coverage Comparison (General Guidance):**\n\n"
                "When insuring elderly parents, compare **individual / senior-citizen plans** separately from younger family members so older age bands do not raise the entire family's premium or exhaust one shared pool:\n\n"
                "- **Separate Senior Policy vs Family Floater:** Separate plans keep your parents' coverage dedicated to their needs while preserving a separate pool for younger earners.\n"
                "- **Important checks:** Pre-existing disease (PED) waiting periods (commonly 24–36 months), mandatory co-payments, room-rent sub-limits, disease caps, and nearby cashless hospitals.\n"
                "- **Unverified without product wording:** Exact premiums, insurer discounts, and hospital network lists vary by insurer and cannot be confirmed without official product schedules."
            )
        return (
            "**Health Insurance Options for a Multi-Member Family (General Guidance):**\n\n"
            "For a family such as a couple and child (three members), you typically compare three practical structures:\n\n"
            "- **1. Family Floater Health Insurance:** All members share one single Sum Insured pool under one premium. It is usually more cost-effective for young families, though **example:** if your floater cover is ₹10,00,000 and one member uses ₹7,00,000, the remaining ₹3,00,000 applies to the other members unless an eligible restoration benefit triggers.\n"
            "- **2. Individual Health Policies:** Each member gets a separate dedicated Sum Insured, costing slightly more overall but ensuring one large claim does not reduce another person's cover.\n"
            "- **3. Base Floater + Super Top-Up:** Combines a moderate base policy (e.g., ₹5,00,000) with a higher-deductible super top-up to add large hospital protection at lower incremental cost.\n\n"
            "**What to inspect before choosing:**\n"
            "- Check how the **eldest member's age** sets the floater premium, initial & pre-existing disease waiting periods, room-rent limits, co-payments, cashless hospitals near home, and maternity/child coverage rules.\n"
            "- **Not verified here:** Live premiums, insurer-specific brochures, and hospital network lists cannot be verified without official insurer quote documents."
        )

    from src.insurance.insurance_rag import _match_general_topic
    topic = _match_general_topic(low, None)
    return topic["everyday_explanation"]


def handle_conversational_insurance_turn(
    *,
    message: str,
    session_id: Optional[str] = None,
    policy_id: Optional[str] = None,
    policy_category: Optional[str] = None,
    user_needs: Optional[str] = None,
    client_history: Optional[List[InsuranceChatTurn]] = None,
    top_k: int = 6,
    policy_store: Optional[Any] = None,
    chat_store: Optional[InMemoryInsuranceChatStore] = None,
    retriever: Optional[Any] = None,
    generator: Optional[Any] = None,
) -> InsuranceChatResponse:
    """Process one conversational Insurance AI turn with memory, RAG, calculations, and guardrails."""
    raw_message = (message or "").strip()
    store = chat_store or InMemoryInsuranceChatStore()
    resolved_sid, history = store.get_history(session_id, client_history)

    policy_session: Optional[InMemoryPolicySession] = None
    if policy_id and policy_store is not None:
        policy_session = policy_store.get_session(policy_id)

    answer_mode = classify_answer_mode(raw_message, history, policy_session)
    standalone_query = rewrite_standalone_query(raw_message, history, policy_session)
    now_iso = datetime.now(timezone.utc).isoformat()
    warnings: List[str] = []

    # 1. Polite off-topic guardrail
    if answer_mode == "unrelated":
        unrelated_reply = (
            "I am ReguLens's Insurance Assistant, designed specifically to help with insurance "
            "concepts (such as health, life, term, motor, premiums, claims, waiting periods, "
            "deductibles, tax rules, and policy clauses), official IRDAI policyholder protections, "
            "and any insurance policy PDF you upload.\n\n"
            "If you have a question about an insurance rule, calculation, or policy wording, "
            "feel free to ask here!"
        )
        updated_hist = store.append_turns(
            resolved_sid,
            InsuranceChatTurn(role="user", content=raw_message, mode="unrelated", timestamp=now_iso),
            InsuranceChatTurn(role="assistant", content=unrelated_reply, mode="unrelated", timestamp=now_iso),
        )
        return InsuranceChatResponse(
            session_id=resolved_sid,
            policy_id=policy_session.policy_id if policy_session else None,
            policy_name=policy_session.summary.policy_name if policy_session else None,
            message=raw_message,
            standalone_query=raw_message,
            answer_mode="unrelated",
            answer_markdown=unrelated_reply,
            citations=[],
            retrieved_chunks=[],
            history=updated_hist,
            turn_count=len(updated_hist) // 2,
            insufficient_evidence=False,
            ai_used=False,
            warnings=[],
            disclaimer=GENERAL_INSURANCE_DISCLAIMER,
        )

    # 2. Retrieve evidence according to mode (deduplicated & capped to control prompt size)
    policy_chunks: List[InsuranceEvidenceChunk] = []
    irdai_chunks: List[InsuranceEvidenceChunk] = []
    retrieval_failed = False

    if policy_session is not None and answer_mode in ("policy", "combined"):
        warnings.extend(policy_session.summary.extraction_warnings)
        policy_chunks = _dedupe_evidence_chunks(
            _retrieve_policy_context(policy_session, standalone_query, raw_message, top_k=min(top_k, 5))
        )[:5]

    if answer_mode in ("general", "guidance", "combined"):
        irdai_chunks, retrieval_failed = _retrieve_irdai_context(
            retriever, standalone_query, top_k=min(top_k, 4), warnings=warnings
        )

    all_chunks = policy_chunks + irdai_chunks
    math_steps = compute_policy_math_steps(raw_message, history, policy_session)

    policy_summary_text: Optional[str] = None
    general_irdai_text: Optional[str] = None
    answer_markdown = ""
    ai_used = False
    model_used: Optional[str] = None
    error_msg: Optional[str] = None
    error_category: Optional[str] = "retrieval_error" if retrieval_failed else None
    insufficient_evidence = False

    # 3. Synthesize genuine conversational response via Gemini
    can_try_llm = (
        generator is not None
        and getattr(generator, "has_key", False)
        and getattr(generator, "client", None) is not None
        and hasattr(generator, "generate_text")
    )

    if can_try_llm:
        permitted_ids = [c.chunk_id for c in all_chunks]
        policy_ctx = "\n".join(
            f"[{c.chunk_id} | Uploaded Policy Page {c.page_start} | {c.section_path}]\n{c.text[:650]}\n"
            for c in policy_chunks
        ) or "(No uploaded policy clauses matched or no policy uploaded.)"

        irdai_ctx = "\n".join(
            f"[{c.chunk_id} | IRDAI PPHI Regulations 2024 Page {c.page_start} | {c.section_path}]\n{c.text[:600]}\n"
            for c in irdai_chunks
        ) or "(No matching IRDAI regulatory chunks retrieved.)"

        facts_line = (
            json.dumps(policy_session.extracted_facts, ensure_ascii=False)
            if policy_session is not None
            else "{}"
        )
        math_block = "\n".join(f"- {s}" for s in math_steps) if math_steps else "(None computed deterministically.)"
        quote_guard = (
            "LIVE PRICING / NETWORK GUARD: User asked for current prices, live quotes, or hospital network lists. "
            "ReguLens has NO access to live insurer tariffs, current rupee quotes, or real-time hospital directories. "
            "State clearly that verified current prices/networks are unavailable without fabricating any rupee figure, "
            "and explain the factors that drive cost.\n\n"
            if _detect_live_quote_request(raw_message)
            else ""
        )

        system_instruction = (
            "You are ReguLens's knowledgeable, conversational Indian Insurance AI Assistant (like ChatGPT specialised in insurance).\n"
            "You help users across ALL areas of insurance: health, life (term/endowment/ULIP), motor, travel, home/property, and business/commercial/cyber/liability/crop/marine insurance, plus real-life accident/claim/renewal scenarios.\n"
            "Write naturally in clear everyday English: short paragraphs, bullet points for multiple items, practical examples, and step-by-step math when helpful. Do NOT force rigid template headings.\n"
            "THREE CONVERSATIONAL MODES:\n"
            "- 'general': Answer open-ended educational questions and real-life scenarios accurately using sound insurance knowledge, and cite retrieved IRDAI excerpts with [Citation: <chunk_id>] when discussing India-specific regulatory protections.\n"
            "- 'guidance': Understand the user's individual, family, travel, or business situation; compare suitable policy types, advantages, disadvantages, cost drivers, exclusions/limitations, and smart questions for insurers. Never fabricate live rupee quotes or crown one product 'the best'.\n"
            "- 'policy' or 'combined': Ground every contract-specific claim strictly in Uploaded Policy Excerpts or Verified Key Facts (say 'Not found in the uploaded policy.' if missing). For 'combined', separate: (1) what the uploaded policy states, (2) general insurance practice, (3) official IRDAI rules, and (4) what cannot be confirmed.\n"
            "ACCURACY & HONESTY:\n"
            "1. NEVER invent live premiums, insurer-specific quotes, exact product tariffs, or cashless hospital lists—clearly state you cannot verify live insurer pricing or network lists and explain what factors affect cost.\n"
            "2. NEVER fabricate citations, page numbers, regulations, or claim outcomes.\n"
            "3. Remember conversation history seamlessly for follow-up pronouns ('it', 'that', 'comprehensive', etc.).\n"
            "4. Only cite [Citation: <chunk_id>] from the Permitted Citation IDs list when the excerpt genuinely supports the sentence.\n"
            "5. Ask a brief clarifying question only when essential details are missing."
        )

        prompt = (
            f"Conversation Mode: {answer_mode}\n"
            f"Category Hint: {policy_category or 'general'}\n"
            f"User Stated Needs: {user_needs or 'Not specified'}\n"
            f"Uploaded Policy Metadata: {(policy_session.summary.policy_name + ' (' + policy_session.summary.policy_type + ')') if policy_session else 'None uploaded'}\n"
            f"Verified Policy Key Facts: {facts_line}\n\n"
            f"Conversation History:\n{_format_history_for_prompt(history)}\n\n"
            f"Current User Message: {raw_message}\n"
            f"Standalone Search Interpretation: {standalone_query}\n\n"
            f"Deterministic Calculation Notes (verify assumptions carefully):\n{math_block}\n\n"
            f"{quote_guard}"
            f"--- UPLOADED POLICY EXCERPTS ---\n{policy_ctx}\n\n"
            f"--- OFFICIAL IRDAI REGULATORY EXCERPTS ---\n{irdai_ctx}\n\n"
            f"Permitted Citation IDs (ONLY cite IDs from this exact list using [Citation: <chunk_id>]): {permitted_ids}\n\n"
            + (
                'Because mode is "combined", return valid JSON ONLY (no markdown fences) with keys:\n'
                '  "answer_markdown": conversational synthesis explaining how the policy compares with general practice/IRDAI rules (citing exact [Citation: <chunk_id>] tags),\n'
                '  "policy_findings_summary": short summary of what the uploaded policy actually states (or clearly note missing),\n'
                '  "general_or_irdai_summary": short summary of general insurance practice and/or official IRDAI rules.\n'
                if answer_mode == "combined"
                else "Write a natural, direct, easy-to-read Markdown response answering the user's message while respecting conversation context and citing [Citation: <chunk_id>] inline where supported."
            )
        )

        raw_txt, used_model, gen_err_cat, err = generator.generate_text(
            prompt,
            system_instruction=system_instruction,
            temperature=0.1,
            use_fallbacks=True,
        )
        if err:
            error_msg = err
            if gen_err_cat in (
                "quota_exhausted",
                "timeout",
                "service_unavailable",
                "configuration",
                "unknown",
            ):
                error_category = gen_err_cat
            else:
                error_category = "unknown"
        elif raw_txt:
            error_category = None
            valid_ids = set(permitted_ids)
            if answer_mode == "combined":
                try:
                    cleaned_json = re.sub(
                        r"^```json\s*|\s*```$",
                        "",
                        raw_txt.strip(),
                        flags=re.IGNORECASE,
                    )
                    parsed = json.loads(cleaned_json)
                    if isinstance(parsed, dict) and parsed.get("answer_markdown"):
                        answer_markdown = _strip_unknown_citations(
                            str(parsed["answer_markdown"]), valid_ids
                        )
                        if parsed.get("policy_findings_summary"):
                            policy_summary_text = _strip_unknown_citations(
                                str(parsed["policy_findings_summary"]), valid_ids
                            )
                        if parsed.get("general_or_irdai_summary"):
                            general_irdai_text = _strip_unknown_citations(
                                str(parsed["general_or_irdai_summary"]), valid_ids
                            )
                        ai_used = True
                        model_used = used_model
                except Exception:
                    answer_markdown = _strip_unknown_citations(raw_txt, valid_ids)
                    ai_used = True
                    model_used = used_model
            else:
                answer_markdown = _strip_unknown_citations(raw_txt, valid_ids)
                ai_used = True
                model_used = used_model

    # 4. Deterministic fallback if Gemini was unconfigured, failed, or in quota cooldown
    if not answer_markdown:
        (
            answer_markdown,
            fallback_pol,
            fallback_gen,
            insufficient_evidence,
        ) = _build_offline_conversational_fallback(
            message=raw_message,
            answer_mode=answer_mode,
            policy_session=policy_session,
            policy_chunks=policy_chunks,
            irdai_chunks=irdai_chunks,
            math_steps=math_steps,
            history=history,
            policy_category=policy_category,
        )
        policy_summary_text = policy_summary_text or fallback_pol
        general_irdai_text = general_irdai_text or fallback_gen

    citations = _extract_valid_citations_from_text(
        f"{answer_markdown}\n{policy_summary_text or ''}\n{general_irdai_text or ''}",
        all_chunks,
    )

    updated_history = store.append_turns(
        resolved_sid,
        InsuranceChatTurn(role="user", content=raw_message, mode=answer_mode, timestamp=now_iso),
        InsuranceChatTurn(role="assistant", content=answer_markdown, mode=answer_mode, timestamp=now_iso),
    )

    if ai_used:
        response_status = "gemini_success"
        error_msg = None
        error_category = None
    elif insufficient_evidence:
        response_status = "insufficient_evidence"
    elif answer_markdown:
        response_status = "fallback_used"
    elif error_category == "timeout":
        response_status = "gemini_timeout"
    elif error_category == "quota_exhausted":
        response_status = "quota_exhausted"
    elif error_category == "service_unavailable":
        response_status = "service_unavailable"
    elif error_category == "retrieval_error":
        response_status = "retrieval_error"
    else:
        response_status = "error"

    return InsuranceChatResponse(
        session_id=resolved_sid,
        policy_id=policy_session.policy_id if policy_session else None,
        policy_name=policy_session.summary.policy_name if policy_session else None,
        message=raw_message,
        standalone_query=standalone_query,
        answer_mode=answer_mode,
        answer_markdown=answer_markdown,
        policy_findings_summary=policy_summary_text,
        general_or_irdai_summary=general_irdai_text,
        calculation_steps=math_steps,
        citations=citations,
        retrieved_chunks=all_chunks,
        history=updated_history,
        turn_count=len(updated_history) // 2,
        insufficient_evidence=insufficient_evidence,
        ai_used=ai_used,
        response_status=response_status,  # type: ignore[arg-type]
        error_category=error_category,  # type: ignore[arg-type]
        model_used=model_used,
        warnings=list(dict.fromkeys(warnings)),
        error=error_msg,
        disclaimer=(
            POLICY_SUITABILITY_DISCLAIMER
            if policy_session is not None
            else GENERAL_INSURANCE_DISCLAIMER
        ),
    )
