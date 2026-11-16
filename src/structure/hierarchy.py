"""Document hierarchy extraction module for Indian financial regulations.

Parses cleaned English regulatory text into structured hierarchical trees:
Document -> Chapter/Part -> Section/Regulation/Paragraph -> Clause -> Sub-clause.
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
            "text": self.text,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "children": [child.to_dict() for child in self.children],
        }


def is_noise_line(line: str) -> bool:
    """Identify page header/footer noise, bare page numbers, and dot leaders.

    Args:
        line: Stripped text line.

    Returns:
        True if the line is layout noise to be ignored during structure parsing.
    """
    s = line.strip()
    if not s:
        return True
    # SEBI running page headers: "Page X of Y"
    if re.match(r"^Page\s+\d+\s+of\s+\d+$", s, re.IGNORECASE):
        return True
    # Standalone bare page numbers: "18", "4", etc.
    if re.match(r"^\d{1,4}$", s):
        return True
    # Table of contents dot leaders e.g. "Chapter I ............. 4"
    if re.search(r"\.{4,}\s*\d+$", s):
        return True
    return False


def is_dangling_continuation(prev_line: Optional[str]) -> bool:
    """Check if the preceding line ended with a connective word indicating sentence wrapping.

    Prevents mid-sentence citations (e.g. "...in terms of Chapter VI.") from being
    mistakenly classified as standalone section/chapter headings.

    Args:
        prev_line: The previous non-empty line of text.

    Returns:
        True if the previous line leaves a dangling clause or preposition.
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


# ============================================================================
# Regulator-Specific Heading Pattern Matchers
# ============================================================================


