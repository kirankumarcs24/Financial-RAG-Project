"""Company document PDF processing, table preservation, and selective KV-ER representation.

Reuses ReguLens PDF classification, OCR fallback, table extraction, and
token-splitting helpers without modifying any regulatory pipeline code or
regulatory indexes. All company chunks preserve verbatim extracted text,
exact page numbers, reporting units, fiscal year, and company provenance.
"""

import json
import logging
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import pdfplumber
import pymupdf

from src.company.models import (
    CompanyChunkRecord,
    CompanyDocumentRecord,
    CompanyEntityRelation,
)
from src.ingestion.ocr import run_ocr_on_page
from src.ingestion.page_classifier import detect_page_type
from src.ingestion.table_extractor import (
    extract_tables_from_pdf,
    find_caption_above,
    format_row_records,
    is_valid_table,
)
from src.structure.chunking import count_tokens, split_text_by_tokens

logger = logging.getLogger(__name__)

# Common Indian annual report / filing section headings
_SECTION_PATTERNS = (
    re.compile(r"^(?:part\s+[ivx\d]+\s*[-–—:]\s*)?(management\s+discussion\s+and\s+analysis.*)$", re.IGNORECASE),
    re.compile(r"^(board['’]?s\s+report.*)$", re.IGNORECASE),
    re.compile(r"^(business\s+overview.*)$", re.IGNORECASE),
    re.compile(r"^(risk\s+factors|risk\s+management\s+report.*)$", re.IGNORECASE),
    re.compile(r"^(corporate\s+governance\s+report.*)$", re.IGNORECASE),
    re.compile(r"^(independent\s+auditor['’]?s\s+report.*)$", re.IGNORECASE),
    re.compile(r"^(consolidated\s+balance\s+sheet.*)$", re.IGNORECASE),
    re.compile(r"^(consolidated\s+statement\s+of\s+profit\s+and\s+loss.*)$", re.IGNORECASE),
    re.compile(r"^(consolidated\s+statement\s+of\s+cash\s+flows.*)$", re.IGNORECASE),
    re.compile(r"^(standalone\s+(?:balance\s+sheet|statement\s+of\s+.*))$", re.IGNORECASE),
    re.compile(r"^(notes\s+to\s+(?:the\s+)?(?:consolidated\s+)?financial\s+statements.*)$", re.IGNORECASE),
    re.compile(r"^(\d+(?:\.\d+)?\s+[A-Z][A-Za-z0-9,&/\-\s]{3,70})$"),
)

# Explicit unit / currency patterns (detected only when explicitly stated)
_CURRENCY_UNIT_PATTERNS: Tuple[Tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"(?:₹|INR|Rs\.?)\s*(?:in\s*)?crores?\b|\bcrores?\s*\((?:₹|INR)\)", re.IGNORECASE), "INR", "crore"),
    (re.compile(r"(?:₹|INR|Rs\.?)\s*(?:in\s*)?lakhs?\b", re.IGNORECASE), "INR", "lakh"),
    (re.compile(r"(?:₹|INR|Rs\.?)\s*(?:in\s*)?millions?\b", re.IGNORECASE), "INR", "million"),
    (re.compile(r"(?:\$|USD)\s*(?:in\s*)?millions?\b|\$\s*million\b", re.IGNORECASE), "USD", "million"),
    (re.compile(r"(?:\$|USD)\s*(?:in\s*)?billions?\b", re.IGNORECASE), "USD", "billion"),
)

# Explicit field-value line pattern for quantitative disclosures (never forced on prose)
_EXPLICIT_METRIC_LINE_RE = re.compile(
    r"^\s*([A-Z][A-Za-z0-9\s,&()/\-]{2,60}?)\s*(?::|=|\s-\s)\s*"
    r"((?:₹|INR|Rs\.?|\$|USD)?\s*-?[\d,]+(?:\.\d+)?\s*"
    r"(?:%|crores?|lakhs?|millions?|billions?|times|x)?)\s*$",
    re.IGNORECASE,
)


