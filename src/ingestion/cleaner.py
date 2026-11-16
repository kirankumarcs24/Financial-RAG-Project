"""Text cleaning and normalization module for regulatory PDF pages.

Removes Gazette running headers, footers, bare page numbers, and Devanagari
noise lines from English regulatory pages while preserving traceability via removed_lines.
"""

import re
from typing import List, Tuple

# Regex patterns matching Gazette running headers, footers, and publication metadata
GAZETTE_HEADER_FOOTER_PATTERNS = [
    r"THE GAZETTE OF INDIA\s*(:\s*EXTRAORDINARY)?",
    r"भारत का रा[ज|ि]पत्र\s*(:\s*असाधारण)?",
    r"\[\s*PART\s+III.*\]",
    r"\[\s*भाग\s+III.*\]",
    r"PUBLISHED BY AUTHORITY",
    r"प्राज?धकार से प्रका[ज|श]ित",
    r"REGD\.\s*NO\..*",
    r"रजिस्ट्री\s*सं\..*",
    r"xxxGID[H|E]xxx",
    r"\d+\s*GI/\d+",
    r"CG-[A-Z]+-[A-Z]-\d+.*",
    r"सी\.जी\..*",
    r"NEW DELHI,\s+[A-Z]+,\s+[A-Z]+\s+\d+.*",
    r"िई कदल्ली,\s+.*",
    r"No\.\s*\d+\]",
    r"सं\.\s*\d+\]",
]

COMPILED_GAZETTE_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in GAZETTE_HEADER_FOOTER_PATTERNS
]


def is_bare_page_number(line: str, line_idx: int, total_lines: int) -> bool:
    """Identify standalone page numbers at page headers or footers.

    Args:
        line: The stripped text line.
        line_idx: Line index on the page.
        total_lines: Total lines on the page.

    Returns:
        True if the line is purely 1-4 digits located in header (first 4 lines)
        or footer (last 3 lines) regions.
    """
    if re.match(r"^\d{1,4}$", line):
        return line_idx < 4 or line_idx >= (total_lines - 3)
    return False


def is_devanagari_line(line: str) -> bool:
    """Check if line contains any Devanagari characters (U+0900 to U+097F).

    Args:
        line: The text line to evaluate.

    Returns:
        True if at least one Devanagari character is present, False otherwise.
    """
    return bool(re.search(r"[\u0900-\u097f]", line))


def is_gazette_header_footer(line: str, line_idx: int, total_lines: int) -> bool:
    """Check if line matches Gazette of India running headers or footers.

    Args:
        line: Raw line text.
        line_idx: Line index on the page.
        total_lines: Total lines on the page.

    Returns:
        True if line matches gazette header/footer or bare page number.
    """
    s = line.strip()
    if not s:
        return False
    if is_bare_page_number(s, line_idx, total_lines):
        return True
    for pat in COMPILED_GAZETTE_PATTERNS:
        if pat.search(s):
            return True
    return False


def clean_english_page_lines(raw_text: str) -> Tuple[str, List[str]]:
    """Filter out Devanagari lines, running headers/footers, and bare page numbers.

    Args:
        raw_text: Extracted raw text of an English-classified page.

    Returns:
        Tuple of (cleaned_text, removed_lines).
    """
    lines = raw_text.split("\n")
    cleaned_lines: List[str] = []
    removed_lines: List[str] = []
    total_lines = len(lines)

    for idx, line in enumerate(lines):
        s = line.strip()
        if not s:
            cleaned_lines.append("")
            continue

        if is_devanagari_line(line):
            removed_lines.append(line)
        elif is_gazette_header_footer(line, idx, total_lines):
            removed_lines.append(line)
        else:
            cleaned_lines.append(line)

    cleaned_text = "\n".join(cleaned_lines).strip()
    return cleaned_text, removed_lines
