"""FastAPI router and synchronous handlers for Insurance Analysis (/insurance/*).

Strictly isolated from regulatory (/ask, /retrieve) and company (/company/*) indexes.
"""

import base64
from email.parser import BytesParser
from email.policy import default as email_default_policy
import logging
import re
from typing import Any, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse

from src.api.dependencies import (
    get_generator,
    get_insurance_chat_store,
    get_insurance_store,
    get_retriever,
)
from src.api.insurance_models import (
    GeneralInsuranceAnswerResponse,
    GeneralInsuranceQuestionRequest,
    InsuranceChatClearResponse,
    InsuranceChatRequest,
    InsuranceChatResponse,
    InsurancePolicyAnalyzeRequest,
    InsurancePolicyDeleteResponse,
    InsurancePolicyUploadJsonRequest,
    InsurancePolicyUploadResponse,
    PolicyAnalysisReport,
    PolicySuitabilityRequest,
    PolicySuitabilityResponse,
    UploadedPolicySummary,
)
from src.generation.generator import RegulatoryGenerator
from src.insurance.chat_assistant import (
    InMemoryInsuranceChatStore,
    handle_conversational_insurance_turn,
)
from src.insurance.document_processor import PolicyValidationError
from src.insurance.insurance_rag import (
    InMemoryPolicyStore,
    PolicySessionNotFoundError,
    answer_general_insurance_question,
)
from src.insurance.policy_analyzer import (
    answer_policy_question,
    build_policy_analysis_report,
)
from src.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/insurance", tags=["Insurance Analysis"])

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def handle_insurance_ask_general(
    body: GeneralInsuranceQuestionRequest,
    *,
    retriever: Optional[Any] = None,
    generator: Optional[Any] = None,
) -> GeneralInsuranceAnswerResponse:
    """Answer beginner general insurance questions backed read-only by IRDAI rules."""
    return answer_general_insurance_question(
        body.question.strip(),
        policy_category=body.policy_category,
        top_k=body.top_k,
        retriever=retriever,
        generator=generator,
    )


def handle_insurance_chat(
    body: InsuranceChatRequest,
    *,
    policy_store: Optional[InMemoryPolicyStore] = None,
    chat_store: Optional[InMemoryInsuranceChatStore] = None,
    retriever: Optional[Any] = None,
    generator: Optional[Any] = None,
) -> InsuranceChatResponse:
    """Run one conversational Insurance AI turn (general, uploaded-policy, combined, or off-topic)."""
    try:
        return handle_conversational_insurance_turn(
            message=body.message,
            session_id=body.session_id,
            policy_id=body.policy_id,
            policy_category=body.policy_category,
            user_needs=body.user_needs,
            client_history=body.history,
            top_k=body.top_k,
            policy_store=policy_store,
            chat_store=chat_store,
            retriever=retriever,
            generator=generator,
        )
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def handle_insurance_chat_clear(
    session_id: str,
    chat_store: InMemoryInsuranceChatStore,
) -> InsuranceChatClearResponse:
    """Clear conversation history for an insurance chat session."""
    cleared = chat_store.clear_session(session_id)
    return InsuranceChatClearResponse(
        success=True,
        session_id=session_id,
        cleared=cleared,
        message="Started a fresh insurance conversation." if cleared else "Conversation session already empty.",
    )


def handle_insurance_upload_bytes(
    *,
    raw_bytes: bytes,
    filename: str,
    store: InMemoryPolicyStore,
    policy_name: Optional[str] = None,
    insurer_name: Optional[str] = None,
    policy_type: Optional[str] = None,
) -> InsurancePolicyUploadResponse:
    """Validate and index an uploaded insurance policy PDF strictly in memory."""
    try:
        session = store.create_session_from_pdf(
            raw_bytes,
            filename,
            policy_name_hint=policy_name,
            insurer_hint=insurer_name,
            policy_type_hint=policy_type,
        )
    except PolicyValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    return InsurancePolicyUploadResponse(
        success=True,
        policy=session.summary,
        extracted_facts=dict(session.extracted_facts),
    )


def handle_insurance_upload_json(
    body: InsurancePolicyUploadJsonRequest,
    store: InMemoryPolicyStore,
) -> InsurancePolicyUploadResponse:
    """Decode base64 PDF upload and process into an isolated in-memory policy session."""
    try:
        raw_bytes = base64.b64decode(body.content_base64.encode("ascii"), validate=True)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid base64 PDF payload.")

    return handle_insurance_upload_bytes(
        raw_bytes=raw_bytes,
        filename=body.filename,
        store=store,
        policy_name=body.policy_name,
        insurer_name=body.insurer_name,
        policy_type=body.policy_type,
    )


