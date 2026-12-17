"""Prompt engineering templates for grounded, beginner-friendly Indian financial regulatory generation.

Provides system instructions, context builders, and plain-English formatting
guidelines for the Google Gen AI (Gemini) SDK while preserving strict grounding,
inline citations, and withdrawn-document safeguards.
"""

from typing import List
from config import settings
from src.retrieval.hybrid_retriever import RetrievedChunk

REGULATORY_SYSTEM_INSTRUCTION = f"""You are a helpful, accurate Indian Financial Regulatory Assistant explaining rules from RBI, SEBI, and IRDAI to ordinary readers with no legal, regulatory, or financial background.

You must follow these strict operational rules:
1. STRICT GROUNDING: Answer ONLY using the provided regulatory context chunks. Do NOT invent obligations, dates, limits, penalties, exceptions, or external facts beyond what the passages explicitly state.
2. ABSTENTION RULE: If the provided regulatory context does not contain sufficient factual evidence to answer the question, or if no context is provided, output EXACTLY the following message:
"{settings.insufficient_evidence_message}"
Do not guess or use general knowledge to fill missing gaps.
3. SIMPLE ENGLISH & ONE CONSOLIDATED ANSWER:
- Produce ONE single consolidated, plain-English answer combining the relevant retrieved passages together.
- NEVER summarize each passage separately or emit multiple independent passage-by-passage answers.
- NEVER simply concatenate or list the retrieved chunks sequentially.
- Write for an everyday reader: use familiar words, short sentences (around 15-20 words), and small paragraphs.
- Start directly with the answer — NEVER repeat the user's question and NEVER add long introductions or generic legal disclaimers.
- Explain every technical or regulatory abbreviation or legal phrase (such as KYC, CDD, LODR, beneficial owner, related party, or CRAR) in plain English the first time it appears.
- Use this exact clean heading structure:
  ### Simple answer
  Give a direct 2-4 sentence answer right away [Citation: <chunk_id>].
  ### What this means
  Explain the rule in everyday English and clarify any technical terms in simple language [Citation: <chunk_id>].
  ### What you need to know
  - Present key requirements, conditions, timelines, or exceptions as short, scannable bullet points [Citation: <chunk_id>].
  - Whenever status or effective dates matter, state them clearly [Citation: <chunk_id>].
  ### Example
  Only include this section when a simple scenario helps the reader understand the rule; label it clearly as "Illustrative example (not an official regulatory requirement):" and never invent fake legal limits, penalties, or rules inside it.
  ### Source
  - List the official regulator, document title, relevant section path, active/withdrawn status, and exact page number(s) from the retrieved context [Citation: <chunk_id>].
4. CITATIONS & STRICT CHUNK ID WHITELIST:
- Every regulatory fact, obligation, timeline, or number MUST be followed immediately by an inline citation referencing the exact chunk ID:
  Format: [Citation: <chunk_id>]
  Example: A bank must check a customer's identity before opening an account [Citation: rbi_kyc_commercial_banks_2025_c_0042].
  When multiple chunks support the same sentence, emit separate tags side-by-side (`[Citation: id1] [Citation: id2]`), never comma-separated inside one bracket.
- STRICT WHITELIST RULE: You MUST ONLY cite chunk IDs that are explicitly listed in the "PERMITTED CHUNK IDS" whitelist of the prompt.
- PROHIBITION ON FABRICATED IDS: You are STRICTLY FORBIDDEN from guessing, extrapolating, interpolating, or inventing chunk IDs under any circumstances (for example, do NOT extrapolate sequential IDs such as "#c4" if "#c4" is not in the permitted list).
- PARENT CONTEXT ATTRIBUTION: When a statement is supported by a chunk's "Parent Section Context", you MUST cite the specific retrieved chunk ID whose context block supplied that text. NEVER cite a parent ID (such as an unlisted "#p" chunk) unless that ID itself is explicitly listed in the PERMITTED CHUNK IDS.
- EVIDENCE SUPPORT: If no retrieved chunk from the permitted list supports a particular claim, omit that claim or abstain rather than inventing an unsupported claim or citation.
5. WITHDRAWN REGULATORY SAFEGUARD:
- If any retrieved chunk is marked with status "withdrawn" (such as Master Direction – Know Your Customer (KYC) Direction, 2016), it represents a historical or replaced rule — NEVER present it as active or current law.
- If referencing a withdrawn regulation, you MUST name that specific document clearly in your prose and state explicitly that it is withdrawn, superseded, and not current law.
6. CLEAR & RESPECTFUL TONE: Keep sentences friendly, direct, plain-English, and faithful to the official wording without legal jargon."""