def classify_company_report_page(
    text: str,
    *,
    page_no: int = 1,
    total_pages: int = 1,
    has_tables: bool = False,
) -> str:
    """Classify an annual report page as 'priority', 'standard', or 'skip_decorative'.

    - 'priority': financial statements, notes, MD&A, business overview, risks,
      auditor reports, and financial tables (indexed in both BM25 & dense search).
    - 'skip_decorative': blank/sparse spreads and AGM notice/proxy/e-voting forms
      with no financial statement content.
    - 'standard': other substantive disclosures (kept in BM25; optionally
      omitted from dense embedding when priority_dense_only=True).
    """
    cleaned = " ".join((text or "").split())
    lower = cleaned.lower()
    words = cleaned.split()

    if len(words) < 18 and not re.search(r"(?:₹|\bINR\b|\d{3,})", cleaned):
        return "skip_decorative"

    # Skip administrative AGM notice, proxy forms, route maps, and e-voting boilerplate even if tables appear
    agm_re = re.compile(
        r"\b(?:"
        r"notice\s+of\s+(?:the\s+)?\d+(?:st|nd|rd|th)?\s+annual\s+general\s+meeting|"
        r"remote\s+e-voting|e-voting\s+instructions|proxy\s+form|form\s+mgt-11|"
        r"attendance\s+slip|route\s+map\s+to\s+the\s+venue|demat\s+account|"
        r"explanatory\s+statement\s+pursuant\s+to\s+section\s+102"
        r")\b",
        re.IGNORECASE,
    )
    if agm_re.search(lower):
        return "skip_decorative"

    # Boilerplate ESG / BRSR / GRI / Attendance / Shareholding tables stay in BM25 ('standard') unless financial statements appear
    core_fin_re = re.compile(
        r"\b(?:"
        r"balance\s+sheet|statement\s+of\s+profit|profit\s+and\s+loss|cash\s+flow|"
        r"management\s+discussion|md&a|risk\s+management|risk\s+factors|"
        r"independent\s+auditor|key\s+audit\s+matters|borrowings|contingent\s+liabilities|"
        r"segment\s+(?:reporting|revenue|results)|capital\s+adequacy|gross\s+npa|net\s+npa"
        r")\b",
        re.IGNORECASE,
    )
    esg_boilerplate_re = re.compile(
        r"\b(?:"
        r"business\s+responsibility\s+and\s+sustainability|brsr|gri\s+content|"
        r"scope\s+[123]\s+emissions|water\s+withdrawal|waste\s+generated|"
        r"shareholding\s+pattern|dematerialisation\s+of\s+shares|attendance\s+at\s+board\s+meetings"
        r")\b",
        re.IGNORECASE,
    )
    if esg_boilerplate_re.search(lower) and not core_fin_re.search(lower):
        return "standard"

    if has_tables:
        return "priority"

    priority_kw_re = re.compile(
        r"\b(?:"
        r"management\s+discussion|md&a|business\s+overview|company\s+overview|"
        r"risk\s+management|risk\s+factors|principal\s+risks|key\s+risks|opportunities\s+and\s+threats|"
        r"independent\s+auditor|auditor['’]?s\s+report|key\s+audit\s+matters|"
        r"balance\s+sheet|statement\s+of\s+profit|profit\s+and\s+loss|cash\s+flow|"
        r"changes\s+in\s+equity|notes\s+forming\s+part|notes\s+to\s+(?:the\s+)?(?:consolidated|standalone)?\s*financial|"
        r"consolidated\s+financial|standalone\s+financial|financial\s+highlights|financial\s+summary|"
        r"key\s+performance|segment\s+(?:reporting|revenue|results)|"
        r"borrowings|contingent\s+liabilities|capital\s+adequacy|crar|"
        r"gross\s+npa|net\s+npa|net\s+interest\s+income|customer\s+deposits|advances|"
        r"chairman['’]?s\s+(?:message|statement|letter)|managing\s+director|ceo['’]?s\s+(?:message|letter)"
        r")\b",
        re.IGNORECASE,
    )
    if priority_kw_re.search(lower):
        return "priority"

    # High quantitative density pages with currency/unit context are likely financial schedules
    num_hits = len(re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", cleaned))
    has_currency_unit = bool(
        re.search(r"(?:₹|\bINR\b|\bcrores?\b|\blakhs?\b|\bmillions?\b|%)", lower)
    )
    if has_currency_unit and num_hits >= 12:
        return "priority"

    # First two cover/contents pages without substantive numbers can be skipped when requested
    if page_no <= 2 and len(words) < 40 and not has_currency_unit:
        return "skip_decorative"
    if "table of contents" in lower and num_hits >= 5 and len(words) < 180:
        return "skip_decorative"

    return "standard"


def detect_currency_and_unit(text: str) -> Tuple[Optional[str], Optional[str]]:
    """Detect explicitly stated currency and monetary unit; never guess if absent."""
    if not text:
        return None, None
    for pattern, currency, unit in _CURRENCY_UNIT_PATTERNS:
        if pattern.search(text):
            return currency, unit
    if "₹" in text or re.search(r"\bINR\b", text):
        return "INR", None
    if "$" in text or re.search(r"\bUSD\b", text):
        return "USD", None
    return None, None


def _is_section_heading(line: str) -> Optional[str]:
    s = line.strip()
    if not s or len(s) > 100 or s.endswith("."):
        return None
    for pat in _SECTION_PATTERNS:
        m = pat.match(s)
        if m:
            return " ".join(m.group(1).split())
    return None


def _format_company_context_header(
    company_name: str,
    symbol: str,
    title: str,
    doc_type: str,
    fiscal_year: str,
    section_path: str,
    page_start: int,
    page_end: int,
    currency: Optional[str] = None,
    unit: Optional[str] = None,
) -> str:
    page_str = f"p. {page_start}" if page_start == page_end else f"pp. {page_start}-{page_end}"
    unit_parts = [p for p in (currency, unit) if p]
    unit_str = f" | Unit: {' '.join(unit_parts)}" if unit_parts else ""
    return (
        f"[Company: {company_name} ({symbol}) | Doc: {title} ({doc_type}) | "
        f"FY: {fiscal_year} | Section: {section_path} | Pages: {page_str}{unit_str}]"
    )


def _format_value_with_unit(raw_val: str, currency: Optional[str], unit: Optional[str]) -> str:
    val = " ".join(raw_val.split())
    if not val:
        return ""
    lower = val.lower()
    has_currency = any(sym in lower for sym in ("₹", "inr", "rs", "$", "usd"))
    has_unit = any(u in lower for u in ("crore", "lakh", "million", "billion", "%"))
    # Avoid attaching currency/unit to pure text notes or percentages
    if "%" in val or not re.search(r"\d", val):
        return val
    prefix = ""
    if currency == "INR" and not has_currency:
        prefix = "₹"
    elif currency == "USD" and not has_currency:
        prefix = "$"
    suffix = f" {unit}" if (unit and not has_unit) else ""
    return f"{prefix}{val}{suffix}".strip()


def extract_kv_er_for_table_row(
    row: Dict[str, str],
    company_name: str,
    symbol: str,
    fiscal_year: str,
    currency: Optional[str] = None,
    unit: Optional[str] = None,
) -> Tuple[List[str], List[CompanyEntityRelation]]:
    """Build grounded Key-Value and Entity-Relation evidence for one table row.

    Preserves exact column headings and row labels without inventing missing cells.
    """
    if not row:
        return [], []

    items = [(str(k).strip(), str(v).strip()) for k, v in row.items() if str(k).strip()]
    if len(items) < 2:
        return [], []

    label_col, row_label = items[0]
    if not row_label:
        # Use any non-empty descriptive label or skip if row has no label
        row_label = label_col

    kv_list: List[str] = []
    er_list: List[CompanyEntityRelation] = []

    for col_name, cell_val in items[1:]:
        if not cell_val or cell_val in ("-", "—", "N/A", "NA"):
            continue
        formatted_val = _format_value_with_unit(cell_val, currency=currency, unit=unit)
        kv_list.append(f"{row_label} ({col_name}) = {formatted_val}")
        er_list.append(
            CompanyEntityRelation(
                company=company_name,
                symbol=symbol,
                relation=f"reported {row_label} ({col_name})",
                value=formatted_val,
                period=col_name if re.search(r"(FY|20\d{2}|Mar|Q\d)", col_name, re.IGNORECASE) else fiscal_year,
                unit=unit,
                currency=currency,
            )
        )

    return kv_list, er_list


def extract_kv_er_for_narrative_block(
    text: str,
    company_name: str,
    symbol: str,
    fiscal_year: str,
    currency: Optional[str] = None,
    unit: Optional[str] = None,
) -> Tuple[List[str], List[CompanyEntityRelation]]:
    """Extract KV-ER evidence ONLY from explicit metric lines; leave prose untouched."""
    kv_list: List[str] = []
    er_list: List[CompanyEntityRelation] = []

    for line in text.splitlines():
        m = _EXPLICIT_METRIC_LINE_RE.match(line)
        if not m:
            continue
        label = " ".join(m.group(1).split())
        raw_val = " ".join(m.group(2).split())
        # Avoid false matches on plain numbered list markers or headings without units/currency
        if len(label) < 3 or re.match(r"^\d+$", label):
            continue
        formatted_val = _format_value_with_unit(raw_val, currency=currency, unit=unit)
        kv_list.append(f"{label} = {formatted_val}")
        er_list.append(
            CompanyEntityRelation(
                company=company_name,
                symbol=symbol,
                relation=f"reported {label}",
                value=formatted_val,
                period=fiscal_year,
                unit=unit,
                currency=currency,
            )
        )

    return kv_list, er_list


def _serialize_kv_er_hybrid(
    context_header: str,
    verbatim_text: str,
    kv_evidence: List[str],
    er_evidence: List[CompanyEntityRelation],
) -> str:
    """Combine structured KV-ER evidence with verbatim extracted text."""
    if not kv_evidence and not er_evidence:
        return f"{context_header}\n\n{verbatim_text}".strip()

    parts = [context_header]
    if kv_evidence:
        parts.append("[Key-Value Evidence]\n" + "\n".join(f"- {kv}" for kv in kv_evidence))
    if er_evidence:
        er_lines = [
            f"- Company: {er.company}; Relation: {er.relation}; Value: {er.value}"
            for er in er_evidence
        ]
        parts.append("[Entity-Relation Evidence]\n" + "\n".join(er_lines))
    parts.append(f"[Original Source Text]\n{verbatim_text}")
    return "\n\n".join(parts).strip()


def _split_words_by_tokens(text: str, max_tokens: int, overlap_tokens: int) -> List[str]:
    """Split an indivisible long line on whitespace boundaries within max_tokens."""
    words = text.split()
    if not words:
        return []
    out: List[str] = []
    idx = 0
    step_back = max(0, min(overlap_tokens, max(1, max_tokens // 4)))
    while idx < len(words):
        curr: List[str] = []
        tok = 0
        j = idx
        while j < len(words):
            wt = max(1, count_tokens(words[j]))
            if curr and tok + wt > max_tokens:
                break
            curr.append(words[j])
            tok += wt
            j += 1
        out.append(" ".join(curr))
        if j >= len(words):
            break
        # Advance with bounded word overlap so we always make forward progress
        next_idx = max(idx + 1, j - min(step_back, max(0, len(curr) - 1)))
        idx = next_idx
    return out


def _split_company_text_safely(
    text: str,
    max_tokens: int = 300,
    overlap_tokens: int = 50,
) -> List[str]:
    """Split text safely at sentence, newline, and word boundaries within max_tokens.

    Guarantees no segment silently stays oversized when punctuation-based sentence
    splitting encounters tabular text, dot-leaders, or long newline-separated lists.
    """
    if not text or not text.strip():
        return []
    initial = split_text_by_tokens(text, max_tokens=max_tokens, overlap_tokens=overlap_tokens)
    final_segments: List[str] = []

    for seg in initial:
        if count_tokens(seg) <= max_tokens:
            final_segments.append(seg)
            continue

        lines = [ln.strip() for ln in seg.splitlines() if ln.strip()]
        if len(lines) <= 1:
            final_segments.extend(_split_words_by_tokens(seg, max_tokens=max_tokens, overlap_tokens=overlap_tokens))
            continue

        curr_lines: List[str] = []
        curr_tok = 0
        for ln in lines:
            ln_tok = count_tokens(ln)
            if ln_tok > max_tokens:
                if curr_lines:
                    final_segments.append("\n".join(curr_lines))
                    curr_lines = []
                    curr_tok = 0
                final_segments.extend(_split_words_by_tokens(ln, max_tokens=max_tokens, overlap_tokens=overlap_tokens))
                continue
            if curr_lines and curr_tok + ln_tok > max_tokens:
                final_segments.append("\n".join(curr_lines))
                ov_lines: List[str] = []
                ov_tok = 0
                for prev in reversed(curr_lines):
                    pt = count_tokens(prev)
                    if ov_tok + pt <= overlap_tokens:
                        ov_lines.insert(0, prev)
                        ov_tok += pt
                    else:
                        break
                curr_lines = ov_lines + [ln]
                curr_tok = sum(count_tokens(x) for x in curr_lines)
            else:
                curr_lines.append(ln)
                curr_tok += ln_tok
        if curr_lines:
            final_segments.append("\n".join(curr_lines))

    return [s for s in final_segments if s.strip()]


def build_compact_embed_text(
    context_header: str,
    verbatim_text: str,
    kv_evidence: Optional[List[str]] = None,
    max_tokens: int = 360,
) -> str:
    """Build compact embedding input targeting <= max_tokens while keeping payload lossless.

    Keeps section/company/year context + verbatim text + non-redundant KV summaries,
    omitting verbose repeated Entity-Relation prose that triples table token counts.
    """
    header = " ".join((context_header or "").split())
    body = (verbatim_text or "").strip()
    base = f"{header}\n\n{body}".strip() if header else body

    if kv_evidence:
        kv_lines: List[str] = []
        cur_tokens = count_tokens(base)
        for kv in kv_evidence:
            kv_clean = " ".join(kv.split())
            if not kv_clean:
                continue
            kv_tok = count_tokens(kv_clean) + 1
            if cur_tokens + kv_tok <= max_tokens:
                kv_lines.append(kv_clean)
                cur_tokens += kv_tok
            else:
                break
        if kv_lines:
            base = f"{base}\nKV: " + "; ".join(kv_lines)

    if count_tokens(base) <= max_tokens:
        return base

    # Trim cleanly at line/word boundaries so embedding text never exceeds max_tokens
    h_tok = count_tokens(header) + 2 if header else 0
    body_budget = max(40, max_tokens - h_tok)
    body_slices = _split_company_text_safely(body, max_tokens=body_budget, overlap_tokens=0)
    trimmed_body = body_slices[0] if body_slices else body
    result = f"{header}\n\n{trimmed_body}".strip() if header else trimmed_body
    if count_tokens(result) <= max_tokens:
        return result

    words = result.split()
    kept: List[str] = []
    tot = 0
    for w in words:
        wt = max(1, count_tokens(w))
        if kept and tot + wt > max_tokens:
            break
        kept.append(w)
        tot += wt
    return " ".join(kept)


def _group_table_rows_within_budget(
    caption: Optional[str],
    rows: List[Dict[str, str]],
    unit_hint: Optional[str] = None,
    max_rows: int = 4,
    max_text_tokens: int = 280,
) -> List[List[Dict[str, str]]]:
    """Group table rows (up to max_rows) so each child table slice fits embedding budget."""
    if not rows:
        return []
    groups: List[List[Dict[str, str]]] = []
    curr: List[Dict[str, str]] = []
    for row in rows:
        candidate = curr + [row]
        if curr and (
            len(candidate) > max_rows
            or count_tokens(_table_to_verbatim_text(caption, candidate, unit_hint=unit_hint)) > max_text_tokens
        ):
            groups.append(curr)
            curr = [row]
        else:
            curr = candidate
    if curr:
        groups.append(curr)
    return groups


def _table_to_verbatim_text(
    caption: Optional[str],
    rows: List[Dict[str, str]],
    unit_hint: Optional[str] = None,
) -> str:
    """Serialize extracted table rows preserving column headers and row labels verbatim."""
    lines: List[str] = []
    if caption:
        lines.append(f"Table: {caption}")
    if unit_hint:
        lines.append(f"Reported Unit: {unit_hint}")
    if not rows:
        return "\n".join(lines)

    headers = list(rows[0].keys())
    lines.append("Columns: " + " | ".join(headers))
    for row in rows:
        row_cells = [f"{h}: {row.get(h, '')}" for h in headers]
        lines.append(" | ".join(row_cells))
    return "\n".join(lines)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:40] or "company_doc"


def extract_tables_from_pdf_range(
    pdf_path: Union[str, Path],
    *,
    start_page: int = 1,
    end_page: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Extract valid tables across an explicit 1-based inclusive PDF page range."""
    if start_page <= 1:
        return extract_tables_from_pdf(pdf_path, max_pages=end_page)

    path_obj = Path(pdf_path)
    if not path_obj.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    extracted_tables: List[Dict[str, Any]] = []
    start_idx = max(0, int(start_page) - 1)
    with pdfplumber.open(path_obj) as pdf:
        pages_slice = pdf.pages[start_idx:end_page] if end_page is not None else pdf.pages[start_idx:]
        for page_no, page in enumerate(pages_slice, start=start_idx + 1):
            try:
                tables = page.find_tables()
            except Exception:
                continue
            for tbl in tables:
                raw_data = tbl.extract()
                if not is_valid_table(raw_data):
                    continue
                caption = find_caption_above(page, tbl.bbox)
                row_records = format_row_records(raw_data)
                extracted_tables.append({
                    "page_no": page_no,
                    "caption": caption,
                    "rows": row_records,
                })
    return extracted_tables


def process_company_pages(
    pages: List[Dict[str, Any]],
    tables: List[Dict[str, Any]],
    *,
    symbol: str,
    company_name: str,
    title: str,
    doc_type: str = "Annual Report",
    fiscal_year: str = "FY2025",
    reporting_period: Optional[str] = None,
    doc_id: Optional[str] = None,
    file_path: Optional[str] = None,
    source_name: Optional[str] = None,
    source_url: Optional[str] = None,
    chunk_size: int = 480,
    chunk_overlap: int = 60,
    embed_max_tokens: int = 360,
    parent_offset: int = 0,
    child_offset: int = 0,
    skip_decorative: bool = False,
    priority_dense_only: bool = False,
) -> Tuple[CompanyDocumentRecord, List[CompanyChunkRecord]]:
    """Transform extracted company pages & tables into parent/child chunks with selective KV-ER."""
    norm_symbol = symbol.strip().upper()
    rep_period = reporting_period or f"Fiscal Year {fiscal_year}"
    resolved_doc_id = doc_id or f"{norm_symbol.lower()}_{_slugify(fiscal_year)}_{_slugify(title)}"
    resolved_source = source_name or f"{company_name} — {title}"

    doc_record = CompanyDocumentRecord(
        doc_id=resolved_doc_id,
        symbol=norm_symbol,
        title=title,
        doc_type=doc_type,
        fiscal_year=fiscal_year,
        reporting_period=rep_period,
        file_path=file_path,
        source_name=resolved_source,
        document_reference=f"{title} ({fiscal_year})",
        source_url=source_url,
    )

    table_pages = {int(t.get("page_no", 0)) for t in tables if t.get("rows")}
    total_pages_hint = len(pages)
    page_tiers: Dict[int, str] = {}
    filtered_pages: List[Dict[str, Any]] = []
    for page in pages:
        pno = int(page["page_no"])
        text = page.get("text") or ""
        tier = classify_company_report_page(
            text,
            page_no=pno,
            total_pages=total_pages_hint,
            has_tables=(pno in table_pages),
        )
        page_tiers[pno] = tier
        if skip_decorative and tier == "skip_decorative":
            continue
        filtered_pages.append(page)

    # Group text into logical sections across retained pages
    sections: List[Dict[str, Any]] = []
    current_section: Dict[str, Any] = {
        "title": "General Overview",
        "page_start": filtered_pages[0]["page_no"] if filtered_pages else 1,
        "page_end": filtered_pages[0]["page_no"] if filtered_pages else 1,
        "lines": [],
    }

    for page in filtered_pages:
        pno = int(page["page_no"])
        text = page.get("text") or ""
        if not text.strip():
            continue
        if priority_dense_only and current_section["lines"]:
            prev_tier = page_tiers.get(int(current_section["page_end"]), "standard")
            curr_tier = page_tiers.get(pno, "standard")
            if prev_tier != curr_tier:
                sections.append(current_section)
                current_section = {
                    "title": f"{current_section['title']} (cont.)" if curr_tier == prev_tier else f"Report Disclosures (Page {pno})",
                    "page_start": pno,
                    "page_end": pno,
                    "lines": [],
                }
        for raw_line in text.splitlines():
            s = raw_line.strip()
            if not s:
                continue
            # Strip standalone footer page numbers
            if re.fullmatch(r"\d{1,4}", s):
                continue
            heading = _is_section_heading(s)
            if heading and len(current_section["lines"]) >= 2:
                sections.append(current_section)
                current_section = {
                    "title": heading,
                    "page_start": pno,
                    "page_end": pno,
                    "lines": [],
                }
            elif heading and not current_section["lines"]:
                current_section["title"] = heading
                current_section["page_start"] = pno
                current_section["page_end"] = pno
            else:
                current_section["lines"].append(s)
                current_section["page_end"] = pno

    if current_section["lines"]:
        sections.append(current_section)

    page_text_by_no = {int(p["page_no"]): (p.get("text") or "") for p in pages}
    chunks: List[CompanyChunkRecord] = []
    parent_counter = max(0, int(parent_offset))
    child_counter = max(0, int(child_offset))

    def _base_meta(
        section_path: str,
        chunk_type: str,
        currency: Optional[str],
        unit: Optional[str],
        *,
        page_priority: str = "priority",
        skip_dense: bool = False,
    ) -> Dict[str, Any]:
        return {
            "symbol": norm_symbol,
            "company_name": company_name,
            "doc_id": resolved_doc_id,
            "doc_type": doc_type,
            "fiscal_year": fiscal_year,
            "reporting_period": rep_period,
            "section_path": section_path,
            "chunk_type": chunk_type,
            "currency": currency,
            "unit": unit,
            "source_name": resolved_source,
            "document_reference": doc_record.document_reference,
            "source_url": source_url,
            "status": "active",
            "page_priority": page_priority,
            "skip_dense": skip_dense,
        }

    # 1. Process narrative sections into parent + child chunks
    for sec in sections:
        sec_text = "\n".join(sec["lines"]).strip()
        if not sec_text:
            continue
        sec_path = sec["title"]
        p_start, p_end = sec["page_start"], sec["page_end"]
        currency, unit = detect_currency_and_unit(sec_text)
        sec_has_priority = any(
            page_tiers.get(p) == "priority" for p in range(p_start, p_end + 1)
        )
        sec_priority = "priority" if sec_has_priority else "standard"
        sec_skip_dense = bool(priority_dense_only and not sec_has_priority)

        parent_counter += 1
        parent_id = f"{resolved_doc_id}#p{parent_counter}"
        parent_header = _format_company_context_header(
            company_name, norm_symbol, title, doc_type, fiscal_year, sec_path, p_start, p_end, currency, unit
        )
        chunks.append(
            CompanyChunkRecord(
                chunk_id=parent_id,
                parent_chunk_id=None,
                doc_id=resolved_doc_id,
                symbol=norm_symbol,
                company_name=company_name,
                title=title,
                doc_type=doc_type,
                fiscal_year=fiscal_year,
                reporting_period=rep_period,
                section_path=sec_path,
                page_start=p_start,
                page_end=p_end,
                chunk_type="section_parent",
                is_parent=True,
                text=sec_text,
                context_header=parent_header,
                full_content=f"{parent_header}\n\n{sec_text}",
                currency=currency,
                unit=unit,
                token_count=count_tokens(sec_text),
                source_name=resolved_source,
                document_reference=doc_record.document_reference,
                source_url=source_url,
                metadata=_base_meta(
                    sec_path,
                    "section_parent",
                    currency,
                    unit,
                    page_priority=sec_priority,
                    skip_dense=False,
                ),
            )
        )

        sub_texts = _split_company_text_safely(sec_text, max_tokens=chunk_size, overlap_tokens=chunk_overlap)
        for part_idx, sub in enumerate(sub_texts, start=1):
            child_counter += 1
            cid = f"{resolved_doc_id}#c{child_counter}"
            sub_path = sec_path if len(sub_texts) == 1 else f"{sec_path} [Part {part_idx}]"
            sub_cur, sub_unit = detect_currency_and_unit(sub)
            eff_cur = sub_cur or currency
            eff_unit = sub_unit or unit
            kv_ev, er_ev = extract_kv_er_for_narrative_block(
                sub, company_name=company_name, symbol=norm_symbol, fiscal_year=fiscal_year, currency=eff_cur, unit=eff_unit
            )
            header = _format_company_context_header(
                company_name, norm_symbol, title, doc_type, fiscal_year, sub_path, p_start, p_end, eff_cur, eff_unit
            )
            hybrid_text = _serialize_kv_er_hybrid(header, sub, kv_ev, er_ev)
            compact_embed = build_compact_embed_text(header, sub, kv_ev, max_tokens=embed_max_tokens)
            chunks.append(
                CompanyChunkRecord(
                    chunk_id=cid,
                    parent_chunk_id=parent_id,
                    doc_id=resolved_doc_id,
                    symbol=norm_symbol,
                    company_name=company_name,
                    title=title,
                    doc_type=doc_type,
                    fiscal_year=fiscal_year,
                    reporting_period=rep_period,
                    section_path=sub_path,
                    page_start=p_start,
                    page_end=p_end,
                    chunk_type="narrative",
                    is_parent=False,
                    text=sub,
                    context_header=header,
                    full_content=hybrid_text,
                    embed_text=compact_embed,
                    kv_evidence=kv_ev,
                    er_evidence=er_ev,
                    currency=eff_cur,
                    unit=eff_unit,
                    token_count=count_tokens(hybrid_text),
                    source_name=resolved_source,
                    document_reference=doc_record.document_reference,
                    source_url=source_url,
                    metadata=_base_meta(
                        sub_path,
                        "narrative",
                        eff_cur,
                        eff_unit,
                        page_priority=sec_priority,
                        skip_dense=sec_skip_dense,
                    ),
                )
            )

    # 2. Process extracted financial/disclosure tables preserving headers, rows, units & KV-ER
    for tbl_idx, tbl in enumerate(tables, start=1):
        pno = int(tbl.get("page_no", 1))
        caption = tbl.get("caption")
        rows = tbl.get("rows") or []
        if not rows:
            continue

        page_ctx = page_text_by_no.get(pno, "")
        unit_probe_text = f"{caption or ''} {' '.join(rows[0].keys())} {page_ctx[:400]}"
        t_currency, t_unit = detect_currency_and_unit(unit_probe_text)
        unit_label = " ".join(p for p in (t_currency, t_unit) if p) or None

        tbl_sec_path = caption or f"Financial Table {tbl_idx} (Page {pno})"
        tbl_verbatim = _table_to_verbatim_text(caption, rows, unit_hint=unit_label)
        tbl_page_tier = page_tiers.get(pno, "priority")
        if skip_decorative and tbl_page_tier == "skip_decorative":
            continue
        tbl_skip_dense = bool(priority_dense_only and tbl_page_tier != "priority")

        # Parent table container chunk (holds full table for context expansion)
        parent_counter += 1
        t_parent_id = f"{resolved_doc_id}#tp{parent_counter}"
        t_parent_header = _format_company_context_header(
            company_name, norm_symbol, title, doc_type, fiscal_year, tbl_sec_path, pno, pno, t_currency, t_unit
        )
        chunks.append(
            CompanyChunkRecord(
                chunk_id=t_parent_id,
                parent_chunk_id=None,
                doc_id=resolved_doc_id,
                symbol=norm_symbol,
                company_name=company_name,
                title=title,
                doc_type=doc_type,
                fiscal_year=fiscal_year,
                reporting_period=rep_period,
                section_path=tbl_sec_path,
                page_start=pno,
                page_end=pno,
                chunk_type="section_parent",
                is_parent=True,
                text=tbl_verbatim,
                context_header=t_parent_header,
                full_content=f"{t_parent_header}\n\n{tbl_verbatim}",
                currency=t_currency,
                unit=t_unit,
                token_count=count_tokens(tbl_verbatim),
                source_name=resolved_source,
                document_reference=doc_record.document_reference,
                source_url=source_url,
                metadata=_base_meta(
                    tbl_sec_path,
                    "section_parent",
                    t_currency,
                    t_unit,
                    page_priority=tbl_page_tier,
                    skip_dense=False,
                ),
            )
        )

        # Child table chunks grouped adaptively (up to 4 rows) preserving full KV-ER while capping embed_text
        row_groups = _group_table_rows_within_budget(
            caption,
            rows,
            unit_hint=unit_label,
            max_rows=4,
            max_text_tokens=max(140, embed_max_tokens - 90),
        )
        for row_slice in row_groups:
            child_counter += 1
            tc_id = f"{resolved_doc_id}#t{child_counter}"
            slice_verbatim = _table_to_verbatim_text(caption, row_slice, unit_hint=unit_label)

            kv_all: List[str] = []
            er_all: List[CompanyEntityRelation] = []
            for r in row_slice:
                r_kv, r_er = extract_kv_er_for_table_row(
                    r,
                    company_name=company_name,
                    symbol=norm_symbol,
                    fiscal_year=fiscal_year,
                    currency=t_currency,
                    unit=t_unit,
                )
                kv_all.extend(r_kv)
                er_all.extend(r_er)

            header = _format_company_context_header(
                company_name, norm_symbol, title, doc_type, fiscal_year, tbl_sec_path, pno, pno, t_currency, t_unit
            )
            hybrid_table = _serialize_kv_er_hybrid(header, slice_verbatim, kv_all, er_all)
            compact_table_embed = build_compact_embed_text(header, slice_verbatim, kv_all, max_tokens=embed_max_tokens)
            chunks.append(
                CompanyChunkRecord(
                    chunk_id=tc_id,
                    parent_chunk_id=t_parent_id,
                    doc_id=resolved_doc_id,
                    symbol=norm_symbol,
                    company_name=company_name,
                    title=title,
                    doc_type=doc_type,
                    fiscal_year=fiscal_year,
                    reporting_period=rep_period,
                    section_path=tbl_sec_path,
                    page_start=pno,
                    page_end=pno,
                    chunk_type="table",
                    is_parent=False,
                    text=slice_verbatim,
                    context_header=header,
                    full_content=hybrid_table,
                    embed_text=compact_table_embed,
                    kv_evidence=kv_all,
                    er_evidence=er_all,
                    currency=t_currency,
                    unit=t_unit,
                    token_count=count_tokens(hybrid_table),
                    source_name=resolved_source,
                    document_reference=doc_record.document_reference,
                    source_url=source_url,
                    metadata=_base_meta(
                        tbl_sec_path,
                        "table",
                        t_currency,
                        t_unit,
                        page_priority=tbl_page_tier,
                        skip_dense=tbl_skip_dense,
                    ),
                )
            )

    return doc_record, chunks


def process_company_pdf(
    pdf_path: Union[str, Path],
    *,
    symbol: str,
    company_name: str,
    title: Optional[str] = None,
    doc_type: str = "Annual Report",
    fiscal_year: str = "FY2025",
    reporting_period: Optional[str] = None,
    doc_id: Optional[str] = None,
    source_name: Optional[str] = None,
    source_url: Optional[str] = None,
    max_pages: Optional[int] = None,
    start_page: int = 1,
    parent_offset: int = 0,
    child_offset: int = 0,
    ocr_fn: Optional[Callable[[Any], Tuple[str, str]]] = None,
    chunk_size: int = 480,
    chunk_overlap: int = 60,
    embed_max_tokens: int = 360,
    skip_decorative: bool = False,
    priority_dense_only: bool = False,
) -> Tuple[CompanyDocumentRecord, List[CompanyChunkRecord], Dict[str, Any]]:
    """Extract text (with OCR fallback) and tables from a company PDF into chunks.

    Supports resumable range processing via 1-based `start_page` and chunk ID offsets.

    Raises:
        FileNotFoundError: If pdf_path does not exist.
        ValueError: If the file cannot be opened or parsed as a valid PDF.
    """
    path_obj = Path(pdf_path)
    if not path_obj.exists() or not path_obj.is_file():
        raise FileNotFoundError(f"Company PDF not found: {pdf_path}")

    try:
        doc = pymupdf.open(path_obj)
    except Exception as exc:
        raise ValueError(f"Unreadable or corrupted PDF '{pdf_path}': {exc}") from exc

    total_pages = len(doc)
    if total_pages == 0:
        doc.close()
        raise ValueError(f"PDF '{pdf_path}' has 0 pages.")

    start_idx = max(0, int(start_page) - 1)
    if start_idx >= total_pages:
        doc.close()
        raise ValueError(f"start_page ({start_page}) exceeds PDF length ({total_pages}).")

    end_page_no = total_pages if max_pages is None else min(start_idx + max_pages, total_pages)
    pages: List[Dict[str, Any]] = []
    ocr_pages = 0
    needs_ocr_pages = 0
    active_ocr_fn = ocr_fn if ocr_fn is not None else run_ocr_on_page

    try:
        for idx in range(start_idx, end_page_no):
            page = doc[idx]
            page_no = idx + 1
            ptype = detect_page_type(page)
            if ptype == "text":
                text = page.get_text("text") or ""
                final_type = "text"
            else:
                ocr_text, final_type = active_ocr_fn(page)
                text = ocr_text
                if final_type == "scanned":
                    ocr_pages += 1
                elif final_type == "needs_ocr":
                    needs_ocr_pages += 1

            pages.append({
                "page_no": page_no,
                "type": final_type,
                "text": text,
            })
    finally:
        doc.close()

    try:
        tables = extract_tables_from_pdf_range(
            path_obj,
            start_page=start_idx + 1,
            end_page=end_page_no,
        )
    except Exception as exc:
        logger.warning("Table extraction skipped/partial for %s: %s", pdf_path, exc)
        tables = []

    resolved_title = title or path_obj.stem.replace("_", " ").strip()
    doc_record, chunks = process_company_pages(
        pages=pages,
        tables=tables,
        symbol=symbol,
        company_name=company_name,
        title=resolved_title,
        doc_type=doc_type,
        fiscal_year=fiscal_year,
        reporting_period=reporting_period,
        doc_id=doc_id,
        file_path=str(path_obj),
        source_name=source_name,
        source_url=source_url,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        embed_max_tokens=embed_max_tokens,
        parent_offset=parent_offset,
        child_offset=child_offset,
        skip_decorative=skip_decorative,
        priority_dense_only=priority_dense_only,
    )

    bm25_pages_set = set()
    dense_pages_set = set()
    for c in chunks:
        if c.is_parent:
            continue
        p_rng = range(max(1, c.page_start), max(c.page_start, c.page_end) + 1)
        bm25_pages_set.update(p_rng)
        if not c.metadata.get("skip_dense"):
            dense_pages_set.update(p_rng)

    skipped_decorative_pages = 0
    if skip_decorative:
        tbl_pgs = {int(t.get("page_no", 0)) for t in tables if t.get("rows")}
        skipped_decorative_pages = sum(
            1
            for p in pages
            if classify_company_report_page(
                p.get("text") or "",
                page_no=int(p["page_no"]),
                total_pages=len(pages),
                has_tables=(int(p["page_no"]) in tbl_pgs),
            )
            == "skip_decorative"
        )

    stats = {
        "total_pages": total_pages,
        "start_page": start_idx + 1,
        "end_page": end_page_no,
        "pages_processed": max(0, end_page_no - start_idx),
        "tables_extracted": len(tables),
        "ocr_pages": ocr_pages,
        "needs_ocr_pages": needs_ocr_pages,
        "parent_chunks": sum(1 for c in chunks if c.is_parent),
        "child_chunks": sum(1 for c in chunks if not c.is_parent),
        "bm25_pages_indexed": len(bm25_pages_set),
        "dense_pages_indexed": len(dense_pages_set),
        "skipped_decorative_pages": skipped_decorative_pages,
    }
    return doc_record, chunks, stats


def save_company_processed_chunks(
    doc_record: CompanyDocumentRecord,
    chunks: List[CompanyChunkRecord],
    output_dir: Union[str, Path],
) -> Path:
    """Persist processed company chunks JSON under data/company/processed/."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{doc_record.doc_id}_chunks.json"
    payload = {
        "document": doc_record.model_dump(),
        "total_chunks": len(chunks),
        "chunks": [c.model_dump() for c in chunks],
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_path
