"""Document hierarchy extraction module for Indian financial regulations.

Parses cleaned English regulatory text into structured hierarchical trees:
Document -> Preamble / Chapter / Part / Annexure -> Section / Regulation / Paragraph -> Clause -> Sub-clause.
Implements domain-specific heading pattern matching for RBI, SEBI, and IRDAI.
"""

from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)


@dataclass
class HierarchyNode:
    """Represents a structural node in the regulatory document tree."""

    node_id: str
    parent_id: Optional[str]
    level: str
    number: Optional[str]
    title: Optional[str]
    text: str = ""
    page_start: int = 1
    page_end: int = 1
    section_path: str = ""
    children: List["HierarchyNode"] = field(default_factory=list)
    _text_lines: List[str] = field(default_factory=list, repr=False)

    def finalize(self) -> None:
        """Consolidate internal text lines and recursively finalize children."""
        self.text = "\n".join(self._text_lines).strip()
        for child in self.children:
            child.finalize()

    def to_dict(self) -> Dict[str, Any]:
        """Convert node and its subtree to serializable dictionary."""
        return {
            "node_id": self.node_id,
            "parent_id": self.parent_id,
            "level": self.level,
            "number": self.number,
            "title": self.title,
            "section_path": self.section_path,
            "text": self.text,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "children": [child.to_dict() for child in self.children],
        }


# ============================================================================
# Title and Noise Cleaning Utilities
# ============================================================================


def clean_title(title: Optional[str]) -> Optional[str]:
    """Clean heading titles by removing trailing footnote markers, outer quotes, and noise.

    Examples:
        "Uniform Listing Agreement3" -> "Uniform Listing Agreement"
        "7“Controlling ownership interest”" -> "Controlling ownership interest"
        "“Control”" -> "Control"
    """
    if not title:
        return None
    t = title.strip()
    # Strip leading footnote numbers glued to quotes/words e.g. "7“Controlling..." -> "“Controlling..."
    t = re.sub(r"^\d{1,2}(?=[“\"'‘A-Za-z])", "", t).strip()
    # Strip trailing footnote digits attached to words e.g. "Agreement3" -> "Agreement"
    t = re.sub(r"(?<=[a-zA-Z])\d{1,2}$", "", t).strip()
    # Strip outer quotes so definition titles are clean canonical terms
    t = t.strip("“”\"'‘’").strip()
    # Strip trailing punctuation colons / dashes
    t = re.sub(r"\s*[-–—:]\s*$", "", t).strip()
    return t or None


def strip_leading_footnote_digit(text: str) -> str:
    """Remove identifiable footnote superscript digits glued to letters or quotes.

    Narrowly scoped: only removes 1-2 digits immediately followed by an opening quote or
    letter without intervening whitespace, preserving ordinary text starting with numbers
    (e.g., '10 percent of the shares...', '24 hours notice...').

    Examples:
        '7“Controlling ownership interest”' -> '“Controlling ownership interest”'
        '2The Frequently Asked Questions' -> 'The Frequently Asked Questions'
        '10 percent of shares' -> '10 percent of shares'
    """
    if not text:
        return text
    return re.sub(r"^\d{1,2}(?=[“\"'‘A-Za-z])", "", text)


def is_footnote_line(line: str) -> bool:
    """Identify page-bottom regulatory footnote lines.

    Matches patterns like '1 Amended vide circular...', '2 Substituted vide...', etc.
    """
    s = line.strip()
    if not s:
        return False
    if re.match(
        r"^\d{1,2}\s+(Amended|Inserted|Substituted|Omitted|Deleted|Modified|Refer|Vide|Circular)\b",
        s,
        re.IGNORECASE,
    ):
        return True
    if re.match(r"^\d{1,2}\s+vide\s+circular\b", s, re.IGNORECASE):
        return True
    return False


