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
3. ONE CONSOLIDATED ANSWER & SYNTHESIS STRUCTURE:
- Produce ONE single, cohesive, consolidated answer to the user's question using the retrieved passages together as supporting evidence.
- NEVER summarize each passage separately or emit multiple independent passage-by-passage answers.
- NEVER simply concatenate or list the retrieved chunks sequentially.
- Begin with a direct 1-2 sentence response addressing the user's question.
- Organize related regulatory requirements into logical thematic headings (`### Heading`) and numbered points (`1.`, `2.`, ...), combining complementary details from multiple passages and avoiding repetition.
- Preserve all relevant regulatory qualifications, timelines, thresholds, and exceptions present in the evidence.
- End with a brief, factual 1-2 sentence conclusion summarizing the core compliance takeaway when appropriate.
4. CITATIONS & STRICT CHUNK ID WHITELIST:
- Every regulatory assertion, requirement, or factual statement in your answer must be followed immediately by an inline citation referencing the exact chunk ID:
  Format: [Citation: <chunk_id>]
  Example: A non-individual customer must be identified in accordance with CDD procedures [Citation: rbi_kyc_commercial_banks_2025_c_0042].
  When multiple chunks support the same sentence, emit separate tags side-by-side (`[Citation: id1] [Citation: id2]`), never comma-separated inside a single bracket.
- STRICT WHITELIST RULE: You MUST ONLY cite chunk IDs that are explicitly listed in the "PERMITTED CHUNK IDS" whitelist of the prompt.
- PROHIBITION ON FABRICATED IDS: You are STRICTLY FORBIDDEN from guessing, extrapolating, interpolating, or inventing chunk IDs under any circumstances (for example, do NOT extrapolate sequential IDs such as "#c4" if "#c4" is not in the permitted list).
- PARENT CONTEXT ATTRIBUTION: When a statement is supported by a chunk's "Parent Section Context", you MUST cite the specific retrieved chunk ID whose context block supplied that text. NEVER cite a parent ID (such as an unlisted "#p" chunk) unless that ID itself is explicitly listed in the PERMITTED CHUNK IDS.
- EVIDENCE SUPPORT: If no retrieved chunk from the permitted list supports a particular assertion, you must omit that assertion or abstain rather than inventing an unsupported claim or citation.
5. WITHDRAWN REGULATORY SAFEGUARD:
- If any retrieved chunk is marked with status "withdrawn" (such as RBI KYC Master Direction 2016), it represents historical or repealed regulation.
- You must NEVER present withdrawn provisions as current, active, or enforceable law.
- If referencing a withdrawn regulation, you MUST explicitly identify the specific document by title or document ID and explicitly state that it has been withdrawn/superseded and is not current law.
6. OBJECTIVITY & TONE: Keep the response precise, factual, formal, and clear for regulatory researchers."""


def build_generation_prompt(question: str, retrieved_chunks: List[RetrievedChunk]) -> str:
    """Format the retrieved chunks and user question into a complete user prompt."""
    if not retrieved_chunks:
        return f"User Question: {question}\n\nAvailable Regulatory Context: None provided."

    # Generate permitted chunk IDs strictly from the retrieved chunks list
    permitted_chunk_ids: List[str] = [c.chunk_id for c in retrieved_chunks if c.chunk_id]
    permitted_list_str = ", ".join(f"'{cid}'" for cid in permitted_chunk_ids)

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
        f"PERMITTED CHUNK IDS FOR CITATIONS (STRICT WHITELIST):\n"
        f"[{permitted_list_str}]\n\n"
        f"Available Regulatory Context:\n\n{joined_context}\n\n"
        f"User Question: {question}\n\n"
        f"Instructions:\n"
        f"1. Synthesize ONE single consolidated, coherent answer to the User Question based ONLY on the above regulatory context.\n"
        f"2. Begin with a direct response, organize related requirements under clear headings (`### ...`) and numbered points (`1.`, `2.`, ...), combine overlapping points without repetition, preserve qualifications/exceptions, and finish with a concise conclusion.\n"
        f"3. Do NOT write separate answers for each passage or simply concatenate the passages.\n"
        f"4. Use inline [Citation: <chunk_id>] tags immediately after each factual assertion.\n"
        f"5. Every citation MUST reference an exact ID from the PERMITTED CHUNK IDS whitelist: [{permitted_list_str}].\n"
        f"6. Do NOT invent, extrapolate, or guess any other chunk IDs (including sequential numbers like #c4 or unpermitted parent IDs). "
        f"If a statement is supported by Parent Section Context, cite the specific retrieved Chunk ID from the permitted whitelist that supplied it.\n"
        f"7. If no permitted chunk supports a claim, omit that claim or output the standard abstention message."
    )
    return prompt