def _parse_multipart_pdf_body(
    content_type: str,
    body_bytes: bytes,
) -> Tuple[bytes, str, Optional[str], Optional[str], Optional[str]]:
    """Parse multipart/form-data safely via stdlib email parser without python-multipart."""
    raw_msg = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1") + body_bytes
    msg = BytesParser(policy=email_default_policy).parsebytes(raw_msg)
    if not msg.is_multipart():
        raise HTTPException(status_code=422, detail="Expected multipart/form-data or JSON PDF payload.")

    file_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    fields: dict[str, str] = {}

    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        part_filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if part_filename is not None or name == "file":
            file_bytes = payload
            filename = part_filename or "uploaded_policy.pdf"
        elif name:
            fields[name] = payload.decode("utf-8", errors="replace").strip()

    if file_bytes is None or not filename:
        raise HTTPException(status_code=422, detail="No PDF file field found in upload request.")

    return (
        file_bytes,
        filename,
        fields.get("policy_name") or None,
        fields.get("insurer_name") or None,
        fields.get("policy_type") or None,
    )


def handle_get_insurance_policy(
    policy_id: str,
    store: InMemoryPolicyStore,
) -> UploadedPolicySummary:
    """Return metadata for an active in-memory uploaded policy session."""
    try:
        session = store.get_session(policy_id)
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return session.summary


def handle_delete_insurance_policy(
    policy_id: str,
    store: InMemoryPolicyStore,
) -> InsurancePolicyDeleteResponse:
    """Delete an uploaded insurance policy session cleanly from in-memory storage."""
    try:
        summary = store.delete_session(policy_id)
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return InsurancePolicyDeleteResponse(
        success=True,
        policy_id=policy_id,
        deleted=True,
        message=f"Deleted '{summary.policy_name}' from this session.",
    )


def handle_analyze_insurance_policy(
    policy_id: str,
    store: InMemoryPolicyStore,
    *,
    generator: Optional[Any] = None,
    use_ai: bool = True,
) -> PolicyAnalysisReport:
    """Build the 11-section structured breakdown for an uploaded policy session."""
    try:
        session = store.get_session(policy_id)
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return build_policy_analysis_report(
        session,
        generator=generator if use_ai else None,
    )


def handle_ask_insurance_policy(
    policy_id: str,
    body: PolicySuitabilityRequest,
    store: InMemoryPolicyStore,
    *,
    generator: Optional[Any] = None,
) -> PolicySuitabilityResponse:
    """Answer user questions and suitability checks grounded strictly in the uploaded PDF."""
    try:
        session = store.get_session(policy_id)
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return answer_policy_question(
        session,
        body.question.strip(),
        user_needs=body.user_needs,
        top_k=body.top_k,
        generator=generator,
    )


def handle_insurance_policy_pdf(
    policy_id: str,
    store: InMemoryPolicyStore,
    range_header: Optional[str] = None,
) -> Response:
    """Stream original uploaded PDF bytes from memory with HTTP Byte-Range support."""
    try:
        session = store.get_session(policy_id)
    except PolicySessionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    raw = session.raw_pdf_bytes
    total = len(raw)
    headers = {
        "Content-Disposition": f'inline; filename="{session.summary.filename}"',
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
    }

    if not range_header:
        return Response(
            content=raw,
            status_code=200,
            media_type="application/pdf",
            headers={**headers, "Content-Length": str(total)},
        )

    m = _RANGE_RE.match(range_header.strip())
    if not m:
        raise HTTPException(status_code=416, detail="Invalid Range header.")

    start_s, end_s = m.groups()
    if start_s == "" and end_s == "":
        raise HTTPException(status_code=416, detail="Invalid Range header.")

    if start_s == "":
        suffix = int(end_s)
        start = max(0, total - suffix)
        end = total - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else total - 1
        end = min(end, total - 1)

    if start >= total or end < start:
        raise HTTPException(
            status_code=416,
            detail="Requested Range Not Satisfiable.",
            headers={"Content-Range": f"bytes */{total}"},
        )

    chunk = raw[start : end + 1]
    return StreamingResponse(
        iter([chunk]),
        status_code=206,
        media_type="application/pdf",
        headers={
            **headers,
            "Content-Range": f"bytes {start}-{end}/{total}",
            "Content-Length": str(len(chunk)),
        },
    )


# ---------------------------------------------------------------------------
# FastAPI Routes
# ---------------------------------------------------------------------------


def _resolve_optional_retriever(request: Request) -> Optional[HybridRetriever]:
    """Resolve the shared IRDAI retriever if available, without crashing general/policy chat on Qdrant lock errors."""
    override = request.app.dependency_overrides.get(get_retriever)
    try:
        return override() if override is not None else get_retriever()
    except Exception as exc:
        logger.warning("IRDAI retriever unavailable (%s); continuing with policy/general knowledge only.", exc)
        return None


