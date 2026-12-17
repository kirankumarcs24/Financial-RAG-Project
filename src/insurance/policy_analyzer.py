"""Beginner-friendly 11-section analyzer and neutral suitability Q&A for uploaded policies."""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from src.insurance.insurance_rag import (
    InMemoryPolicySession,
    _extract_valid_citations_from_text,
    _strip_unknown_citations,
)
from src.insurance.models import (
    NOT_FOUND_IN_POLICY,
    POLICY_SUITABILITY_DISCLAIMER,
    InsuranceCitation,
    InsuranceEvidenceChunk,
    PolicyAnalysisReport,
    PolicyReportSection,
    PolicySuitabilityResponse,
)

logger = logging.getLogger(__name__)

_KEY_FACT_FIELDS = (
    "policy_type",
    "insurer",
    "sum_insured",
    "premium",
    "policy_term",
    "waiting_period",
    "co_payment",
    "deductible",
    "room_rent_limit",
    "free_look_period",
    "grace_period",
)


def _clean_sentence(text: str, limit: int = 240) -> str:
    collapsed = re.sub(r"\s+", " ", (text or "")).strip()
    if len(collapsed) <= limit:
        return collapsed
    cut = collapsed[:limit].rsplit(" ", 1)[0].strip()
    return f"{cut}…"


def _chunk_to_citation(ch: InsuranceEvidenceChunk) -> InsuranceCitation:
    return InsuranceCitation(
        chunk_id=ch.chunk_id,
        doc_id=ch.doc_id,
        title=ch.title,
        source_type="uploaded_policy",
        regulator=None,
        section_path=ch.section_path,
        page_start=ch.page_start,
        page_end=ch.page_end,
        status="active",
        quote_snippet=(ch.text or "")[:320],
        is_valid=True,
    )


def _split_clause_lines(text: str) -> List[str]:
    """Split chunk text cleanly into sentences without breaking on 'Rs.' or 'No.'."""
    protected = re.sub(
        r"\b(Rs|No|Dr|Mr|Ms|Ltd|Pvt|p\.a|e\.g|i\.e)\.",
        lambda m: f"{m.group(1)}\u0000",
        text or "",
        flags=re.IGNORECASE,
    )
    parts = re.split(r"(?<=[.!?])\s+|\n+", protected)
    return [p.replace("\u0000", ".").strip() for p in parts if p.strip()]


def _find_matching_sentences(
    session: InMemoryPolicySession,
    bm25_query: str,
    keywords: Tuple[str, ...],
    max_items: int = 4,
) -> Tuple[List[str], List[InsuranceEvidenceChunk]]:
    """Retrieve grounded clauses strictly from this uploaded policy session."""
    hits = session.search(bm25_query, top_k=6)

    # Also scan child chunks deterministically for exact keyword matches in case of terse phrasing
    seen_ids = {h.chunk_id for h in hits}
    for ch in session.child_chunks:
        low = ch.text.lower()
        if any(kw in low for kw in keywords) and ch.chunk_id not in seen_ids:
            hits.append(
                InsuranceEvidenceChunk(
                    chunk_id=ch.chunk_id,
                    doc_id=session.policy_id,
                    title=session.summary.policy_name,
                    source_type="uploaded_policy",
                    section_path=ch.section_path,
                    clause=ch.clause,
                    page_start=ch.page_start,
                    page_end=ch.page_end,
                    status="active",
                    text=ch.text,
                    parent_context=None,
                    bm25_score=0.5,
                )
            )
            seen_ids.add(ch.chunk_id)
        if len(hits) >= 8:
            break

    items: List[str] = []
    used_chunks: List[InsuranceEvidenceChunk] = []
    seen_snippets = set()

    for ch in hits:
        # Pick up to 2 concise sentences from this chunk containing relevant keywords
        sentences = _split_clause_lines(ch.text or "")
        matched_here: List[str] = []
        for s in sentences:
            s_clean = _clean_sentence(s, limit=230)
            if len(s_clean) < 18:
                continue
            low = s_clean.lower()
            if any(kw in low for kw in keywords):
                norm_key = low[:90]
                if norm_key not in seen_snippets:
                    seen_snippets.add(norm_key)
                    matched_here.append(f"{s_clean} (p. {ch.page_start})")
                    break

        if not matched_here and any(kw in ch.text.lower() for kw in keywords):
            fallback_snip = _clean_sentence(ch.text, limit=220)
            norm_key = fallback_snip.lower()[:90]
            if norm_key and norm_key not in seen_snippets:
                seen_snippets.add(norm_key)
                matched_here.append(f"{fallback_snip} (p. {ch.page_start})")

        if matched_here:
            items.extend(matched_here)
            used_chunks.append(ch)
        if len(items) >= max_items:
            break

    return items[:max_items], used_chunks