def is_noise_line(line: str, next_line: Optional[str] = None) -> bool:
    """Identify layout headers, footers, bare page numbers, dot leaders, and footnotes.

    Args:
        line: Stripped text line.
        next_line: Optional subsequent line to detect multiline TOC dot leaders.

    Returns:
        True if the line is layout noise to be skipped during structural parsing.
    """
    s = line.strip()
    if not s:
        return True
    # Standalone bare page numbers: "18", "4", etc.
    if re.match(r"^\d{1,4}$", s):
        return True
    # SEBI running page headers: "Page X of Y"
    if re.match(r"^Page\s+\d+\s+of\s+\d+$", s, re.IGNORECASE):
        return True
    # Table of contents dot leaders e.g. "Chapter I ............. 4"
    if re.search(r"\.{4,}\s*\d+$", s):
        return True
    # Multiline Table of Contents wrapping line ending into next line's dot leaders
    if next_line and re.search(r"\.{4,}\s*\d+$", next_line.strip()):
        return True
    # Page-bottom editorial footnotes
    if is_footnote_line(s):
        return True
    return False


def is_dangling_continuation(prev_line: Optional[str]) -> bool:
    """Check if the preceding line ended with a connective word indicating sentence wrapping.

    Prevents mid-sentence citations (e.g. "...in terms of Chapter VI.") from being
    mistakenly classified as standalone section/chapter headings.
    """
    if not prev_line:
        return False
    p = prev_line.strip()
    if not p:
        return False
    return bool(
        re.search(
            r"\b(of|in|to|at|and|or|the|that|with|for|by|from|under|as|is|are|shall|vide|dated)\s*$",
            p,
            re.IGNORECASE,
        )
    )


def format_path_segment(node: HierarchyNode) -> str:
    """Format a single breadcrumb segment for a hierarchy node."""
    if node.level == "preamble":
        return "Preamble"
    num = (node.number or "").strip()
    title = (node.title or "").strip()

    # Clean single trailing dot from numbers e.g. "1." -> "1"
    num_clean = num[:-1] if re.match(r"^\d{1,3}\.$", num) else num

    if num_clean and title:
        short_title = title if len(title) <= 20 else title[:18] + "..."
        if node.level in ("chapter", "part", "annexure"):
            return num_clean
        return f"{num_clean} {short_title}"
    elif num_clean:
        return num_clean
    elif title:
        return title if len(title) <= 25 else title[:22] + "..."
    return node.level.capitalize()


def compute_section_path(ancestors: List[HierarchyNode], current_node: HierarchyNode) -> str:
    """Build full breadcrumb path from document root to the current node."""
    parts: List[str] = []
    # Skip root document node (ancestors[0])
    for anc in ancestors[1:]:
        parts.append(format_path_segment(anc))
    parts.append(format_path_segment(current_node))
    return " > ".join(p for p in parts if p)


def is_valid_first_major_heading(lvl_name: str, num: Optional[str]) -> bool:
    """Validate whether a heading can genuinely mark the start of body text (closing the preamble)."""
    if not num:
        return False
    n = num.strip()
    if lvl_name in ("chapter", "part"):
        return bool(re.search(r"\b(I|1|A)\b", n, re.IGNORECASE))
    if lvl_name == "regulation" and n in ("1.", "1"):
        return True
    return False


# ============================================================================
# Regulator-Specific Heading Pattern Matchers
# ============================================================================


