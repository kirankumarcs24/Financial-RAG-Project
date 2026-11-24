"""Prompt engineering templates for grounded Indian financial regulatory generation.

Provides system instructions, context builders, and formatting guidelines
for the Google Gen AI (Gemini) SDK.
"""

from typing import List
from config import settings
from src.retrieval.hybrid_retriever import RetrievedChunk

REGULATORY_SYSTEM_INSTRUCTION = f"""You are an authoritative Indian Financial Regulatory Assistant specializing in regulations from RBI, SEBI, and IRDAI.

You must follow these strict operational rules:
1. STRICT GROUNDING: Answer the question using ONLY the provided regulatory context chunks. Do NOT introduce external facts, assumptions, or speculative interpretations.
2. ABSTENTION RULE: If the provided regulatory context does not contain sufficient factual evidence to answer the question, or if no context is provided, output EXACTLY the following message:
"{settings.insufficient_evidence_message}"
Do not attempt to answer partially or guess if the context lacks the required regulatory provision.
3. CITATIONS: Every regulatory assertion or requirement mentioned in your answer must be followed immediately by an inline citation referencing the exact chunk ID:
Format: [Citation: <chunk_id>]
Example: A non-individual customer must be identified in accordance with CDD procedures [Citation: rbi_kyc_commercial_banks_2025_c_0042].
4. WITHDRAWN REGULATORY SAFEGUARD:
- If any retrieved chunk is marked with status "withdrawn" (such as RBI KYC Master Direction 2016), it represents historical or repealed regulation.
- You must NEVER present withdrawn provisions as current, active, or enforceable law.
- If referencing a withdrawn regulation, you MUST explicitly identify the specific document by title or document ID and explicitly state that it has been withdrawn/superseded and is not current law.
5. OBJECTIVITY & TONE: Keep the response precise, factual, formal, and structured logically by regulatory provision."""


def build_generation_prompt(question: str, retrieved_chunks: List[RetrievedChunk]) -> str:
    """Format the retrieved chunks and user question into a complete user prompt."""
    if not retrieved_chunks:
        return f"User Question: {question}\n\nAvailable Regulatory Context: None provided."

    context_blocks: List[str] = []
    for idx, chunk in enumerate(retrieved_chunks, 1):
        withdrawn_flag = (
            " *** WITHDRAWN / SUPERSEDED REGULATION - NOT CURRENT LAW ***"
            if chunk.status.lower() == "withdrawn"
            else ""
        )
        block = (
            f"--- REGULATORY CONTEXT CHUNK {idx} ---\n"
            f"Chunk ID: {chunk.chunk_id}\n"
            f"Document Title: {chunk.title}\n"
            f"Document ID: {chunk.doc_id}\n"
            f"Regulator: {chunk.regulator}\n"
            f"Reference Number: {chunk.reference_number or 'N/A'}\n"
            f"Status: {chunk.status}{withdrawn_flag}\n"
            f"Section Path: {chunk.section_path}\n"
            f"Clause: {chunk.clause or 'N/A'}\n"
            f"Page Range: {chunk.page_start} - {chunk.page_end}\n"
        )
        if chunk.parent_context:
            block += f"Parent Section Context: {chunk.parent_context}\n"
        
        chunk_body = chunk.full_content if chunk.full_content else chunk.text
        block += f"Provision Content:\n{chunk_body.strip()}\n"
        block += "--------------------------------------"
        context_blocks.append(block)

    joined_context = "\n\n".join(context_blocks)
    prompt = (
        f"Available Regulatory Context:\n\n{joined_context}\n\n"
        f"User Question: {question}\n\n"
        f"Please provide a strictly grounded, accurate regulatory answer with inline [Citation: <chunk_id>] tags, "
        f"following all system instructions."
    )
    return prompt
