"""Tests for isolated Insurance Analysis backend module and /insurance/* endpoints."""

import base64
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.api.dependencies import (
    get_generator,
    get_insurance_chat_store,
    get_insurance_store,
    get_retriever,
    reset_singletons,
)
from src.api.insurance_models import (
    GeneralInsuranceQuestionRequest,
    InsuranceChatRequest,
    PolicySuitabilityRequest,
)
from src.api.insurance_router import (
    handle_analyze_insurance_policy,
    handle_ask_insurance_policy,
    handle_insurance_ask_general,
    handle_insurance_chat,
    handle_insurance_policy_pdf,
    handle_insurance_upload_bytes,
)
from src.api.main import create_app
from src.insurance.chat_assistant import InMemoryInsuranceChatStore
from src.insurance.insurance_rag import InMemoryPolicyStore, _strip_unknown_citations
from src.insurance.models import NOT_FOUND_IN_POLICY
from src.retrieval.hybrid_retriever import RetrievedChunk


def _build_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for content in pages:
        page = doc.new_page()
        page.insert_text((50, 60), content, fontsize=10)
    raw = doc.tobytes()
    doc.close()
    return raw


class _MockGeneratorInCooldown:
    has_key = True
    client = object()
    model_name = "gemini-test"

    def generate_text(self, prompt: str, **kwargs):
        return (
            "",
            self.model_name,
            "quota_exhausted",
            "Gemini API quota limit reached temporarily. Please try again shortly.",
        )


class _MockGeneratorSuccess:
    has_key = True
    client = object()
    model_name = "gemini-test"

    def __init__(self, reply_text: str) -> None:
        self.reply_text = reply_text

    def generate_text(self, prompt: str, **kwargs):
        return (self.reply_text, self.model_name, None, None)


class _MockIRDAIRetriever:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self.chunks = chunks
        self.calls: list[dict] = []

    def retrieve(self, **kwargs):
        self.calls.append(kwargs)
        return list(self.chunks)


def _sample_irdai_chunk() -> RetrievedChunk:
    text = (
        "A policyholder has a free look period of 30 days from receipt of the electronic "
        "or physical policy document to review the terms and conditions and request cancellation."
    )
    return RetrievedChunk(
        chunk_id="irdai_pphi_2024_p12_c1",
        parent_chunk_id="irdai_pphi_2024_p12_parent",
        doc_id="irdai_pphi_2024",
        node_id="irdai_reg_10",
        regulator="IRDAI",
        title="IRDAI (Protection of Policyholders' Interests) Regulations, 2024",
        reference_number="F. No. IRDAI/Reg/11/205/2024",
        status="active",
        section_path="Free Look Period & Policyholder Rights",
        clause="Regulation 10",
        level="clause",
        page_start=12,
        page_end=12,
        text=text,
        context_header="IRDAI | Free Look Period & Policyholder Rights",
        full_content=text,
        bm25_score=9.2,
    )


def test_pdf_upload_validation_errors():
    store = InMemoryPolicyStore(max_upload_bytes=1024 * 1024)

    with pytest.raises(Exception) as exc1:
        handle_insurance_upload_bytes(raw_bytes=b"hello", filename="notes.txt", store=store)
    assert exc1.value.status_code == 422

    with pytest.raises(Exception) as exc2:
        handle_insurance_upload_bytes(raw_bytes=b"NOT_A_PDF", filename="fake.pdf", store=store)
    assert exc2.value.status_code == 422

    with pytest.raises(Exception) as exc3:
        handle_insurance_upload_bytes(raw_bytes=b"", filename="empty.pdf", store=store)
    assert exc3.value.status_code == 422

    tiny_store = InMemoryPolicyStore(max_upload_bytes=50)
    big_pdf = _build_pdf_bytes(["Policy schedule page one with sample health insurance text."])
    with pytest.raises(Exception) as exc4:
        handle_insurance_upload_bytes(raw_bytes=big_pdf, filename="big.pdf", store=tiny_store)
    assert exc4.value.status_code == 413