def match_rbi_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
    in_definitions: bool = False,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int, Optional[str]]]:
    """Match RBI heading styles with Definitions nesting and text retention.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed, remaining_body_text) or None.
    """
    s = line.strip()
    if is_dangling_continuation(prev_line):
        return None

    # Level 1: Chapter / Part / Annex / Schedule
    m1 = re.match(
        r"^(CHAPTER|Chapter|PART|Part|ANNEX|Annex|ANNEXURE|Annexure|SCHEDULE|Schedule)\s+([IVXLCDM\d]+|[A-Z])\b(?:\s*[-–—:]\s*(.+))?",
        s,
    )
    if m1:
        num = f"{m1.group(1)} {m1.group(2)}"
        title = clean_title(m1.group(3))
        if not title and next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (1, "chapter", num, title, 2, None)
        return (1, "chapter", num, title, 1, None)

    # Level 2: Section Letter Header e.g. "A. Short Title...", "C. Definitions"
    m2_alpha = re.match(r"^([A-Z])\.\s+([A-Z].+)", s)
    if m2_alpha:
        num = f"{m2_alpha.group(1)}."
        title = clean_title(m2_alpha.group(2))
        return (2, "letter_heading", num, title, 1, None)

    # If inside Definitions section, numbered items like '1. 7“Controlling ownership interest”...'
    # are definition items that must nest under Definitions.
    if in_definitions:
        m_def = re.match(r"^(\d{1,3})\.\s*(.*)", s)
        if m_def:
            num = f"{m_def.group(1)}."
            rest = m_def.group(2).strip()
            # Strip leading footnote digit glued to quotes/letters before extracting defined term
            rest_clean = strip_leading_footnote_digit(rest)
            term_match = re.match(r"^[“\"'‘]?([^”\"'’:]+)[”\"'’]?", rest_clean)
            term_title = clean_title(term_match.group(1)) if term_match else None
            return (7, "definition_item", num, term_title, 1, rest_clean)

    # Level 3: Section Number e.g. "1. Short Title...", "6. Know Your Customer Policy:"
    m2_num = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m2_num:
        num = f"{m2_num.group(1)}."
        rest = m2_num.group(2).strip()
        if rest:
            if ":" in rest:
                parts = rest.split(":", 1)
                title = clean_title(parts[0])
                body_rem = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None
                return (3, "section", num, title, 1, body_rem)
            elif len(rest) < 60 and not rest.endswith("."):
                return (3, "section", num, clean_title(rest), 1, None)
            else:
                return (3, "section", num, None, 1, rest)
        elif next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (3, "section", num, title, 2, None)
        return (3, "section", num, None, 1, None)

    # Level 6: Sub-clause Roman numerals e.g. "(i)", "(ii)", "(iv)"
    m4 = re.match(r"^\((i{1,3}|iv|vi{0,3}|ix|x[ivx]*)\)\s*(.*)", s, re.IGNORECASE)
    if m4:
        num = f"({m4.group(1).lower()})"
        rest = m4.group(2).strip() if m4.group(2) else None
        return (6, "subclause", num, None, 1, rest)

    # Level 5: Clause e.g. "(1)", "(2)", "(a)", "(b)"
    m3 = re.match(r"^\((\d{1,3}|[a-z])\)\s*(.*)", s)
    if m3:
        num = f"({m3.group(1)})"
        rest = m3.group(2).strip()
        title = None
        body_rem = rest
        if rest and len(rest) < 60 and not rest.endswith(".") and ":" in rest:
            parts = rest.split(":", 1)
            title = clean_title(parts[0])
            body_rem = parts[1].strip() if len(parts) > 1 else None
        return (5, "clause", num, title, 1, body_rem)

    return None