def match_rbi_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int]]:
    """Match RBI heading styles: Chapters, Alphabetical/Numbered Sections, Clauses, Sub-clauses.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed) or None.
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
        title = m1.group(3).strip() if m1.group(3) else None
        if not title and next_line and not is_noise_line(next_line) and not match_rbi_heading(next_line, None, None):
            return (1, "chapter", num, next_line.strip(), 2)
        return (1, "chapter", num, title, 1)

    # Level 2: Section / Letter Header (e.g. "A. Short Title...", "1. Short Title...", "6. Know Your Customer Policy:")
    m2_alpha = re.match(r"^([A-Z])\.\s+([A-Z].+)", s)
    if m2_alpha:
        return (2, "section", f"{m2_alpha.group(1)}.", m2_alpha.group(2).strip(), 1)

    m2_num = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m2_num:
        num = f"{m2_num.group(1)}."
        rest = m2_num.group(2).strip()
        if rest:
            title = rest.split(":")[0].strip() if ":" in rest else (rest if len(rest) < 80 else None)
            return (2, "section", num, title, 1)
        elif next_line and not is_noise_line(next_line) and not match_rbi_heading(next_line, None, None):
            return (2, "section", num, next_line.strip(), 2)
        return (2, "section", num, None, 1)

    # Level 4: Sub-clause Roman numerals e.g. "(i)", "(ii)", "(iii)", "(iv)", "(v)"
    m4 = re.match(r"^\((i{1,3}|iv|vi{0,3}|ix|x[ivx]*)\)\s*(.*)", s, re.IGNORECASE)
    if m4:
        num = f"({m4.group(1).lower()})"
        return (4, "subclause", num, None, 1)

    # Level 3: Clause e.g. "(1)", "(2)", "(a)", "(b)"
    m3 = re.match(r"^\((\d{1,3}|[a-z])\)\s*(.*)", s)
    if m3:
        num = f"({m3.group(1)})"
        rest = m3.group(2).strip()
        title = rest if rest and len(rest) < 60 and not rest.endswith(".") else None
        return (3, "clause", num, title, 1)

    return None


def match_sebi_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int]]:
    """Match SEBI Master Circular heading styles: Chapters, Sections, Paragraphs, Subparagraphs, Clauses.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed) or None.
    """
    s = line.strip()
    if is_dangling_continuation(prev_line):
        return None

    # Level 1: Chapter / Annexure
    m1 = re.match(r"^(CHAPTER|Chapter)\s+([IVXLCDM\d]+)\b(?:\s*[:–—]\s*(.+))?", s)
    if m1:
        num = f"{m1.group(1)} {m1.group(2)}"
        title = m1.group(3).strip() if m1.group(3) else None
        return (1, "chapter", num, title, 1)

    m1_annex = re.match(r"^(ANNEXURE|Annexure)\s+([IVXLCDM\d]+)\b(?:\s*[:–—]\s*(.+))?", s)
    if m1_annex:
        num = f"{m1_annex.group(1)} {m1_annex.group(2)}"
        title = m1_annex.group(3).strip() if m1_annex.group(3) else None
        return (1, "chapter", num, title, 1)

    # Level 2: Section e.g. "Section II-A: Holding of specified securities..."
    m2 = re.match(r"^(Section|SECTION)\s+([IVXLCDM\d]+-[A-Z\d]+)\b(?:\s*[:–—]\s*(.+))?", s)
    if m2:
        num = f"{m2.group(1)} {m2.group(2)}"
        title = m2.group(3).strip() if m2.group(3) else None
        return (2, "section", num, title, 1)

    # Level 4 checked before Level 3: Sub-paragraph e.g. "2.1", "2.2", "4.3"
    m4 = re.match(r"^(\d{1,3}\.\d{1,3}(?:\.\d{1,3})*)\.?\s*(.*)", s)
    if m4:
        num = m4.group(1)
        rest = m4.group(2).strip()
        title = rest if rest and len(rest) < 80 else None
        return (4, "subparagraph", num, title, 1)

    # Level 3: Paragraph number e.g. "1.", "2.", "5."
    m3 = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m3:
        num = f"{m3.group(1)}."
        rest = m3.group(2).strip()
        title = rest if rest and len(rest) < 80 else None
        if not rest and next_line and not is_noise_line(next_line) and not match_sebi_heading(next_line, None, None):
            return (3, "paragraph", num, next_line.strip(), 2)
        return (3, "paragraph", num, title, 1)

    # Level 5: Sub-clause Roman numerals e.g. "(i)", "(ii)", "(iii)"
    m5_roman = re.match(r"^\((i{1,3}|iv|vi{0,3}|ix|x[ivx]*)\)\s*(.*)", s, re.IGNORECASE)
    if m5_roman:
        num = f"({m5_roman.group(1).lower()})"
        return (5, "subclause", num, None, 1)

    # Level 5: Clause e.g. "(a)", "(b)", "(1)", "(2)"
    m5 = re.match(r"^\(([a-z]|\d{1,2})\)\s*(.*)", s)
    if m5:
        num = f"({m5.group(1)})"
        return (5, "clause", num, None, 1)

    return None


def match_irdai_heading(
    line: str,
    next_line: Optional[str] = None,
    prev_line: Optional[str] = None,
) -> Optional[Tuple[int, str, Optional[str], Optional[str], int]]:
    """Match IRDAI Regulations heading styles: Parts, Chapters, Regulations, Clauses, Sub-clauses.

    Returns:
        Tuple of (level_depth, level_name, number, title, lines_consumed) or None.
    """
    s = line.strip()
    if is_dangling_continuation(prev_line):
        return None

    # Level 1: Part / Schedule e.g. "Part - A", "Schedule I"
    m1 = re.match(r"^(PART|Part)\s*[-–—:]?\s*([A-Z\d]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m1:
        num = f"Part {m1.group(2)}"
        title = m1.group(3).strip() if m1.group(3) else None
        return (1, "part", num, title, 1)

    m1_sch = re.match(r"^(SCHEDULE|Schedule)\s+([IVXLCDM\d]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m1_sch:
        num = f"{m1_sch.group(1)} {m1_sch.group(2)}"
        title = m1_sch.group(3).strip() if m1_sch.group(3) else None
        return (1, "part", num, title, 1)

    # Level 2: Chapter e.g. "Chapter 1", "Chapter 3 \n SALE AND ISSUANCE..."
    m2 = re.match(r"^(CHAPTER|Chapter)\s+(\d+|[IVXLCDM]+)\b(?:\s*[-–—:]\s*(.+))?", s)
    if m2:
        num = f"Chapter {m2.group(2)}"
        title = m2.group(3).strip() if m2.group(3) else None
        if not title and next_line and not is_noise_line(next_line) and not match_irdai_heading(next_line, None, None):
            return (2, "chapter", num, next_line.strip(), 2)
        return (2, "chapter", num, title, 1)

    # Level 3: Regulation e.g. "1.", "11."
    m3 = re.match(r"^(\d{1,3})\.\s*(.*)", s)
    if m3:
        num = f"{m3.group(1)}."
        rest = m3.group(2).strip()
        title = rest if rest and len(rest) < 80 else None
        if not rest and next_line and not is_noise_line(next_line) and not match_irdai_heading(next_line, None, None):
            return (3, "regulation", num, next_line.strip(), 2)
        return (3, "regulation", num, title, 1)

    # Level 4: Clause e.g. "(1)", "(2)" or "a.", "b."
    m4 = re.match(r"^\((\d{1,3})\)\s*(.*)", s)
    if m4:
        num = f"({m4.group(1)})"
        return (4, "clause", num, None, 1)

    m4_alpha = re.match(r"^([a-z])\.\s*(.*)", s)
    if m4_alpha:
        num = f"{m4_alpha.group(1)}."
        return (4, "clause", num, None, 1)

    # Level 5: Sub-clause e.g. "(i)", "(ii)" or "(a)", "(b)"
    m5 = re.match(r"^\(([ivxlcdm]+|[a-z])\)\s*(.*)", s)
    if m5:
        num = f"({m5.group(1)})"
        return (5, "subclause", num, None, 1)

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

    Iterates over pages in sequential order, skipping any page flagged 'excluded'
    (e.g., Hindi Gazette pages), ignores Table of Contents listings, strips noise,
    and applies domain-specific heading pattern matchers.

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
        title=meta.get("title") or doc_id,
        page_start=pages[0]["page_no"] if pages else 1,
        page_end=pages[-1]["page_no"] if pages else 1,
    )

    stack: List[Tuple[int, HierarchyNode]] = [(0, root_node)]
    node_counter = 0

    # Table of Contents state tracker
    in_toc = False
    toc_start_page = 0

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

            # Detect Table of Contents boundary
            if re.search(r"\b(table of contents|index)\b", s, re.IGNORECASE) and p_no <= 5:
                in_toc = True
                toc_start_page = p_no

            if in_toc:
                # TOC finishes when body Chapter I / Part A begins or after 3 pages
                if p_no > (toc_start_page + 3) or (p_no >= 4 and re.match(r"^(CHAPTER|Chapter)\s+I\b", s)):
                    in_toc = False
                else:
                    idx += 1
                    continue

            if is_noise_line(line):
                idx += 1
                continue

            next_line = raw_lines[idx + 1] if idx + 1 < len(raw_lines) else None
            matched = matcher(line, next_line, prev_line)

            if matched:
                lvl_idx, lvl_name, num, title, consumed = matched
                idx += consumed

                # Pop stack until top level depth is strictly less than new node's level
                while len(stack) > 1 and stack[-1][0] >= lvl_idx:
                    _, popped_node = stack.pop()
                    popped_node.page_end = max(popped_node.page_end, p_no)

                parent_node = stack[-1][1]
                node_counter += 1
                node_id = f"{doc_id}#n{node_counter}"

                new_node = HierarchyNode(
                    node_id=node_id,
                    parent_id=parent_node.node_id,
                    level=lvl_name,
                    number=num,
                    title=title,
                    page_start=p_no,
                    page_end=p_no,
                )
                parent_node.children.append(new_node)
                stack.append((lvl_idx, new_node))
                prev_line = title or num or line
            else:
                current_node = stack[-1][1]
                current_node._text_lines.append(s)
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


def save_hierarchy_tree(
    root: HierarchyNode,
    output_dir: Union[str, Path] = "data/processed/hierarchy",
) -> Path:
    """Save document hierarchy tree to JSON.

    Args:
        root: The root HierarchyNode of the document.
        output_dir: Directory where hierarchy trees are stored.

    Returns:
        Path to the saved JSON tree.
    """
    out_dir_path = Path(output_dir)
    out_dir_path.mkdir(parents=True, exist_ok=True)

    # Use doc_id from root node id (e.g. "rbi_kyc_commercial_banks_2025#root" -> "rbi_kyc_commercial_banks_2025")
    doc_id = root.node_id.split("#")[0]
    out_file = out_dir_path / f"{doc_id}_tree.json"

    data = {
        "doc_id": doc_id,
        "title": root.title,
        "node_count": len(flatten_tree(root)),
        "level_breakdown": count_nodes_by_level(root),
        "tree": root.to_dict(),
    }

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    return out_file
