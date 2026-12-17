"""Query enhancement, lifecycle filtering, and dual answer-mode helpers for Regulatory Intelligence.

Provides:
- Synonym, Indian regulatory abbreviation, and common spelling-typo expansion for retrieval.
- Follow-up query rewriting when prior conversation turns are supplied.
- Lifecycle filtering & active-first ranking (active > proposed > historical/withdrawn/superseded).
- Strict answer-mode routing between General Financial Education and Official Regulatory Interpretation.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from config import DocumentStatus
from src.retrieval.hybrid_retriever import RetrievedChunk

logger = logging.getLogger(__name__)

# Common typo normalization (lowercased whole-word replacements)
_COMMON_TYPOS: Dict[str, str] = {
    "kyk": "kyc",
    "regualtion": "regulation",
    "regualtions": "regulations",
    "regualtory": "regulatory",
    "policyhodler": "policyholder",
    "policyhodlers": "policyholders",
    "disclosur": "disclosure",
    "disclosurs": "disclosures",
    "complience": "compliance",
    "benificial": "beneficial",
    "benificiary": "beneficiary",
    "insurace": "insurance",
    "identifcation": "identification",
    "verifcation": "verification",
    "withdrwan": "withdrawn",
    "securties": "securities",
    "committe": "committee",
    "independant": "independent",
    "grievence": "grievance",
    "omubdsman": "ombudsman",
    "omubsman": "ombudsman",
}

# Indian regulatory domain abbreviations & everyday synonyms for query expansion
_EXPANSION_TERMS: Dict[str, List[str]] = {
    "kyc": ["Know Your Customer", "customer due diligence", "CDD", "identity verification"],
    "cdd": ["customer due diligence", "KYC", "customer identification"],
    "ovd": ["Officially Valid Document", "Aadhaar", "passport", "driving licence", "voter ID"],
    "v-cip": ["Video based Customer Identification Process", "video KYC"],
    "vcip": ["Video based Customer Identification Process", "video KYC"],
    "pep": ["Politically Exposed Persons", "enhanced due diligence"],
    "str": ["Suspicious Transaction Report", "FIU-IND", "money laundering"],
    "ctr": ["Cash Transaction Report", "FIU-IND"],
    "lodr": ["Listing Obligations and Disclosure Requirements", "listed entity", "SEBI"],
    "rpt": ["related party transaction", "audit committee"],
    "kmp": ["Key Managerial Personnel", "senior management"],
    "upsi": ["Unpublished Price Sensitive Information", "insider trading", "PIT"],
    "pphi": ["Protection of Policyholders Interests", "IRDAI", "policyholder grievance"],
    "nbfc": ["Non-Banking Financial Company"],
    "fpi": ["Foreign Portfolio Investor"],
    "crr": ["Cash Reserve Ratio", "reserve requirement"],
    "slr": ["Statutory Liquidity Ratio", "liquid assets"],
    "npa": ["Non-Performing Asset", "overdue loan"],
    "ipo": ["Initial Public Offering", "public issue", "equity shares"],
    "nav": ["Net Asset Value", "mutual fund"],
    "amc": ["Asset Management Company", "mutual fund"],
    "id": ["identity proof", "identification", "Officially Valid Document"],
    "freeze": ["debit freeze", "restriction on account", "non-compliant KYC"],
    "frozen": ["debit freeze", "restriction on account", "re-KYC"],
    "complaint": ["grievance", "redressal", "ombudsman"],
    "complaints": ["grievances", "redressal", "ombudsman"],
    "claim": ["settlement", "policyholder payout", "insurance claim"],
    "free look": ["free-look period", "policy cancellation", "cooling off"],
    "surrender": ["surrender value", "early policy termination"],
    "nominee": ["nomination", "beneficiary"],
    "board": ["Board of Directors", "independent director", "audit committee"],
    "penalty": ["enforcement", "fine", "non-compliance", "action"],
    "fine": ["penalty", "non-compliance"],
}

# Pure conceptual educational queries (never triggered for compliance/filing/rules questions)
_EDUCATIONAL_PATTERNS: Tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^\s*(?:what\s+is|what\s+are|explain|define|meaning\s+of|how\s+does)\s+"
        r"(?:an?\s+|the\s+)?"
        r"(?:ipo|initial\s+public\s+offering|mutual\s+fund|mutual\s+funds|nav|net\s+asset\s+value|"
        r"crr|cash\s+reserve\s+ratio|slr|statutory\s+liquidity\s+ratio|repo\s+rate|reverse\s+repo|"
        r"equity\s+share|bond|debenture|npa|non[-\s]performing\s+asset|"
        r"insurance\s+underwriting|underwriting|deductible|co[-\s]?pay|sum\s+insured|"
        r"kyc\s+in\s+general|financial\s+inclusion|demat\s+account|sip|systematic\s+investment\s+plan|"
        r"sebi|rbi|irdai|credit\s+score|cibil|fixed\s+deposit|inflation)\b",
        re.IGNORECASE,
    ),
)

_REGULATORY_BINDING_KEYWORDS: Tuple[str, ...] = (
    "under ",
    "circular",
    "master direction",
    "regulation",
    "section ",
    "clause ",
    "rule ",
    "rules ",
    "gst",
    "tax rate",
    "insider trading",
    "penalties",
    "penalty",
    "mandatory",
    "deadline",
    "threshold",
    "required",
    "requirement",
    "requirements",
    "within how many days",
    "how many days",
    "compliance",
    "filing",
    "disclosure",
    "disclosures",
    "rbi",
    "sebi",
    "irdai",
    "lodr",
    "pphi",
    "withdrawn",
    "2016",
    "2024",
    "2025",
    "2026",
    "uploaded",
    "this document",
    "this pdf",
)

# Concise verified conceptual guides used when Gemini is unavailable or for instant offline consistency
_CONCEPTUAL_GUIDES: Dict[str, str] = {
    "ipo": (
        "An Initial Public Offering (IPO) is the process where a private company offers its shares to the public "
        "for the first time and lists them on a stock exchange (such as NSE or BSE) to raise capital.\n\n"
        "### Key points\n"
        "- **Why companies do it:** To raise money for business expansion, repay debt, or allow early investors to sell shares.\n"
        "- **Prospectus (DRHP/RHP):** Companies disclose their business model, financial performance, and risks before opening the issue.\n"
        "- **Regulator role:** In India, public issues and listing requirements are overseen by SEBI."
    ),
    "mutual fund": (
        "A mutual fund pools money from many investors and invests it across assets such as stocks, bonds, "
        "or money-market instruments, managed by professional fund managers.\n\n"
        "### Key points\n"
        "- **Units and NAV:** Each investor holds fund units whose daily price per unit is the Net Asset Value (NAV).\n"
        "- **Diversification:** Spreading money across multiple securities reduces single-company risk compared to buying one stock.\n"
        "- **Risk:** Mutual fund returns are linked to market performance and are not guaranteed."
    ),
    "crr": (
        "Cash Reserve Ratio (CRR) is the percentage of a bank's total deposits that it must keep as liquid cash balances "
        "with the Reserve Bank of India (RBI).\n\n"
        "### Key points\n"
        "- **Purpose:** Ensures banks maintain minimum liquidity and helps the RBI manage money supply and inflation.\n"
        "- **No interest earned:** Banks generally do not earn interest on the cash parked under CRR.\n"
        "- **Difference from SLR:** CRR is held as cash with the RBI, while Statutory Liquidity Ratio (SLR) is held by the bank in gold or approved government securities."
    ),
    "slr": (
        "Statutory Liquidity Ratio (SLR) is the minimum percentage of deposits that a commercial bank in India "
        "must maintain in safe liquid assets—such as cash, gold, or approved government securities—before lending.\n\n"
        "### Key points\n"
        "- **Safety buffer:** Protects depositors by ensuring banks hold easily marketable assets.\n"
        "- **Difference from CRR:** SLR assets stay with the bank (often earning interest on government bonds), whereas CRR is parked as cash with the RBI."
    ),
    "nav": (
        "Net Asset Value (NAV) is the per-unit market value of a mutual fund scheme on a given business day.\n\n"
        "### Key points\n"
        "- **Formula:** (Total market value of scheme investments + accrued income - liabilities and expenses) / Total number of units.\n"
        "- **How investors use it:** You buy or redeem mutual fund units at the applicable daily NAV."
    ),
    "repo rate": (
        "The repo rate is the interest rate at which the Reserve Bank of India (RBI) lends short-term funds to commercial banks "
        "against government securities.\n\n"
        "### Key points\n"
        "- **Monetary policy tool:** Raising the repo rate makes borrowing costlier to curb inflation; lowering it supports credit growth.\n"
        "- **Impact on borrowers:** Changes in the repo rate often influence home, auto, and business loan interest rates."
    ),
    "npa": (
        "A Non-Performing Asset (NPA) is a bank loan or advance where the borrower has stopped paying interest or principal "
        "for a specified overdue period (typically more than 90 days in India).\n\n"
        "### Key points\n"
        "- **Why it matters:** High NPAs reduce bank profitability because banks must set aside capital provisions for potential losses.\n"
        "- **Categories:** Overdue loans are classified into Sub-standard, Doubtful, and Loss assets based on how long they remain unpaid."
    ),
    "underwriting": (
        "Insurance underwriting is the process an insurer uses to evaluate the risk of insuring a person or asset, "
        "decide whether to issue the policy, and set the premium and terms.\n\n"
        "### Key points\n"
        "- **Risk assessment:** Insurers look at age, health history, occupation, asset value, and claim history.\n"
        "- **Outcome:** The insurer may accept the risk at standard rates, charge a higher premium, add waiting periods/exclusions, or decline coverage."
    ),
    "demat": (
        "A Demat (Dematerialised) account holds financial securities such as shares, bonds, and ETFs in electronic form "
        "instead of physical paper certificates.\n\n"
        "### Key points\n"
        "- **Depositories in India:** Securities are held through NSDL or CDSL via registered depository participants (brokers/banks).\n"
        "- **Benefits:** Eliminates loss or forgery of paper share certificates and makes buying and selling fast."
    ),
    "sip": (
        "A Systematic Investment Plan (SIP) lets investors put a fixed amount into a mutual fund at regular intervals "
        "(such as monthly or quarterly) instead of investing a lump sum.\n\n"
        "### Key points\n"
        "- **Rupee-cost averaging:** You automatically buy more units when prices are low and fewer when prices are high.\n"
        "- **Discipline:** Encourages steady long-term saving, though returns still depend on market performance."
    ),
}


def normalize_typos(text: str) -> Tuple[str, List[str]]:
    """Correct common regulatory spelling mistakes while preserving case structure where needed."""
    corrections: List[str] = []

    def _replace(match: re.Match[str]) -> str:
        word = match.group(0)
        lower = word.lower()
        fixed = _COMMON_TYPOS.get(lower)
        if fixed and fixed != lower:
            corrections.append(f"{word}->{fixed}")
            return fixed.upper() if word.isupper() else fixed
        return word

    normalized = re.sub(r"\b[A-Za-z]+\b", _replace, text)
    return normalized, corrections


def expand_regulatory_query(query: str, max_added_terms: int = 8) -> str:
    """Expand a user query with typo fixes, abbreviations, and everyday synonyms for retrieval."""
    cleaned = (query or "").strip()
    if not cleaned:
        return ""

    normalized, _ = normalize_typos(cleaned)
    lowered = normalized.lower()
    extras: List[str] = []
    seen = set(re.findall(r"[a-z0-9-]+", lowered))

    for trigger, expansions in _EXPANSION_TERMS.items():
        pattern = rf"\b{re.escape(trigger)}\b"
        if re.search(pattern, lowered):
            for term in expansions:
                if term.lower() not in lowered and term.lower() not in seen:
                    extras.append(term)
                    seen.add(term.lower())
                    if len(extras) >= max_added_terms:
                        break
        if len(extras) >= max_added_terms:
            break

    if not extras and normalized == cleaned:
        return cleaned
    if not extras:
        return normalized
    return f"{normalized} ({', '.join(extras)})"


def rewrite_regulatory_followup(
    question: str,
    conversation_history: Optional[Sequence[Dict[str, str]]] = None,
) -> str:
    """Rewrite a short/anaphoric follow-up question using prior user/assistant turns."""
    q = (question or "").strip()
    if not conversation_history:
        return q

    lower_q = q.lower()
    needs_context = (
        len(q.split()) <= 7
        or any(
            marker in lower_q
            for marker in ("it", "they", "them", "that", "those", "this rule", "what about", "how about", "and for")
        )
    )
    if not needs_context:
        return q

    prior_user_turns = [
        (turn.get("content") or "").strip()
        for turn in conversation_history
        if (turn.get("role") or "").lower() == "user" and (turn.get("content") or "").strip()
    ]
    if not prior_user_turns:
        return q

    last_topic = prior_user_turns[-1]
    if last_topic.lower() in lower_q:
        return q
    return f"{last_topic} — Follow-up: {q}"


def classify_regulatory_answer_mode(
    question: str,
    requested_mode: Optional[str] = "auto",
) -> str:
    """Determine whether a query belongs to 'general_education' or 'regulatory_interpretation'.

    Explicit user override is respected if valid; in 'auto' mode, only unambiguous
    financial-concept definition questions select 'general_education'. Anything mentioning
    specific regulators, rules, compliance, or out-of-corpus legal topics routes to strict
    'regulatory_interpretation' so abstention guarantees are never weakened.
    """
    mode_norm = (requested_mode or "auto").strip().lower()
    if mode_norm in {"general_education", "regulatory_interpretation"}:
        return mode_norm

    q = (question or "").strip()
    lower_q = f" {q.lower()} "

    # If question asks about specific Indian regulatory provisions/compliance/out-of-corpus rules -> strict RAG
    has_regulatory_binding = any(kw in lower_q for kw in _REGULATORY_BINDING_KEYWORDS)
    is_edu_phrase = any(pat.search(q) for pat in _EDUCATIONAL_PATTERNS)

    if is_edu_phrase and not has_regulatory_binding:
        return "general_education"
    if is_edu_phrase and re.search(r"\b(what\s+is\s+(?:an?\s+)?(?:ipo|crr|slr|nav|sip|npa|mutual\s+fund|demat))\b", lower_q):
        # Allow pure concept definitions even if acronym mentions RBI/SEBI context only lightly,
        # provided it doesn't ask for statutory compliance, rules, sections, penalties, or timelines.
        strict_rule_terms = ("circular", "section", "clause", "penalty", "penalties", "deadline", "requirement", "mandatory", "gst", "insider trading")
        if not any(t in lower_q for t in strict_rule_terms):
            return "general_education"

    return "regulatory_interpretation"


def generate_general_education_response(
    question: str,
    generator: Any = None,
) -> Dict[str, Any]:
    """Generate a clearly labeled conceptual financial education answer (not binding regulatory advice)."""
    normalized_q, _ = normalize_typos(question)
    lower_q = normalized_q.lower()

    matched_guide: Optional[str] = None
    for key, text in _CONCEPTUAL_GUIDES.items():
        if re.search(rf"\b{re.escape(key)}\b", lower_q):
            matched_guide = text
            break

    answer_text = matched_guide
    model_used = "conceptual-education-guide"

    if generator is not None and getattr(generator, "client", None) is not None and answer_text is None:
        try:
            prompt = (
                "Explain this Indian financial concept in simple everyday English for a beginner. "
                "Keep it accurate, concise (2-4 sentence direct explanation followed by 3 bullet points under '### Key points'), "
                "and explicitly avoid inventing circular numbers, section numbers, or binding legal mandates.\n\n"
                f"Question: {normalized_q}"
            )
            raw_out = generator.generate_text(prompt, temperature=0.2)
            if isinstance(raw_out, tuple):
                gen_text, gen_model, _, _ = raw_out
                if gen_text and gen_text.strip():
                    answer_text = gen_text.strip()
                    model_used = gen_model or getattr(generator, "model_name", model_used)
            elif isinstance(raw_out, str) and raw_out.strip():
                answer_text = raw_out.strip()
                model_used = getattr(generator, "model_name", model_used)
        except Exception as exc:
            logger.warning("General education Gemini call failed; falling back to concise guide: %s", exc)

    if not answer_text:
        answer_text = (
            "This is a general financial education overview rather than a binding regulatory rule. "
            "Ask about a specific RBI, SEBI, or IRDAI circular or upload a PDF document if you need official clause-level rules."
        )

    return {
        "answer": answer_text,
        "model_name": model_used,
        "note": (
            "General Financial Education: This explanation covers general financial concepts in plain English. "
            "It is not a citation to an official regulatory rule unless official corpus sources are also shown below."
        ),
    }


def _lifecycle_rank(status: str) -> int:
    s = (status or "active").strip().lower()
    if s == DocumentStatus.ACTIVE.value:
        return 0
    if s == DocumentStatus.PROPOSED.value:
        return 1
    if s == "user_provided":
        return 2
    if s == DocumentStatus.SUPERSEDED.value:
        return 3
    if s == DocumentStatus.WITHDRAWN.value:
        return 4
    return 5


def filter_and_rank_by_lifecycle(
    chunks: Sequence[RetrievedChunk],
    doc_type: Optional[str] = None,
    include_withdrawn: bool = False,
    status_filter: Optional[str] = None,
    prefer_active_first: bool = True,
) -> List[RetrievedChunk]:
    """Apply doc_type/lifecycle filtering and active-first preference stably over RRF candidates."""
    norm_doc_type = (doc_type or "").strip().lower() or None
    norm_status = (status_filter or "").strip().lower() or None

    filtered: List[RetrievedChunk] = []
    for chunk in chunks:
        c_status = (chunk.status or DocumentStatus.ACTIVE.value).strip().lower()
        c_doc_type = str((chunk.metadata or {}).get("doc_type") or "").strip().lower()

        # Exclude withdrawn & superseded by default unless explicitly requested or explicitly filtered
        if not include_withdrawn and not norm_status:
            if c_status in {DocumentStatus.WITHDRAWN.value, DocumentStatus.SUPERSEDED.value}:
                continue

        if norm_status and c_status != norm_status:
            continue

        if norm_doc_type:
            # Match flexibly across singular/plural & underscore/space labels (e.g. "master_direction" vs "Master Directions")
            inferred_type = c_doc_type or _infer_legacy_doc_type(chunk)
            norm_a = re.sub(r"[^a-z0-9]", "", norm_doc_type).rstrip("s")
            norm_b = re.sub(r"[^a-z0-9]", "", inferred_type).rstrip("s")
            if norm_a != norm_b:
                continue

        filtered.append(chunk)

    if prefer_active_first:
        # Preserve original score order within the same lifecycle tier; mildly prefer active over historical
        filtered.sort(
            key=lambda c: (
                0 if (c.status or "").lower() == DocumentStatus.ACTIVE.value else 1 if (c.status or "").lower() == DocumentStatus.PROPOSED.value else 2,
                -float(c.final_score or c.rrf_score or 0.0),
            )
        )
    return filtered


def _infer_legacy_doc_type(chunk: RetrievedChunk) -> str:
    title = (chunk.title or "").lower()
    if "master direction" in title:
        return "master_direction"
    if "master circular" in title:
        return "master_circular"
    if "regulation" in title:
        return "regulation"
    if "circular" in title:
        return "circular"
    if "consultation" in title or "draft" in title:
        return "consultation_paper"
    if "faq" in title:
        return "faq"
    return "circular"