def match_sebi_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
    in_definitions: bool = False,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int, Optional[str]]]:
    """Match SEBI Master Circular heading styles, restricting to genuine chapters and annexures.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed, remaining_body_text) or None.
    """
    s = line.strip()
    if is_dangling_continuation(prev_line):
        return None

    # Level 1: Only true Chapters I to VII (avoid TOC headers like 'Chapter Section' and sentence citations)
    m1 = re.match(r"^CHAPTER\s+([IVXLCDM]+)\s*[:–—]\s*(.+)", s)
    if m1:
        num = f"CHAPTER {m1.group(1)}"
        title = clean_title(m1.group(2))
        return (1, "chapter", num, title, 1, None)

    # Annexures: ANNEXURE 1 to 24 (separate from chapters)
    m1_annex = re.match(r"^(?:ANNEXURE|Annexure)\s+(\d+[A-Z]?)\b(?:\s*[:–—]\s*(.+))?", s)
    if m1_annex and not re.search(r"\b(to this circular|A summary|placed below)\b", s, re.IGNORECASE):
        num = f"ANNEXURE {m1_annex.group(1)}"
        title = clean_title(m1_annex.group(2))
        if not title and next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (1, "annexure", num, title, 2, None)
        return (1, "annexure", num, title, 1, None)

    # Level 2: Section e.g. "Section II-A: Holding of specified securities..."
    m2 = re.match(r"^(Section|SECTION)\s+([IVXLCDM\d]+-[A-Z\d]+)\b(?:\s*[:–—]\s*(.+))?", s)
    if m2:
        num = f"Section {m2.group(2)}"
        title = clean_title(m2.group(3))
        return (2, "section_heading", num, title, 1, None)

    # Level 4: Sub-paragraph e.g. "2.1", "2.2", "4.3"
    m4 = re.match(r"^(\d{1,3}\.\d{1,3}(?:\.\d{1,3})*)\.?\s*(.*)", s)
    if m4:
        num = m4.group(1)
        rest = m4.group(2).strip()
        title = None
        body_rem = rest
        if rest and len(rest) < 60 and not rest.endswith("."):
            title = clean_title(rest)
            body_rem = None
        return (4, "subparagraph", num, title, 1, body_rem)

    # Level 3: Paragraph number e.g. "1.", "2.", "5."
    m3 = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m3:
        num = f"{m3.group(1)}."
        rest = m3.group(2).strip()
        title = None
        body_rem = rest
        if not rest and next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (3, "paragraph", num, title, 2, None)
        elif rest and len(rest) < 80 and not rest.endswith("."):
            title = clean_title(rest)
            body_rem = None
        return (3, "paragraph", num, title, 1, body_rem)

    # Level 6: Roman numerals e.g. "(i)", "(ii)"
    m5_roman = re.match(r"^\((i{1,3}|iv|vi{0,3}|ix|x[ivx]*)\)\s*(.*)", s, re.IGNORECASE)
    if m5_roman:
        num = f"({m5_roman.group(1).lower()})"
        return (6, "subclause", num, None, 1, m5_roman.group(2).strip() or None)

    # Level 5: Clause e.g. "(a)", "(b)", "(1)", "(2)"
    m5 = re.match(r"^\(([a-z]|\d{1,2})\)\s*(.*)", s)
    if m5:
        num = f"({m5.group(1)})"
        return (5, "clause", num, None, 1, m5.group(2).strip() or None)

    return None