def build_policy_analysis_report(
    session: InMemoryPolicySession,
    *,
    generator: Optional[Any] = None,
) -> PolicyAnalysisReport:
    """Build the 11-section beginner-friendly Policy Analysis Report from an uploaded PDF."""
    warnings = list(session.summary.extraction_warnings)
    facts = session.extracted_facts

    key_facts: Dict[str, str] = {
        field: (facts.get(field) or NOT_FOUND_IN_POLICY)
        for field in _KEY_FACT_FIELDS
    }
    if key_facts["insurer"] == NOT_FOUND_IN_POLICY and session.summary.insurer_name != NOT_FOUND_IN_POLICY:
        key_facts["insurer"] = session.summary.insurer_name
    key_facts["policy_type"] = session.summary.policy_type

    all_evidence_by_id: Dict[str, InsuranceEvidenceChunk] = {}

    def _register(chunks: List[InsuranceEvidenceChunk]) -> List[InsuranceCitation]:
        cits: List[InsuranceCitation] = []
        seen = set()
        for ch in chunks:
            all_evidence_by_id.setdefault(ch.chunk_id, ch)
            if ch.chunk_id not in seen:
                seen.add(ch.chunk_id)
                cits.append(_chunk_to_citation(ch))
        return cits

    # Gather evidence for core factual sections
    benefits_items, benefits_chunks = _find_matching_sentences(
        session,
        "benefits coverage covered hospitalisation sum insured death benefit restoration no claim bonus daycare",
        (
            "cover",
            "covered",
            "benefit",
            "hospital",
            "daycare",
            "day care",
            "sum insured",
            "sum assured",
            "death benefit",
            "restoration",
            "ambulance",
            "no claim bonus",
            "pre and post",
            "cashless",
        ),
    )
    limits_items, limits_chunks = _find_matching_sentences(
        session,
        "exclusion not covered permanent exclusion sub-limit cap restriction",
        ("exclu", "not cover", "not payable", "shall not pay", "sub-limit", "sublimit", "cap", "limit"),
    )
    costs_items, costs_chunks = _find_matching_sentences(
        session,
        "premium co-payment copay deductible room rent charges out of pocket",
        ("premium", "co-pay", "copay", "co-payment", "deductible", "room rent", "charge", "proportionate"),
    )
    wait_items, wait_chunks = _find_matching_sentences(
        session,
        "waiting period pre-existing disease initial 30 days specific illness",
        ("waiting period", "pre-existing", "pre existing", "ped", "initial period", "specific illness", "months"),
    )
    claim_items, claim_chunks = _find_matching_sentences(
        session,
        "claim cashless reimbursement intimation documents hospitalisation settlement",
        ("claim", "cashless", "reimbursement", "intimat", "tpa", "document", "settlement", "pre-authorisation"),
    )
    renewal_items, renewal_chunks = _find_matching_sentences(
        session,
        "renewal grace period free look cancellation portability moratorium surrender",
        ("renew", "grace period", "free look", "free-look", "cancel", "port", "moratorium", "surrender", "laps"),
    )

    # 1. Policy Overview
    overview_items: List[str] = [
        f"Document: {session.summary.filename} ({session.summary.page_count} page(s))",
        f"Detected policy category: {key_facts['policy_type']}",
        f"Insurer: {key_facts['insurer']}",
        f"Sum Insured / Cover: {key_facts['sum_insured']}",
        f"Premium mentioned: {key_facts['premium']}",
        f"Policy term: {key_facts['policy_term']}",
    ]
    overview_chunks = session.search("policy schedule sum insured premium insurer term", top_k=3)
    overview_found = session.summary.chunk_count > 0
    overview_summary = (
        f"This uploaded document appears to be a **{key_facts['policy_type']}** policy "
        f"({session.summary.page_count} page(s)). Specific figures shown below come directly "
        "from text found in your PDF; any missing details are marked clearly."
        if overview_found
        else NOT_FOUND_IN_POLICY
    )
    sec_overview = PolicyReportSection(
        key="policy_overview",
        title="Policy Overview",
        summary=overview_summary,
        items=overview_items if overview_found else [],
        found_in_policy=overview_found,
        citations=_register(overview_chunks),
    )

    # 2. Benefits
    sec_benefits = PolicyReportSection(
        key="benefits",
        title="Benefits & What Is Covered",
        summary=(
            "These coverage features and benefits were found in the uploaded policy:"
            if benefits_items
            else NOT_FOUND_IN_POLICY
        ),
        items=benefits_items,
        found_in_policy=bool(benefits_items),
        citations=_register(benefits_chunks),
    )

    # 3. Limitations
    sec_limitations = PolicyReportSection(
        key="limitations",
        title="Limitations & What Is Not Covered",
        summary=(
            "These exclusions, restrictions, or caps appear in the uploaded document:"
            if limits_items
            else NOT_FOUND_IN_POLICY
        ),
        items=limits_items,
        found_in_policy=bool(limits_items),
        citations=_register(limits_chunks),
    )

    # 4. Costs
    sec_costs = PolicyReportSection(
        key="costs",
        title="Costs, Deductibles & Co-Payments",
        summary=(
            "Cost-sharing clauses, premium terms, or caps found in the policy:"
            if costs_items
            else NOT_FOUND_IN_POLICY
        ),
        items=costs_items,
        found_in_policy=bool(costs_items),
        citations=_register(costs_chunks),
    )

    # 5. Waiting Periods
    sec_waiting = PolicyReportSection(
        key="waiting_periods",
        title="Waiting Periods",
        summary=(
            "Waiting periods mentioned before full coverage starts:"
            if wait_items
            else NOT_FOUND_IN_POLICY
        ),
        items=wait_items,
        found_in_policy=bool(wait_items),
        citations=_register(wait_chunks),
    )

    # 6. Claims
    sec_claims = PolicyReportSection(
        key="claims",
        title="How Claims Work",
        summary=(
            "Claim filing, cashless/reimbursement, and documentation steps found in the PDF:"
            if claim_items
            else NOT_FOUND_IN_POLICY
        ),
        items=claim_items,
        found_in_policy=bool(claim_items),
        citations=_register(claim_chunks),
    )

    # 7. Renewal
    sec_renewal = PolicyReportSection(
        key="renewal",
        title="Renewal, Cancellation & Future Conditions",
        summary=(
            "Renewal continuity, grace period, free-look, or cancellation clauses found:"
            if renewal_items
            else NOT_FOUND_IN_POLICY
        ),
        items=renewal_items,
        found_in_policy=bool(renewal_items),
        citations=_register(renewal_chunks),
    )

    # 8. Advantages (strictly derived from verified positive findings)
    adv_items: List[str] = []
    full_low = " ".join(session.page_texts.values()).lower()
    if "cashless" in full_low:
        adv_items.append("Mentions cashless treatment / settlement access through insurer-approved providers.")
    if "no claim bonus" in full_low or "cumulative bonus" in full_low:
        adv_items.append("Includes a No Claim / Cumulative Bonus benefit clause for claim-free years.")
    if "restoration" in full_low or "restore" in full_low:
        adv_items.append("Mentions sum-insured restoration provisions.")
    if "lifelong renew" in full_low or "renewability" in full_low:
        adv_items.append("Contains explicit policy renewal continuity provisions.")
    if "free look" in full_low or "free-look" in full_low:
        adv_items.append("Includes a free-look review and cancellation period.")
    if "day care" in full_low or "daycare" in full_low:
        adv_items.append("Covers listed daycare procedures alongside inpatient stays.")
    if not adv_items and benefits_items:
        adv_items.append(benefits_items[0])

    sec_advantages = PolicyReportSection(
        key="advantages",
        title="Advantages (Strengths Found in Document)",
        summary=(
            "Notable policyholder-friendly clauses mentioned in this document:"
            if adv_items
            else NOT_FOUND_IN_POLICY
        ),
        items=adv_items[:5],
        found_in_policy=bool(adv_items),
        citations=_register(benefits_chunks[:2] + renewal_chunks[:1]),
    )

    # 9. Things to Be Careful About (strictly derived from restrictive findings)
    caution_items: List[str] = []
    if key_facts["co_payment"] != NOT_FOUND_IN_POLICY or "co-pay" in full_low or "copay" in full_low:
        caution_items.append(
            f"Co-payment clause present ({key_facts['co_payment']}) — you may have to pay a fixed percentage of eligible claim bills."
            if key_facts["co_payment"] != NOT_FOUND_IN_POLICY
            else "Mentions a co-payment requirement; verify the exact percentage that applies to your age or city."
        )
    if key_facts["deductible"] != NOT_FOUND_IN_POLICY or "deductible" in full_low:
        caution_items.append(
            f"Deductible clause present ({key_facts['deductible']}) — you bear the initial fixed amount before insurer payout begins."
            if key_facts["deductible"] != NOT_FOUND_IN_POLICY
            else "Contains deductible terms; confirm whether deductible applies per year or per claim."
        )
    if key_facts["room_rent_limit"] != NOT_FOUND_IN_POLICY or "room rent" in full_low:
        caution_items.append(
            f"Room rent limit mentioned ({key_facts['room_rent_limit']}) — choosing a costlier room can reduce other hospital fees proportionately."
            if key_facts["room_rent_limit"] != NOT_FOUND_IN_POLICY
            else "Mentions room rent rules; verify whether choosing a higher hospital room reduces claim payout."
        )
    if wait_items:
        caution_items.append("Specific waiting periods apply before certain illnesses or pre-existing conditions become claim-eligible.")
    if limits_items:
        caution_items.append("Contains explicit exclusions or sub-limits — read 'Limitations & What Is Not Covered' carefully before relying on cover.")

    sec_cautions = PolicyReportSection(
        key="cautions",
        title="Things to Be Careful About (Risks / Drawbacks)",
        summary=(
            "Key restrictions or out-of-pocket risks highlighted from your PDF:"
            if caution_items
            else NOT_FOUND_IN_POLICY
        ),
        items=caution_items[:5],
        found_in_policy=bool(caution_items),
        citations=_register(limits_chunks[:2] + costs_chunks[:2] + wait_chunks[:1]),
    )

    # 10. Practical Questions to Ask the Insurer (generated from missing/restrictive items)
    q_items: List[str] = []
    if key_facts["waiting_period"] == NOT_FOUND_IN_POLICY:
        q_items.append("What are the exact initial, specific-illness, and pre-existing disease waiting periods in months?")
    if key_facts["co_payment"] == NOT_FOUND_IN_POLICY and key_facts["deductible"] == NOT_FOUND_IN_POLICY:
        q_items.append("Are there any compulsory co-payments (age-based or city-based) or deductibles under this variant?")
    else:
        q_items.append("Can the co-payment or deductible clause be modified or waived at renewal?")
    if key_facts["room_rent_limit"] == NOT_FOUND_IN_POLICY:
        q_items.append("Is there any room-rent cap or proportionate deduction rule on doctor and surgery charges?")
    else:
        q_items.append("If I choose a higher room category during hospitalisation, how much proportionate deduction applies?")
    if not claim_items:
        q_items.append("What is the exact claim intimation window, required document list, and nearby cashless hospital list?")
    else:
        q_items.append("Which hospitals near my home are currently active on the cashless network?")
    if key_facts["free_look_period"] == NOT_FOUND_IN_POLICY:
        q_items.append("How many days is the free-look cancellation period, and how do I request cancellation if terms do not match?")

    sec_questions = PolicyReportSection(
        key="questions_to_ask",
        title="Important Questions to Ask the Insurer",
        summary="Bring these questions to your insurer or licensed advisor before deciding or renewing:",
        items=q_items[:6],
        found_in_policy=True,
        citations=[],
    )

    # 11. Official Policy Sources & Page References
    unique_evidence = sorted(
        all_evidence_by_id.values(),
        key=lambda c: (c.page_start, c.chunk_id),
    )
    source_items = [
        f"Page {c.page_start} — {c.section_path}: {_clean_sentence(c.text, limit=150)}"
        for c in unique_evidence[:8]
    ]
    sec_sources = PolicyReportSection(
        key="official_sources",
        title="Official Policy Sources & Page References",
        summary=(
            f"All findings above are linked directly to pages inside `{session.summary.filename}`:"
            if unique_evidence
            else NOT_FOUND_IN_POLICY
        ),
        items=source_items,
        found_in_policy=bool(unique_evidence),
        citations=[_chunk_to_citation(c) for c in unique_evidence],
    )

    sections = [
        sec_overview,
        sec_benefits,
        sec_limitations,
        sec_costs,
        sec_waiting,
        sec_claims,
        sec_renewal,
        sec_advantages,
        sec_cautions,
        sec_questions,
        sec_sources,
    ]

    # Optional Gemini simple-English synthesis strictly over extracted evidence chunks
    ai_summary_markdown = ""
    ai_used = False
    error_msg: Optional[str] = None
    can_try_llm = (
        unique_evidence
        and generator is not None
        and getattr(generator, "has_key", False)
        and getattr(generator, "client", None) is not None
        and hasattr(generator, "generate_text")
    )
    if can_try_llm:
        top_ev = unique_evidence[:6]
        permitted_ids = [c.chunk_id for c in top_ev]
        ctx = "\n".join(
            f"[{c.chunk_id} | Page {c.page_start} | {c.section_path}]\n{c.text[:900]}\n"
            for c in top_ev
        )
        prompt = (
            "You are explaining an uploaded insurance policy PDF to an ordinary beginner.\n"
            "Write a short plain-English summary (2 short paragraphs + 3 short bullets under `### Key takeaways`).\n"
            "RULES:\n"
            "1. Use ONLY facts present in the retrieved PDF excerpts below. Never invent coverage, numbers, or claim promises.\n"
            "2. Do not tell the user to definitely buy or reject the policy.\n"
            "3. Cite supporting excerpts inline as [Citation: <chunk_id>] using only permitted IDs: "
            f"{permitted_ids}\n\n"
            f"Policy Name: {session.summary.policy_name} ({session.summary.policy_type})\n"
            f"Retrieved PDF Excerpts:\n{ctx}"
        )
        raw_txt, _used_model, _err_cat, err = generator.generate_text(
            prompt,
            temperature=0.0,
            use_fallbacks=True,
        )
        if err:
            error_msg = err
        elif raw_txt:
            ai_summary_markdown = _strip_unknown_citations(raw_txt, set(permitted_ids))
            ai_used = True

    return PolicyAnalysisReport(
        policy=session.summary,
        sections=sections,
        key_facts=key_facts,
        retrieved_evidence=unique_evidence,
        ai_summary_markdown=ai_summary_markdown,
        ai_used=ai_used,
        warnings=warnings,
        error=error_msg,
        disclaimer=POLICY_SUITABILITY_DISCLAIMER,
    )