def test_policy_report_sections_and_missing_fields_honest():
    pdf_bytes = _build_pdf_bytes([
        (
            "POLICY SCHEDULE\n"
            "Insurer: Acme Health Insurance Company Limited\n"
            "Plan Type: Health Insurance Policy\n"
            "Sum Insured: Rs. 5,00,000\n"
            "Total Premium: Rs. 12,400 per annum\n"
            "Initial Waiting Period: 30 days for non-accidental illnesses.\n"
            "Pre-Existing Disease Waiting Period: 36 months.\n"
            "Hospitalisation Coverage: Covers inpatient room charges, ICU, and daycare procedures."
        ),
        (
            "EXCLUSIONS AND CLAIMS\n"
            "Permanent Exclusions: Cosmetic procedures are not covered unless caused by accident.\n"
            "Co-payment: 10% mandatory co-pay applies on claims for members aged above 60.\n"
            "Claims Process: Cashless pre-authorisation at network hospitals; reimbursement within 15 days.\n"
            "Free-Look Period: 30 days from receipt of policy documents."
        ),
    ])
    store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(
        raw_bytes=pdf_bytes,
        filename="acme_health.pdf",
        store=store,
    )
    assert up.policy.page_count == 2
    assert up.policy.digital_pages == 2
    assert up.policy.chunk_count >= 2
    assert "5,00,000" in up.extracted_facts.get("sum_insured", "")

    report = handle_analyze_insurance_policy(up.policy.policy_id, store=store, generator=None)
    assert len(report.sections) == 11
    titles = [s.title for s in report.sections]
    assert "Policy Overview" in titles
    assert "Benefits & What Is Covered" in titles
    assert "Limitations & What Is Not Covered" in titles
    assert "Waiting Periods" in titles
    assert "Official Policy Sources & Page References" in titles

    # Verify Rs. amount is not truncated on period inside Costs section and markdown headings keep newlines
    costs_sec = next(s for s in report.sections if s.key == "costs")
    assert any("Rs. 12,400" in item for item in costs_sec.items)

    raw_md = "Paragraph one [c1] and [c1, c2].\n\n### Key takeaways\n- Bullet [Citation: FAKE]"
    stripped_md = _strip_unknown_citations(raw_md, {"c1", "c2"})
    assert "[Citation: c1]" in stripped_md
    assert "[Citation: c1] [Citation: c2]" in stripped_md
    assert "\n\n### Key takeaways\n" in stripped_md
    assert "FAKE" not in stripped_md

    # Deductible and room_rent_limit were omitted in the PDF -> must be NOT_FOUND_IN_POLICY
    assert report.key_facts["deductible"] == NOT_FOUND_IN_POLICY
    assert report.key_facts["room_rent_limit"] == NOT_FOUND_IN_POLICY
    assert any(c.page_start in (1, 2) for c in report.sections[1].citations)


def test_minimal_policy_marks_missing_sections_not_found():
    pdf_bytes = _build_pdf_bytes(["Sample welcome letter acknowledging receipt of premium payment."])
    store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(raw_bytes=pdf_bytes, filename="welcome.pdf", store=store)
    report = handle_analyze_insurance_policy(up.policy.policy_id, store=store)

    waiting_sec = next(s for s in report.sections if s.key == "waiting_periods")
    limits_sec = next(s for s in report.sections if s.key == "limitations")
    assert waiting_sec.found_in_policy is False
    assert waiting_sec.summary == NOT_FOUND_IN_POLICY
    assert limits_sec.found_in_policy is False
    assert limits_sec.summary == NOT_FOUND_IN_POLICY


def test_policy_isolation_between_two_uploads():
    pdf_a = _build_pdf_bytes([
        "Alpha Health Gold Policy covers bariatric surgery and 24 months PED waiting period."
    ])
    pdf_b = _build_pdf_bytes([
        "Beta Pure Term Shield pays Rs. 1,00,00,000 death benefit with zero maturity payout."
    ])
    store = InMemoryPolicyStore()
    up_a = handle_insurance_upload_bytes(raw_bytes=pdf_a, filename="alpha.pdf", store=store)
    up_b = handle_insurance_upload_bytes(raw_bytes=pdf_b, filename="beta.pdf", store=store)

    ans_a = handle_ask_insurance_policy(
        up_a.policy.policy_id,
        PolicySuitabilityRequest(question="Does it pay death benefit or bariatric surgery?"),
        store=store,
    )
    texts_a = " ".join(c.text for c in ans_a.retrieved_chunks).lower()
    assert "bariatric" in texts_a
    assert "beta pure term" not in texts_a
    assert all(c.doc_id == up_a.policy.policy_id for c in ans_a.citations)

    ans_b = handle_ask_insurance_policy(
        up_b.policy.policy_id,
        PolicySuitabilityRequest(question="What is covered?", user_needs="pure term death cover"),
        store=store,
    )
    texts_b = " ".join(c.text for c in ans_b.retrieved_chunks).lower()
    assert "term" in texts_b
    assert "bariatric" not in texts_b