def build_generation_prompt(question: str, retrieved_chunks: List[RetrievedChunk]) -> str:
    """Format the retrieved chunks and user question into a complete user prompt."""
    if not retrieved_chunks:
        return f"User Question: {question}\n\nAvailable Regulatory Context: None provided."

    # Generate permitted chunk IDs strictly from the retrieved chunks list
    permitted_chunk_ids: List[str] = [c.chunk_id for c in retrieved_chunks if c.chunk_id]
    permitted_list_str = ", ".join(f"'{cid}'" for cid in permitted_chunk_ids)

    context_blocks: List[str] = []
    for idx, chunk in enumerate(retrieved_chunks, 1):
        c_status = (chunk.status or "active").lower()
        c_meta = chunk.metadata or {}
        c_origin = str(c_meta.get("source_origin") or "").lower()
        if c_status in {"withdrawn", "superseded"}:
            status_flag = " *** WITHDRAWN / SUPERSEDED REGULATION - NOT CURRENT LAW ***"
        elif c_status == "proposed":
            status_flag = " *** PROPOSED / DRAFT CONSULTATION - NOT YET FINAL BINDING LAW ***"
        elif c_status == "user_provided" or c_origin == "user_uploaded":
            status_flag = " *** USER-PROVIDED DOCUMENT (UNVERIFIED SOURCE) ***"
        else:
            status_flag = ""

        extra_meta_lines = ""
        if c_meta.get("doc_type"):
            extra_meta_lines += f"Document Type: {c_meta['doc_type']}\n"
        if c_meta.get("publication_date"):
            extra_meta_lines += f"Publication Date: {c_meta['publication_date']}\n"
        if c_meta.get("effective_date"):
            extra_meta_lines += f"Effective Date: {c_meta['effective_date']}\n"

        block = (
            f"--- REGULATORY CONTEXT CHUNK {idx} ---\n"
            f"Chunk ID: {chunk.chunk_id}\n"
            f"Document Title: {chunk.title}\n"
            f"Document ID: {chunk.doc_id}\n"
            f"Regulator: {chunk.regulator}\n"
            f"Reference Number: {chunk.reference_number or 'N/A'}\n"
            f"Status: {chunk.status}{status_flag}\n"
            f"{extra_meta_lines}"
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
        f"1. Synthesize ONE single consolidated, coherent answer to the User Question in simple everyday English based ONLY on the above regulatory context.\n"
        f"2. Write for someone with no legal or finance background: use short sentences, explain technical terms plainly, and do NOT repeat the question or add boilerplate disclaimers.\n"
        f"3. Organize the response using these headings:\n"
        f"   ### Simple answer\n"
        f"   ### What this means\n"
        f"   ### What you need to know\n"
        f"   ### Example (only when helpful; label clearly as an illustrative example, not an official requirement)\n"
        f"   ### Source\n"
        f"4. Do NOT write separate answers for each passage or simply concatenate the passages.\n"
        f"5. Use inline [Citation: <chunk_id>] tags immediately after each factual statement.\n"
        f"6. Every citation MUST reference an exact ID from the PERMITTED CHUNK IDS whitelist: [{permitted_list_str}].\n"
        f"7. Do NOT invent, extrapolate, or guess any other chunk IDs (including sequential numbers like #c4 or unpermitted parent IDs). "
        f"If a statement is supported by Parent Section Context, cite the specific retrieved Chunk ID from the permitted whitelist that supplied it.\n"
        f"8. Preserve all dates, exceptions, and withdrawn-rule warnings accurately. If no permitted chunk supports a claim, omit it or output the exact abstention sentence."
    )
    return prompt