def _needs_keywords(user_needs: str) -> List[str]:
    low = (user_needs or "").lower()
    checks: List[Tuple[str, str]] = [
        ("maternity", "maternity delivery newborn"),
        ("parent", "senior citizen age co-payment waiting period"),
        ("senior", "senior citizen age co-payment waiting period"),
        ("family", "family floater sum insured"),
        ("diabetes", "pre-existing disease waiting period"),
        ("bp", "pre-existing disease waiting period"),
        ("pre-existing", "pre-existing disease waiting period"),
        ("low premium", "premium deductible co-payment"),
        ("budget", "premium deductible co-payment"),
        ("cashless", "cashless hospital network"),
        ("tax", "premium section 80d 80c"),
        ("term", "death benefit term sum assured"),
    ]
    found: List[str] = []
    for kw, extra in checks:
        if kw in low:
            found.append(extra)
    return found


def answer_policy_question(
    session: InMemoryPolicySession,
    question: str,
    *,
    user_needs: Optional[str] = None,
    top_k: int = 6,
    generator: Optional[Any] = None,
) -> PolicySuitabilityResponse:
    """Answer user questions (including suitability/disadvantages/clause Q&A) strictly from uploaded PDF."""
    needs_clean = (user_needs or "").strip() or None
    needs_provided = bool(needs_clean)
    warnings = list(session.summary.extraction_warnings)

    # Query strictly inside this uploaded policy's in-memory BM25 index
    query_variants = [question]
    if needs_clean:
        query_variants.append(f"{question} {needs_clean}")
        for extra in _needs_keywords(needs_clean)[:2]:
            query_variants.append(extra)
    low_q = question.lower()
    if any(w in low_q for w in ("good", "bad", "disadvantage", "risk", "suitable", "renew", "buy", "worth", "compare", "check")):
        query_variants.extend([
            "waiting period exclusion co-payment deductible room rent sub-limit",
            "benefits sum insured coverage cashless bonus renewal free look",
        ])

    merged: Dict[str, InsuranceEvidenceChunk] = {}
    for qv in query_variants:
        for ch in session.search(qv, top_k=top_k):
            if ch.chunk_id not in merged:
                merged[ch.chunk_id] = ch
            if len(merged) >= max(top_k, 8):
                break
        if len(merged) >= max(top_k, 8):
            break

    evidence_chunks = list(merged.values())[: max(top_k, 8)]

    if not evidence_chunks:
        return PolicySuitabilityResponse(
            policy_id=session.policy_id,
            question=question,
            user_needs=needs_clean,
            needs_provided=needs_provided,
            direct_answer=(
                "Not found in the uploaded policy. I could not locate readable clauses in "
                f"`{session.summary.filename}` matching your question."
            ),
            matching_features=[],
            limitations=[],
            exclusions_and_costs=[],
            missing_information=["Relevant policy wording was not found or pages could not be extracted."],
            questions_for_insurer=[
                "Please ask the insurer for the complete digital Policy Wordings & Benefit Schedule PDF."
            ],
            citations=[],
            retrieved_chunks=[],
            insufficient_evidence=True,
            ai_used=False,
            warnings=warnings,
            disclaimer=POLICY_SUITABILITY_DISCLAIMER,
        )

    # Gather structured grounded observations from the policy report helper rules
    benefits_items, _ = _find_matching_sentences(
        session,
        f"{question} benefits covered hospitalisation sum insured cashless bonus",
        ("cover", "covered", "benefit", "sum insured", "sum assured", "cashless", "bonus", "restoration"),
        max_items=3,
    )
    limits_items, _ = _find_matching_sentences(
        session,
        f"{question} exclusion not covered sub-limit room rent waiting period",
        ("exclu", "not cover", "sub-limit", "room rent", "waiting period", "pre-existing", "limit"),
        max_items=3,
    )
    costs_items, _ = _find_matching_sentences(
        session,
        "co-payment deductible premium charges out of pocket",
        ("co-pay", "copay", "co-payment", "deductible", "premium", "proportionate"),
        max_items=3,
    )

    missing_info: List[str] = []
    for key, label in (
        ("sum_insured", "Sum Insured / coverage amount"),
        ("waiting_period", "Exact waiting periods (initial / specific / PED)"),
        ("co_payment", "Co-payment terms"),
        ("deductible", "Deductible amount"),
        ("room_rent_limit", "Room rent / sub-limit cap"),
    ):
        if not session.extracted_facts.get(key):
            missing_info.append(f"{label}: Not clearly identified in extracted text — verify on policy schedule.")

    questions_for_insurer = [
        "Confirm all applicable waiting periods and exclusions for any health conditions you have.",
        "Ask whether any room-rent limit, co-payment, or deductible reduces payouts on typical claims.",
        "Verify nearby cashless hospitals and claim intimation timelines in writing.",
    ]

    # Build safe, beginner-friendly neutral baseline answer
    if needs_provided:
        needs_note = (
            f"Based on the clauses found in `{session.summary.filename}` and your stated needs (**{needs_clean}**), "
            "suitability depends on balancing the covered benefits against the policy's waiting periods, limits, and costs."
        )
    else:
        needs_note = (
            "Whether this policy fits you depends on your age, family size, budget, pre-existing conditions, and preferred hospitals. "
            f"Here is what `{session.summary.filename}` actually says — including both helpful features and restrictions."
        )

    top_ref = evidence_chunks[0]
    deterministic_answer = (
        f"{needs_note} "
        f"Key evidence in the uploaded document appears on pages {top_ref.page_start}"
        + (f"–{top_ref.page_end}" if top_ref.page_end != top_ref.page_start else "")
        + f" [Citation: {top_ref.chunk_id}].\n\n"
        + "Review the matching features, limitations, costs, and missing details below before making a decision."
    )

    direct_answer = deterministic_answer
    ai_used = False
    error_msg: Optional[str] = None

    can_try_llm = (
        generator is not None
        and getattr(generator, "has_key", False)
        and getattr(generator, "client", None) is not None
        and hasattr(generator, "generate_text")
    )
    if can_try_llm:
        permitted_ids = [c.chunk_id for c in evidence_chunks]
        ctx_blocks = "\n".join(
            f"[{c.chunk_id} | Page {c.page_start} | {c.section_path}]\n{c.text[:900]}\n"
            for c in evidence_chunks
        )
        prompt = (
            "You are helping a first-time user understand an uploaded insurance policy PDF.\n"
            "STRICT RULES:\n"
            "1. Use ONLY facts present in the retrieved PDF excerpts below. Never fabricate coverage, figures, or rules.\n"
            "2. If details needed for the user's question are missing from the PDF excerpts, state explicitly: 'Not found in the uploaded policy.'\n"
            "3. NEVER make an unconditional 'buy this' or 'reject this' decision, and NEVER guarantee claim payout or returns.\n"
            "4. Keep paragraphs short (2-3 sentences) in simple everyday English. Start directly without meta headings like 'Simple answer'.\n"
            f"5. Cite every factual claim inline using exact tags [Citation: <chunk_id>] from permitted IDs: {permitted_ids}\n\n"
            f"Policy: {session.summary.policy_name} ({session.summary.policy_type})\n"
            f"User Question: {question}\n"
            f"User Stated Needs: {needs_clean or 'Not specified by user'}\n\n"
            f"Uploaded Policy Excerpts:\n{ctx_blocks}"
        )
        raw_txt, _used_model, _err_cat, err = generator.generate_text(
            prompt,
            temperature=0.0,
            use_fallbacks=True,
        )
        if err:
            error_msg = err
        elif raw_txt:
            direct_answer = _strip_unknown_citations(raw_txt, set(permitted_ids))
            ai_used = True

    citations = _extract_valid_citations_from_text(direct_answer, evidence_chunks)

    return PolicySuitabilityResponse(
        policy_id=session.policy_id,
        question=question,
        user_needs=needs_clean,
        needs_provided=needs_provided,
        direct_answer=direct_answer,
        matching_features=benefits_items or [NOT_FOUND_IN_POLICY],
        limitations=limits_items or [NOT_FOUND_IN_POLICY],
        exclusions_and_costs=costs_items or [NOT_FOUND_IN_POLICY],
        missing_information=missing_info,
        questions_for_insurer=questions_for_insurer,
        citations=citations,
        retrieved_chunks=evidence_chunks,
        insufficient_evidence=False,
        ai_used=ai_used,
        warnings=warnings,
        error=error_msg,
        disclaimer=POLICY_SUITABILITY_DISCLAIMER,
    )