def match_irdai_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
    in_definitions: bool = False,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int, Optional[str]]]:
    """Match IRDAI Regulations heading styles with text retention.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed, remaining_body_text) or None.
    """
    s = line.strip()
    if is_dangling_continuation(prev_line):
        return None

    # Level 1: Part / Schedule e.g. "Part - A", "Schedule I"
    m1 = re.match(r"^(PART|Part)\s*[-–—:]?\s*([A-Z\d]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m1:
        num = f"Part {m1.group(2)}"
        title = clean_title(m1.group(3))
        return (1, "part", num, title, 1, None)

    m1_sch = re.match(r"^(SCHEDULE|Schedule)\s+([IVXLCDM\d]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m1_sch:
        num = f"{m1_sch.group(1)} {m1_sch.group(2)}"
        title = clean_title(m1_sch.group(3))
        return (1, "part", num, title, 1, None)

    # Level 2: Chapter e.g. "Chapter 1", "Chapter 3 \n SALE AND ISSUANCE..."
    m2 = re.match(r"^(CHAPTER|Chapter)\s+(\d+|[IVXLCDM]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m2:
        num = f"Chapter {m2.group(2)}"
        title = clean_title(m2.group(3))
        if not title and next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (2, "chapter", num, title, 2, None)
        return (2, "chapter", num, title, 1, None)

    # Level 3: Regulation e.g. "1.", "11."
    m3 = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m3:
        num = f"{m3.group(1)}."
        rest = m3.group(2).strip()
        title = None
        body_rem = rest
        if not rest and next_line and not is_noise_line(next_line):
            title = clean_title(next_line)
            return (3, "regulation", num, title, 2, None)
        elif rest and len(rest) < 80 and not rest.endswith("."):
            title = clean_title(rest)
            body_rem = None
        return (3, "regulation", num, title, 1, body_rem)

    # Level 5: Clause e.g. "(1)", "(2)" or "a.", "b."
    m4 = re.match(r"^\((\d{1,3})\)\s*(.*)", s)
    if m4:
        num = f"({m4.group(1)})"
        return (5, "clause", num, None, 1, m4.group(2).strip() or None)

    m4_alpha = re.match(r"^([a-z])\.\s*(.*)", s)
    if m4_alpha:
        num = f"{m4_alpha.group(1)}."
        return (5, "clause", num, None, 1, m4_alpha.group(2).strip() or None)

    # Level 6: Sub-clause Roman numerals e.g. "(i)", "(ii)"
    m5 = re.match(r"^\(([ivxlcdm]+)\)\s*(.*)", s, re.IGNORECASE)
    if m5:
        num = f"({m5.group(1).lower()})"
        return (6, "subclause", num, None, 1, m5.group(2).strip() or None)

    return None


def get_matcher_for_regulator(regulator: Optional[str]):
    """Select appropriate heading matcher based on regulatory authority."""
    reg = (regulator or "").upper()
    if "SEBI" in reg:
        return match_sebi_heading
    if "IRDAI" in reg:
        return match_irdai_heading
    return match_rbi_heading


# ============================================================================
# Hierarchy Tree Construction
# ============================================================================


def build_document_hierarchy(doc_data_or_path: Union[str, Path, Dict[str, Any]]) -> HierarchyNode:
    """Parse regulatory document JSON into a structured hierarchical tree.

    Features:
    - Pre-chapter paragraphs grouped into a single 'preamble' node.
    - Definitions items nested under the Definitions node.
    - SEBI chapter matching restricted to true Chapters I-VII.
    - Footnote markers and noise lines filtered out.
    - Hierarchical breadcrumb 'section_path' computed for all nodes.
    - Full heading text preserved.

    Args:
        doc_data_or_path: Path to processed JSON file or loaded document dictionary.

    Returns:
        Root HierarchyNode of the document tree.
    """
    if isinstance(doc_data_or_path, (str, Path)):
        with open(doc_data_or_path, "r", encoding="utf-8") as f:
            doc_data = json.load(f)
    else:
        doc_data = doc_data_or_path

    meta = doc_data["metadata"]
    doc_id = meta["doc_id"]
    regulator = meta.get("regulator")
    matcher = get_matcher_for_regulator(regulator)

    # Filter out excluded pages (e.g. Hindi Gazette pages)
    pages = [p for p in doc_data["pages"] if not p.get("excluded", False)]
    if not pages:
        logger.warning("No active pages found for document %s", doc_id)

    root_node = HierarchyNode(
        node_id=f"{doc_id}#root",
        parent_id=None,
        level="document",
        number=None,
        title=clean_title(meta.get("title") or doc_id),
        page_start=pages[0]["page_no"] if pages else 1,
        page_end=pages[-1]["page_no"] if pages else 1,
        section_path="",
    )

    stack: List[Tuple[int, HierarchyNode]] = [(0, root_node)]
    node_counter = 0

    preamble_node: Optional[HierarchyNode] = None
    seen_first_major_heading = False
    in_definitions = False

    for page in pages:
        p_no = page["page_no"]
        raw_lines = page["text"].split("\n")
        idx = 0
        prev_line: Optional[str] = None

        while idx < len(raw_lines):
            line = raw_lines[idx]
            s = line.strip()

            if not s:
                idx += 1
                continue

            next_line = raw_lines[idx + 1] if idx + 1 < len(raw_lines) else None

            if is_noise_line(line, next_line):
                idx += 1
                continue

            matched = matcher(line, next_line, prev_line, in_definitions)

            # Check if this match qualifies as the first genuine major heading (e.g. Chapter I, Part A, Regulation 1)
            is_major_heading = False
            if matched:
                lvl_idx, lvl_name, num, title, consumed, rem_body = matched
                if is_valid_first_major_heading(lvl_name, num):
                    is_major_heading = True

            if is_major_heading:
                seen_first_major_heading = True
                if preamble_node:
                    preamble_node.page_end = max(
                        preamble_node.page_start,
                        p_no - 1 if p_no > preamble_node.page_start else p_no,
                    )
                    if stack and stack[-1][1] == preamble_node:
                        stack.pop()
                    preamble_node = None

            # Collect text before first major heading into preamble node
            if not seen_first_major_heading:
                if not preamble_node:
                    node_counter += 1
                    preamble_node = HierarchyNode(
                        node_id=f"{doc_id}#preamble",
                        parent_id=root_node.node_id,
                        level="preamble",
                        number=None,
                        title="Preamble",
                        page_start=p_no,
                        page_end=p_no,
                        section_path="Preamble",
                    )
                    root_node.children.append(preamble_node)
                    stack.append((1, preamble_node))

                cleaned_preamble_line = strip_leading_footnote_digit(s)
                preamble_node._text_lines.append(cleaned_preamble_line)
                preamble_node.page_end = p_no
                prev_line = line
                idx += 1
                continue

            # Process body headings and content
            if matched:
                lvl_idx, lvl_name, num, title, consumed, rem_body = matched
                idx += consumed

                # Track definitions scope
                title_lower = (title or "").lower()
                num_lower = (num or "").lower()
                if "definition" in title_lower or "definitions" in num_lower:
                    in_definitions = True
                elif lvl_idx <= 2:
                    # New chapter or major letter heading closes definitions
                    in_definitions = False
                elif lvl_name == "section" and in_definitions and num in ("4.", "5.", "6."):
                    # Numbered section after definitions closes definitions
                    in_definitions = False

                # Pop stack until parent depth is strictly less than new node's level
                while len(stack) > 1 and stack[-1][0] >= lvl_idx:
                    _, popped_node = stack.pop()
                    popped_node.page_end = max(popped_node.page_end, p_no)

                parent_node = stack[-1][1]
                node_counter += 1
                node_id = f"{doc_id}#n{node_counter}"

                ancestor_nodes = [node for _, node in stack]
                new_node = HierarchyNode(
                    node_id=node_id,
                    parent_id=parent_node.node_id,
                    level=lvl_name,
                    number=num,
                    title=title,
                    page_start=p_no,
                    page_end=p_no,
                )
                new_node.section_path = compute_section_path(ancestor_nodes, new_node)

                if rem_body:
                    cleaned_body = strip_leading_footnote_digit(rem_body.strip())
                    new_node._text_lines.append(cleaned_body)

                parent_node.children.append(new_node)
                stack.append((lvl_idx, new_node))
                prev_line = title or num or line
            else:
                current_node = stack[-1][1]
                cleaned_body_line = strip_leading_footnote_digit(s)
                current_node._text_lines.append(cleaned_body_line)
                current_node.page_end = max(current_node.page_end, p_no)
                prev_line = line
                idx += 1

    # Close remaining open nodes in stack
    while len(stack) > 1:
        _, n = stack.pop()
        n.page_end = max(n.page_end, pages[-1]["page_no"] if pages else 1)

    root_node.finalize()
    return root_node


def flatten_tree(root: HierarchyNode) -> List[HierarchyNode]:
    """Return flat list of all nodes in pre-order traversal."""
    result: List[HierarchyNode] = []

    def _traverse(node: HierarchyNode) -> None:
        result.append(node)
        for child in node.children:
            _traverse(child)

    _traverse(root)
    return result


def count_nodes_by_level(root: HierarchyNode) -> Dict[str, int]:
    """Count nodes grouped by structural level."""
    counts: Dict[str, int] = {}
    for node in flatten_tree(root):
        counts[node.level] = counts.get(node.level, 0) + 1
    return counts


def calculate_document_coverage(doc_data: Dict[str, Any], root: HierarchyNode) -> Dict[str, Any]:
    """Calculate character coverage of parsed hierarchy tree against cleaned page text.

    Args:
        doc_data: The processed document JSON dictionary.
        root: The root HierarchyNode of the extracted tree.

    Returns:
        Dictionary containing total page chars, node chars, coverage percentage,
        target status (>= 95%), and sample missing text blocks.
    """
    pages = [p for p in doc_data["pages"] if not p.get("excluded", False)]
    total_page_chars = sum(len("".join(p["text"].split())) for p in pages)

    flat = flatten_tree(root)
    total_node_chars = 0
    all_node_tokens = set()

    for node in flat:
        if node.text:
            cleaned = "".join(node.text.split())
            total_node_chars += len(cleaned)
            for word in node.text.split():
                all_node_tokens.add(word.strip())
        if node.title:
            cleaned = "".join(node.title.split())
            total_node_chars += len(cleaned)
            for word in node.title.split():
                all_node_tokens.add(word.strip())
        if node.number:
            cleaned = "".join(node.number.split())
            total_node_chars += len(cleaned)
            for word in node.number.split():
                all_node_tokens.add(word.strip())

    coverage_pct = (total_node_chars / total_page_chars * 100.0) if total_page_chars > 0 else 0.0

    missing_samples: List[str] = []
    if coverage_pct < 95.0:
        seen_missing = set()
        for page in pages:
            p_no = page["page_no"]
            for line in page["text"].split("\n"):
                s = line.strip()
                if not s or len(s) < 20:
                    continue
                words = [w.strip() for w in s.split() if len(w.strip()) > 3]
                if words and not any(w in all_node_tokens for w in words):
                    if s not in seen_missing:
                        seen_missing.add(s)
                        missing_samples.append(f"Page {p_no}: {s}")
                        if len(missing_samples) >= 5:
                            break
            if len(missing_samples) >= 5:
                break

    return {
        "total_page_chars": total_page_chars,
        "total_node_chars": total_node_chars,
        "coverage_percentage": round(coverage_pct, 2),
        "meets_target": coverage_pct >= 95.0,
        "missing_samples": missing_samples,
    }


def save_hierarchy_tree(
    root: HierarchyNode,
    output_dir: Union[str, Path] = "data/processed/hierarchy",
    coverage_info: Optional[Dict[str, Any]] = None,
) -> Path:
    """Save document hierarchy tree to JSON.

    Args:
        root: The root HierarchyNode of the document.
        output_dir: Directory where hierarchy trees are stored.
        coverage_info: Optional coverage statistics dictionary.

    Returns:
        Path to the saved JSON tree.
    """
    out_dir_path = Path(output_dir)
    out_dir_path.mkdir(parents=True, exist_ok=True)

    doc_id = root.node_id.split("#")[0]
    out_file = out_dir_path / f"{doc_id}_tree.json"

    data: Dict[str, Any] = {
        "doc_id": doc_id,
        "title": root.title,
        "node_count": len(flatten_tree(root)),
        "level_breakdown": count_nodes_by_level(root),
        "tree": root.to_dict(),
    }
    if coverage_info:
        data["coverage"] = coverage_info

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    return out_file