@router.post("/ask-general", response_model=GeneralInsuranceAnswerResponse)
def ask_general_insurance(
    body: GeneralInsuranceQuestionRequest,
    request: Request,
    generator: RegulatoryGenerator = Depends(get_generator),
) -> GeneralInsuranceAnswerResponse:
    """Answer beginner general insurance questions backed read-only by IRDAI rules."""
    retriever = _resolve_optional_retriever(request)
    return handle_insurance_ask_general(body, retriever=retriever, generator=generator)


@router.post("/chat", response_model=InsuranceChatResponse)
def chat_insurance_assistant(
    body: InsuranceChatRequest,
    request: Request,
    policy_store: InMemoryPolicyStore = Depends(get_insurance_store),
    chat_store: InMemoryInsuranceChatStore = Depends(get_insurance_chat_store),
    generator: RegulatoryGenerator = Depends(get_generator),
) -> InsuranceChatResponse:
    """Conversational Insurance AI endpoint supporting multi-turn chat, calculations, IRDAI, and policy PDFs."""
    retriever = _resolve_optional_retriever(request)
    return handle_insurance_chat(
        body,
        policy_store=policy_store,
        chat_store=chat_store,
        retriever=retriever,
        generator=generator,
    )


@router.delete("/chat/{session_id}", response_model=InsuranceChatClearResponse)
def clear_insurance_chat(
    session_id: str,
    chat_store: InMemoryInsuranceChatStore = Depends(get_insurance_chat_store),
) -> InsuranceChatClearResponse:
    """Reset conversation history for a conversational insurance session."""
    return handle_insurance_chat_clear(session_id, chat_store=chat_store)


@router.post("/upload", response_model=InsurancePolicyUploadResponse)
async def upload_insurance_policy(
    request: Request,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
) -> InsurancePolicyUploadResponse:
    """Upload an insurance policy PDF via JSON base64 or multipart/form-data."""
    ctype = (request.headers.get("content-type") or "").lower()
    raw_body = await request.body()

    if "multipart/form-data" in ctype:
        file_bytes, filename, p_name, insurer, p_type = _parse_multipart_pdf_body(
            request.headers.get("content-type") or "",
            raw_body,
        )
        return handle_insurance_upload_bytes(
            raw_bytes=file_bytes,
            filename=filename,
            store=store,
            policy_name=p_name,
            insurer_name=insurer,
            policy_type=p_type,
        )

    try:
        payload = InsurancePolicyUploadJsonRequest.model_validate_json(raw_body)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Invalid policy upload payload: {exc}")

    return handle_insurance_upload_json(payload, store=store)


@router.get("/policy/{policy_id}", response_model=UploadedPolicySummary)
def get_insurance_policy(
    policy_id: str,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
) -> UploadedPolicySummary:
    """Fetch metadata for an active uploaded insurance policy session."""
    return handle_get_insurance_policy(policy_id, store=store)


@router.delete("/policy/{policy_id}", response_model=InsurancePolicyDeleteResponse)
def delete_insurance_policy(
    policy_id: str,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
) -> InsurancePolicyDeleteResponse:
    """Remove an uploaded insurance policy session and release its in-memory PDF data."""
    return handle_delete_insurance_policy(policy_id, store=store)


@router.post("/policy/{policy_id}/analyze", response_model=PolicyAnalysisReport)
def analyze_insurance_policy(
    policy_id: str,
    body: Optional[InsurancePolicyAnalyzeRequest] = None,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
    generator: RegulatoryGenerator = Depends(get_generator),
) -> PolicyAnalysisReport:
    """Generate a structured 11-section analysis report for an uploaded policy PDF."""
    use_ai = True if body is None else body.use_ai
    return handle_analyze_insurance_policy(
        policy_id,
        store=store,
        generator=generator,
        use_ai=use_ai,
    )


@router.post("/policy/{policy_id}/ask", response_model=PolicySuitabilityResponse)
def ask_insurance_policy(
    policy_id: str,
    body: PolicySuitabilityRequest,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
    generator: RegulatoryGenerator = Depends(get_generator),
) -> PolicySuitabilityResponse:
    """Answer suitability and clause questions strictly from the uploaded policy PDF."""
    return handle_ask_insurance_policy(policy_id, body, store=store, generator=generator)


@router.get("/policy/{policy_id}/pdf")
def get_insurance_policy_pdf(
    policy_id: str,
    request: Request,
    store: InMemoryPolicyStore = Depends(get_insurance_store),
) -> Response:
    """Serve original uploaded policy PDF bytes for exact page inspection."""
    return handle_insurance_policy_pdf(
        policy_id,
        store=store,
        range_header=request.headers.get("range"),
    )