def test_suitability_qa_neutral_and_cooldown_fallback():
    pdf_bytes = _build_pdf_bytes([
        (
            "Family Health Shield\n"
            "Hospitalisation covered up to Rs. 10,00,000.\n"
            "Pre-existing disease waiting period is 36 months.\n"
            "Co-payment: 20% for hospital room category upgrades.\n"
            "Exclusions: Dental and cosmetic treatments not covered."
        )
    ])
    store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(raw_bytes=pdf_bytes, filename="shield.pdf", store=store)

    res = handle_ask_insurance_policy(
        up.policy.policy_id,
        PolicySuitabilityRequest(
            question="Is this policy good and what are its disadvantages?",
            user_needs="Affordable hospitalisation cover for parents",
        ),
        store=store,
        generator=_MockGeneratorInCooldown(),
    )
    assert res.needs_provided is True
    assert res.ai_used is False
    assert res.error is not None and "quota" in res.error.lower()
    assert res.retrieved_chunks  # Preserves policy evidence despite Gemini cooldown
    assert "does not make buy or reject decisions" in res.disclaimer.lower()
    assert "definitely buy" not in res.direct_answer.lower()


def test_general_insurance_irdai_separation_and_citation_validation():
    irdai_chunk = _sample_irdai_chunk()
    retriever = _MockIRDAIRetriever([irdai_chunk])
    gen = _MockGeneratorSuccess(
        '{"everyday_explanation": "A free look period gives new buyers time to read their policy carefully.", '
        '"irdai_rules_summary": "Under IRDAI PPHI Regulations 2024, policyholders get a 30-day free look period [Citation: irdai_pphi_2024_p12_c1] [Citation: FAKE_999]."}'
    )
    res = handle_insurance_ask_general(
        GeneralInsuranceQuestionRequest(
            question="What is a free look period and what happens on cancellation?",
            policy_category="health",
        ),
        retriever=retriever,
        generator=gen,
    )
    assert len(retriever.calls) == 1
    assert retriever.calls[0]["regulator"] == "IRDAI"
    assert retriever.calls[0]["include_withdrawn"] is False
    assert res.insufficient_irdai_evidence is False
    assert res.ai_used is True
    assert "FAKE_999" not in res.irdai_rules_summary
    assert [c.chunk_id for c in res.citations] == ["irdai_pphi_2024_p12_c1"]


def test_general_insurance_insufficient_irdai_evidence():
    retriever = _MockIRDAIRetriever([])
    res = handle_insurance_ask_general(
        GeneralInsuranceQuestionRequest(question="What is a deductible vs co-payment?"),
        retriever=retriever,
        generator=None,
    )
    assert res.insufficient_irdai_evidence is True
    assert "No matching official clause" in res.irdai_rules_summary
    assert "deductible" in res.everyday_explanation.lower()


def test_scanned_page_ocr_fallback(monkeypatch):
    pdf_bytes = _build_pdf_bytes(["   "])  # Blank/image-like low-char page

    monkeypatch.setattr("src.insurance.document_processor.detect_page_type", lambda page: "scanned")
    monkeypatch.setattr(
        "src.insurance.document_processor.run_ocr_on_page",
        lambda page: ("OCR Policy Schedule Sum Insured Rs. 3,00,000 Waiting period 24 months.", "scanned"),
    )
    store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(raw_bytes=pdf_bytes, filename="scanned_policy.pdf", store=store)
    assert up.policy.ocr_pages == 1
    assert up.policy.chunk_count >= 1
    assert "3,00,000" in up.extracted_facts.get("sum_insured", "")


def test_api_routes_json_multipart_and_pdf_streaming():
    reset_singletons()
    app = create_app()
    store = InMemoryPolicyStore()
    retriever = _MockIRDAIRetriever([_sample_irdai_chunk()])
    app.dependency_overrides[get_insurance_store] = lambda: store
    app.dependency_overrides[get_retriever] = lambda: retriever
    app.dependency_overrides[get_generator] = lambda: _MockGeneratorInCooldown()

    client = TestClient(app)
    pdf_bytes = _build_pdf_bytes([
        "Term Life Policy Schedule Sum Insured Rs. 50,00,000 Premium Rs. 9,500 per annum Free-look 30 days."
    ])

    # 1. JSON upload + analyze + ask + PDF range streaming
    res_up = client.post(
        "/insurance/upload",
        json={
            "filename": "term_plan.pdf",
            "content_base64": base64.b64encode(pdf_bytes).decode("ascii"),
            "policy_type": "Term Life Insurance",
        },
    )
    assert res_up.status_code == 200
    pid = res_up.json()["policy"]["policy_id"]

    res_meta = client.get(f"/insurance/policy/{pid}")
    assert res_meta.status_code == 200
    assert res_meta.json()["policy_type"] == "Term Life Insurance"

    res_rep = client.post(f"/insurance/policy/{pid}/analyze", json={"use_ai": False})
    assert res_rep.status_code == 200
    assert len(res_rep.json()["sections"]) == 11

    res_ask = client.post(
        f"/insurance/policy/{pid}/ask",
        json={"question": "What is the free-look period?", "user_needs": "Pure protection"},
    )
    assert res_ask.status_code == 200
    assert res_ask.json()["needs_provided"] is True

    res_pdf_full = client.get(f"/insurance/policy/{pid}/pdf")
    assert res_pdf_full.status_code == 200
    assert res_pdf_full.content.startswith(b"%PDF-")

    res_pdf_range = client.get(f"/insurance/policy/{pid}/pdf", headers={"Range": "bytes=0-15"})
    assert res_pdf_range.status_code == 206
    assert res_pdf_range.headers["content-range"].startswith("bytes 0-15/")

    # 2. Multipart upload
    res_mp = client.post(
        "/insurance/upload",
        files={"file": ("multipart_health.pdf", pdf_bytes, "application/pdf")},
        data={"policy_name": "Multipart Test Plan"},
    )
    assert res_mp.status_code == 200
    assert res_mp.json()["policy"]["policy_name"] == "Multipart Test Plan"

    # 3. General insurance endpoint
    res_gen = client.post(
        "/insurance/ask-general",
        json={"question": "What is a waiting period?"},
    )
    assert res_gen.status_code == 200
    assert res_gen.json()["citations"][0]["regulator"] == "IRDAI"

    # 4. Delete uploaded policy -> clears in-memory session and blocks subsequent access
    res_del = client.delete(f"/insurance/policy/{pid}")
    assert res_del.status_code == 200
    assert res_del.json()["deleted"] is True
    assert res_del.json()["policy_id"] == pid

    assert client.get(f"/insurance/policy/{pid}").status_code == 404
    assert client.post(f"/insurance/policy/{pid}/analyze", json={"use_ai": False}).status_code == 404
    assert client.post(f"/insurance/policy/{pid}/ask", json={"question": "Waiting period?"}).status_code == 404
    assert client.get(f"/insurance/policy/{pid}/pdf").status_code == 404
    assert client.delete(f"/insurance/policy/{pid}").status_code == 404
    reset_singletons()


def _realistic_policy_bytes() -> bytes:
    return _build_pdf_bytes([
        (
            "CARE FAMILY SHIELD FLOATER HEALTH SCHEDULE\n"
            "Insurer: Horizon General Insurance Company Limited\n"
            "Plan Type: Health Insurance Policy (Family Floater)\n"
            "Sum Insured: Rs. 5,00,000\n"
            "Total Premium: Rs. 14,500 per annum\n"
            "Coverage: Covers in-patient hospitalisation and daycare procedures.\n"
            "Room Rent Limit: Single Private AC Room; choosing a Deluxe Suite triggers proportionate deductions across doctor and surgery fees."
        ),
        (
            "WAITING PERIODS, CO-PAYMENT & EXCLUSIONS\n"
            "Initial Waiting Period: 30 days from policy inception for non-accidental illnesses.\n"
            "Specific Illness Waiting Period: 24 months for cataract, hernia, and joint replacement.\n"
            "Pre-Existing Disease Waiting Period: 36 months of continuous cover.\n"
            "Co-payment: 10% mandatory co-payment applies on claims for members aged above 60.\n"
            "Permanent Exclusions: Cosmetic surgery and dental implants unless accident-related."
        ),
    ])


class _EchoConversationGenerator:
    """Mock Gemini client that echoes conversation awareness & valid inline citations."""

    has_key = True
    client = object()
    model_name = "gemini-chat-test"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate_text(self, prompt: str, **kwargs):
        self.prompts.append(prompt)
        if 'Conversation Mode: combined' in prompt:
            return (
                '{"answer_markdown": "Your policy has a 36-month pre-existing disease wait, which falls within typical Indian health insurance ranges [Citation: FAKE_99].", '
                '"policy_findings_summary": "The uploaded policy applies a 36-month PED waiting period and 24 months for cataract/hernia.", '
                '"general_or_irdai_summary": "Standard health policies typically carry a 24-36 month PED waiting period alongside IRDAI policyholder transparency rules [Citation: irdai_pphi_2024_p12_c1]."}',
                self.model_name,
                None,
                None,
            )
        return (
            "Here is a plain-English answer tailored to your question and conversation history.",
            self.model_name,
            None,
            None,
        )


def test_conversational_general_and_multi_turn_family_floater():
    chat_store = InMemoryInsuranceChatStore()
    retriever = _MockIRDAIRetriever([_sample_irdai_chunk()])
    gen = _EchoConversationGenerator()

    # 1. Ordinary general insurance question NOT in starter examples (motor NCB shifting)
    t0 = handle_insurance_chat(
        InsuranceChatRequest(
            message="How does No Claim Bonus work in motor insurance if I switch insurers?"
        ),
        chat_store=chat_store,
        retriever=retriever,
        generator=gen,
    )
    assert t0.answer_mode == "general"
    assert t0.ai_used is True
    assert "motor" in t0.standalone_query.lower()

    # 2. Multi-turn family floater conversation (4 turns preserving context & math)
    t1 = handle_insurance_chat(
        InsuranceChatRequest(message="What is a family floater policy?"),
        chat_store=chat_store,
        retriever=retriever,
        generator=None,
    )
    sid = t1.session_id
    assert t1.answer_mode == "general"

    t2 = handle_insurance_chat(
        InsuranceChatRequest(session_id=sid, message="What if three people are covered?"),
        chat_store=chat_store,
        retriever=retriever,
        generator=None,
    )
    assert "family floater" in t2.standalone_query.lower()
    assert t2.answer_mode == "general"

    t3 = handle_insurance_chat(
        InsuranceChatRequest(
            session_id=sid,
            message="What if one person uses ₹2 lakh out of a ₹5 lakh cover?",
        ),
        chat_store=chat_store,
        retriever=retriever,
        generator=None,
    )
    joined_math = " ".join(t3.calculation_steps)
    assert "3,00,000" in joined_math or "3 lakh" in joined_math
    assert "floater" in joined_math.lower()

    t4 = handle_insurance_chat(
        InsuranceChatRequest(session_id=sid, message="Does the second person get a separate ₹5 lakh?"),
        chat_store=chat_store,
        retriever=retriever,
        generator=gen,
    )
    assert t4.turn_count == 4
    assert "What if three people are covered?" in gen.prompts[-1]
    assert "Does the second person get a separate" in gen.prompts[-1]


def test_conversational_policy_math_waiting_combined_missing_and_unrelated():
    policy_store = InMemoryPolicyStore()
    chat_store = InMemoryInsuranceChatStore()
    retriever = _MockIRDAIRetriever([_sample_irdai_chunk()])
    up = handle_insurance_upload_bytes(
        raw_bytes=_realistic_policy_bytes(),
        filename="care_floater.pdf",
        store=policy_store,
    )
    pid = up.policy.policy_id

    # A. Complex policy-specific question (room rent upgrade -> proportionate deduction)
    r_room = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="What happens to doctor fees if I upgrade to a Deluxe Suite room?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    assert r_room.answer_mode == "policy"
    assert any("proportionate" in ch.text.lower() for ch in r_room.retrieved_chunks)
    assert any(c.page_start == 1 for c in r_room.citations)

    # B. Follow-up referring to earlier turn + numerical claim calculation (10% co-payment on ₹1,00,000)
    r_calc = handle_insurance_chat(
        InsuranceChatRequest(
            session_id=r_room.session_id,
            policy_id=pid,
            message="How much do I pay on a ₹1,00,000 bill with the 10% co-payment?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    calc_joined = " ".join(r_calc.calculation_steps)
    assert "10%" in calc_joined
    assert "10,000" in calc_joined
    assert "90,000" in calc_joined
    assert "subject to" in calc_joined.lower() or "depends on" in calc_joined.lower()

    # C. Waiting period question + follow-up referring back
    r_wait = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="How long before cataract or hernia surgery is covered?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    assert any("24 months" in ch.text.lower() for ch in r_wait.retrieved_chunks)

    r_wait_followup = handle_insurance_chat(
        InsuranceChatRequest(
            session_id=r_wait.session_id,
            policy_id=pid,
            message="Does that apply to accidents too?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    assert "cataract" in r_wait_followup.standalone_query.lower()

    # D. Combined comparison question ("Is this waiting period normal for health insurance?")
    gen = _EchoConversationGenerator()
    r_combined = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="Is this 36-month pre-existing waiting period normal for health insurance?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
        generator=gen,
    )
    assert r_combined.answer_mode == "combined"
    assert r_combined.policy_findings_summary is not None
    assert r_combined.general_or_irdai_summary is not None
    assert "FAKE_99" not in r_combined.answer_markdown
    assert any(c.source_type == "irdai_regulation" for c in r_combined.citations)

    # E. Missing policy information question (international emergency air evacuation — even though 'emergency' appears on p. 3!)
    r_missing = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="Does this policy cover international emergency air ambulance evacuation?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    assert r_missing.insufficient_evidence is True
    assert NOT_FOUND_IN_POLICY in r_missing.answer_markdown

    # F. Unrelated question handled politely without fabricated evidence
    r_offtopic = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="Write a Python script to sort a dictionary by value",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
    )
    assert r_offtopic.answer_mode == "unrelated"
    assert r_offtopic.citations == []
    assert "Insurance Assistant" in r_offtopic.answer_markdown


def test_conversational_chat_api_routes_and_clear():
    reset_singletons()
    app = create_app()
    policy_store = InMemoryPolicyStore()
    chat_store = InMemoryInsuranceChatStore()
    retriever = _MockIRDAIRetriever([_sample_irdai_chunk()])
    app.dependency_overrides[get_insurance_store] = lambda: policy_store
    app.dependency_overrides[get_insurance_chat_store] = lambda: chat_store
    app.dependency_overrides[get_retriever] = lambda: retriever
    app.dependency_overrides[get_generator] = lambda: _EchoConversationGenerator()

    client = TestClient(app)
    r1 = client.post("/insurance/chat", json={"message": "What is surrender value in life insurance?"})
    assert r1.status_code == 200
    sid = r1.json()["session_id"]
    assert r1.json()["answer_mode"] == "general"

    r2 = client.post("/insurance/chat", json={"session_id": sid, "message": "Does it apply if I stop in year 1?"})
    assert r2.status_code == 200
    assert r2.json()["turn_count"] == 2

    r_clr = client.delete(f"/insurance/chat/{sid}")
    assert r_clr.status_code == 200
    assert r_clr.json()["cleared"] is True
    reset_singletons()


def test_broad_conversational_insurance_categories_guidance_scenarios_and_boundaries():
    """Verify all 14 required broad conversational insurance scenarios without forcing PDF upload."""
    chat_store = InMemoryInsuranceChatStore()
    policy_store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(
        raw_bytes=_realistic_policy_bytes(),
        filename="horizon_health.pdf",
        store=policy_store,
    )
    pid = up.policy.policy_id

    # 1-8 & 12-13 General open-ended categories, scenarios, IRDAI rules, and unverified live quote guard
    general_prompts = [
        ("What is health insurance and how does cashless hospitalisation work?", ("hospital", "cashless")),
        ("What is term life insurance and what are its benefits?", ("term", "nominee")),
        ("What does comprehensive motor insurance cover?", ("motor", "third-party")),
        ("What does travel insurance cover when flying abroad?", ("travel", "baggage")),
        ("What does home insurance protect against?", ("home", "fire")),
        ("How do insurance companies make money and calculate premiums?", ("risk pooling", "premium")),
        ("My insurance company rejected my claim because information was not disclosed. What steps can I take?", ("grievance", "ombudsman")),
        ("Can I have two health insurance policies and use both for one hospital bill?", ("two", "bill")),
    ]
    irdai_ret = _MockIRDAIRetriever([_sample_irdai_chunk()])
    for q, expected_terms in general_prompts:
        res = handle_insurance_chat(
            InsuranceChatRequest(message=q),
            chat_store=chat_store,
            retriever=irdai_ret,
            generator=None,  # Tests offline resilience; Gemini path tested below
        )
        assert res.answer_mode == "general", f"Unexpected mode {res.answer_mode} for {q}"
        low_ans = res.answer_markdown.lower()
        assert any(t in low_ans for t in expected_terms), f"Missing expected content in answer for: {q}"

    # Multi-turn follow-up resolution on Motor Insurance ("Does it cover theft?")
    m1 = handle_insurance_chat(
        InsuranceChatRequest(message="What is motor insurance?"),
        chat_store=chat_store,
        retriever=None,
        generator=_EchoConversationGenerator(),
    )
    handle_insurance_chat(
        InsuranceChatRequest(session_id=m1.session_id, message="What is comprehensive insurance?"),
        chat_store=chat_store,
        retriever=None,
        generator=_EchoConversationGenerator(),
    )
    m3 = handle_insurance_chat(
        InsuranceChatRequest(session_id=m1.session_id, message="Does it cover theft?"),
        chat_store=chat_store,
        retriever=None,
        generator=_EchoConversationGenerator(),
    )
    assert m3.answer_mode == "general"
    assert "motor insurance" in m3.standalone_query.lower()
    assert "comprehensive" in m3.standalone_query.lower()
    assert "theft" in m3.standalone_query.lower()
    assert m3.turn_count == 3

    # 9. Mode C: Family / Elderly Parents Insurance Purchase Guidance
    g_res = handle_insurance_chat(
        InsuranceChatRequest(
            message="My father and mother are elderly. What insurance options should our family compare?"
        ),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=None,
    )
    assert g_res.answer_mode == "guidance"
    assert "elderly" in g_res.answer_markdown.lower() or "parents" in g_res.answer_markdown.lower()

    # 10. Mode B: Uploaded-policy follow-up question
    p1 = handle_insurance_chat(
        InsuranceChatRequest(policy_id=pid, message="What is the waiting period for pre-existing diseases?"),
        policy_store=policy_store,
        chat_store=chat_store,
        generator=None,
    )
    p2 = handle_insurance_chat(
        InsuranceChatRequest(
            session_id=p1.session_id,
            policy_id=pid,
            message="And how much is it for specific illnesses like cataract?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        generator=None,
    )
    assert p2.answer_mode == "policy"
    assert "24" in p2.answer_markdown

    # 11. Combined general + policy-specific question with official IRDAI reference
    comb = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="Is this 36-month waiting period normal compared with common health insurance policies?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=_EchoConversationGenerator(),
    )
    assert comb.answer_mode == "combined"
    assert comb.policy_findings_summary is not None
    assert comb.general_or_irdai_summary is not None
    assert any(c.source_type == "irdai_regulation" for c in comb.citations)

    # 12. India-specific IRDAI regulation with official citation
    reg_res = handle_insurance_chat(
        InsuranceChatRequest(
            message="Under IRDAI regulations, what is the free-look cancellation rule?",
        ),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=None,
    )
    assert reg_res.answer_mode == "general"
    assert any(c.source_type == "irdai_regulation" for c in reg_res.citations)

    # 13. Current premium / live quote request without verified price information (both fallback & prompt guard)
    echo_gen = _EchoConversationGenerator()
    quote_prompt_res = handle_insurance_chat(
        InsuranceChatRequest(
            message="What is the exact current premium quote for a ₹10 lakh HDFC Ergo health policy today?"
        ),
        chat_store=chat_store,
        retriever=None,
        generator=echo_gen,
    )
    assert quote_prompt_res.ai_used is True
    assert "LIVE PRICING / NETWORK GUARD" in echo_gen.prompts[-1]

    quote_res = handle_insurance_chat(
        InsuranceChatRequest(
            message="What is the exact current premium quote for a ₹10 lakh HDFC Ergo health policy today?"
        ),
        chat_store=chat_store,
        retriever=None,
        generator=None,
    )
    assert "does not have access to live insurer pricing" in quote_res.answer_markdown.lower()

    # 14. Unrelated non-insurance question boundary
    unrel = handle_insurance_chat(
        InsuranceChatRequest(message="Write a Python script to sort a dictionary"),
        chat_store=chat_store,
        retriever=None,
        generator=_EchoConversationGenerator(),
    )
    assert unrel.answer_mode == "unrelated"
    assert unrel.citations == []


def test_insurance_timeout_503_429_fallback_response_states_and_consecutive_recovery():
    """Diagnose & verify exact response states across 504 timeout, 503, 429 cooldown, insufficient evidence, and turn recovery."""
    from src.generation.generator import RegulatoryGenerator

    irdai_ret = _MockIRDAIRetriever([_sample_irdai_chunk()])
    chat_store = InMemoryInsuranceChatStore()
    policy_store = InMemoryPolicyStore()
    up = handle_insurance_upload_bytes(
        raw_bytes=_realistic_policy_bytes(),
        filename="horizon_health.pdf",
        store=policy_store,
    )
    pid = up.policy.policy_id

    # Helper mocked SDK client that raises scripted exceptions cleanly
    class _ScriptedModels:
        def __init__(self, handler):
            self._handler = handler
            self.calls = 0

        def generate_content(self, **kwargs):
            self.calls += 1
            return self._handler(kwargs, self.calls)

    class _ScriptedClient:
        def __init__(self, handler):
            self.models = _ScriptedModels(handler)

    screenshot_q = "My family has three members. I want to buy health insurance for them. What options should we consider?"

    # A. Normal successful Gemini response -> response_status == gemini_success, error is None
    ok_gen = _EchoConversationGenerator()
    r_ok = handle_insurance_chat(
        InsuranceChatRequest(message=screenshot_q),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=ok_gen,
    )
    assert r_ok.ai_used is True
    assert r_ok.response_status == "gemini_success"
    assert r_ok.error is None
    assert r_ok.error_category is None

    # B. Mocked 504 timeout on screenshot query -> useful structured fallback_used + error_category == timeout
    gen_504 = RegulatoryGenerator(
        api_key="test-key",
        model_name="gemini-test-primary",
        fallback_models=[],
        client=_ScriptedClient(lambda kw, c: (_ for _ in ()).throw(TimeoutError("Read operation timed out (504)"))),
        max_retries=1,
        base_backoff_seconds=0.0,
        timeout_seconds=10.0,
        total_timeout_seconds=30.0,
        sleep_fn=lambda _: None,
    )
    r_504 = handle_insurance_chat(
        InsuranceChatRequest(message=screenshot_q),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=gen_504,
    )
    assert r_504.ai_used is False
    assert r_504.response_status == "fallback_used"
    assert r_504.error_category == "timeout"
    assert r_504.answer_mode == "guidance"
    low_fb = r_504.answer_markdown.lower()
    assert "family floater" in low_fb and "individual" in low_fb
    assert "official irdai regulatory reference" in low_fb
    assert any(c.source_type == "irdai_regulation" for c in r_504.citations)

    # C. Consecutive Turn 2 after timeout succeeds -> error & error_category cleanly None (never leaks Turn 1 timeout)
    r_recover = handle_insurance_chat(
        InsuranceChatRequest(session_id=r_504.session_id, message="What waiting periods should I check for my spouse?"),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=ok_gen,
    )
    assert r_recover.ai_used is True
    assert r_recover.response_status == "gemini_success"
    assert r_recover.error is None
    assert r_recover.error_category is None

    # D. Mocked 503 service_unavailable
    gen_503 = RegulatoryGenerator(
        api_key="test-key",
        model_name="gemini-test-primary",
        fallback_models=[],
        client=_ScriptedClient(lambda kw, c: (_ for _ in ()).throw(RuntimeError("503 UNAVAILABLE high demand"))),
        max_retries=1,
        base_backoff_seconds=0.0,
        sleep_fn=lambda _: None,
    )
    r_503 = handle_insurance_chat(
        InsuranceChatRequest(message="Why can a health insurance claim be rejected?"),
        chat_store=chat_store,
        retriever=irdai_ret,
        generator=gen_503,
    )
    assert r_503.response_status == "fallback_used"
    assert r_503.error_category == "service_unavailable"
    assert "claim" in r_503.answer_markdown.lower()

    # E. Mocked 429 quota exhaustion activates shared cooldown (1 call only across repeated requests!)
    client_429 = _ScriptedClient(lambda kw, c: (_ for _ in ()).throw(RuntimeError("429 RESOURCE_EXHAUSTED free_tier quota exceeded")))
    gen_429 = RegulatoryGenerator(
        api_key="test-key",
        model_name="gemini-test-primary",
        fallback_models=[],
        client=client_429,
        max_retries=2,
        quota_cooldown_seconds=120.0,
        sleep_fn=lambda _: None,
    )
    r_429_1 = handle_insurance_chat(
        InsuranceChatRequest(message="What is term insurance?"),
        chat_store=chat_store,
        retriever=None,
        generator=gen_429,
    )
    assert client_429.models.calls == 1
    assert r_429_1.response_status == "fallback_used"
    assert r_429_1.error_category == "quota_exhausted"
    assert "term" in r_429_1.answer_markdown.lower()

    # Second request during cooldown hits shared cooldown in 0 extra SDK calls!
    r_429_2 = handle_insurance_chat(
        InsuranceChatRequest(message="What is motor insurance?"),
        chat_store=chat_store,
        retriever=None,
        generator=gen_429,
    )
    assert client_429.models.calls == 1
    assert r_429_2.error_category == "quota_exhausted"

    # F. Genuinely insufficient evidence -> response_status == insufficient_evidence
    r_insuff = handle_insurance_chat(
        InsuranceChatRequest(policy_id=pid, message="Does this policy cover international underwater space travel?"),
        policy_store=policy_store,
        chat_store=chat_store,
        generator=None,
    )
    assert r_insuff.insufficient_evidence is True
    assert r_insuff.response_status == "insufficient_evidence"

    # G. Uploaded-policy deductible + co-payment calculation scenario
    r_math = handle_insurance_chat(
        InsuranceChatRequest(
            policy_id=pid,
            message="If the hospital bill is ₹1,00,000 with ₹20,000 deductible and 20% co-payment, how much do I pay?",
        ),
        policy_store=policy_store,
        chat_store=chat_store,
        generator=None,
    )
    assert r_math.answer_mode == "policy"
    assert r_math.calculation_steps
    assert any("16,000" in step or "36,000" in step for step in r_math.calculation_steps)
