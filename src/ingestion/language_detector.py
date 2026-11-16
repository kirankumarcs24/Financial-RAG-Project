"""Language detection module for regulatory PDF pages.

Identifies Hindi vs. English content based on Devanagari character density (U+0900-U+097F),
supporting bilingual regulatory documents (e.g., Gazette of India notifications) and mixed boundary pages.
"""

import re
from typing import List, Optional
from config import ONLY_LANGUAGES

GAZETTE_HEADER_SNIPPETS = [
    r"THE GAZETTE OF INDIA",
    r"\[\s*PART\s+III",
    r"PUBLISHED BY AUTHORITY",
    r"REGD\.\s*NO\.",
    r"xxxGID",
    r"^\s*\d+\s*GI/\d+",
    r"CG-[A-Z]+-[A-Z]-\d+",
    r"NEW DELHI,\s+[A-Z]+,\s+[A-Z]+\s+\d+",
    r"No\.\s*\d+\]",
]
COMPILED_GAZETTE_SNIPPETS = [re.compile(p, re.IGNORECASE) for p in GAZETTE_HEADER_SNIPPETS]


def is_line_mostly_devanagari(line: str, threshold: float = 0.5) -> bool:
    """Check if a single line consists predominantly of Devanagari characters.

    Args:
        line: The text line to evaluate.
        threshold: Devanagari share threshold among alphabetic characters.

    Returns:
        True if Devanagari ratio exceeds threshold, False otherwise.
    """
    dev = sum(1 for c in line if "\u0900" <= c <= "\u097f")
    lat = sum(1 for c in line if ("a" <= c <= "z" or "A" <= c <= "Z"))
    alpha = dev + lat
    if alpha == 0:
        return False
    return (dev / alpha) > threshold


def count_english_body_chars(text: str) -> int:
    """Count English alphabetic characters excluding gazette headers and mostly-Hindi lines.

    Args:
        text: Page text.

    Returns:
        Count of substantive Latin alphabetic characters.
    """
    lines = text.split("\n")
    eng_chars = 0
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if is_line_mostly_devanagari(line):
            continue
        if any(pat.search(s) for pat in COMPILED_GAZETTE_SNIPPETS):
            continue
        eng_chars += sum(1 for c in s if ("a" <= c <= "z" or "A" <= c <= "Z"))
    return eng_chars


def detect_page_language(
    text: str,
    devanagari_threshold: float = 0.5,
    min_english_body_chars: int = 150,
) -> str:
    """Classify page language as 'hi' or 'en' supporting mixed boundary pages.

    A page is 'hi' only if the share of Devanagari among alphabetic characters
    is above 0.5 after removing lines that are mostly Devanagari.
    A page with substantial English body text (>= min_english_body_chars) stays 'en'.

    Args:
        text: The text extracted from a document page.
        devanagari_threshold: Ratio threshold of Devanagari after removing mostly-Hindi lines.
        min_english_body_chars: Threshold of substantive English characters to qualify as 'en'.

    Returns:
        'en' or 'hi'.
    """
    clean_text = text.strip()
    if not clean_text:
        return "en"

    # 1. Substantial English body text rule (protects boundary pages like IRDAI Page 18)
    eng_body_chars = count_english_body_chars(clean_text)
    if eng_body_chars >= min_english_body_chars:
        return "en"

    # 2. Filter lines that are mostly Devanagari
    lines = clean_text.split("\n")
    kept_lines = [line for line in lines if not is_line_mostly_devanagari(line)]
    rem_text = "\n".join(kept_lines)

    rem_dev = sum(1 for c in rem_text if "\u0900" <= c <= "\u097f")
    rem_lat = sum(1 for c in rem_text if ("a" <= c <= "z" or "A" <= c <= "Z"))
    rem_alpha = rem_dev + rem_lat

    # 3. Share of Devanagari among alphabetic characters after removing mostly-Devanagari lines
    if rem_alpha > 0 and (rem_dev / rem_alpha) > devanagari_threshold:
        return "hi"

    # 4. If no substantial English body text and overall text is predominantly Devanagari
    total_dev = sum(1 for c in clean_text if "\u0900" <= c <= "\u097f")
    total_lat = sum(1 for c in clean_text if ("a" <= c <= "z" or "A" <= c <= "Z"))
    total_alpha = total_dev + total_lat

    if total_alpha > 0 and (total_dev / total_alpha) > devanagari_threshold:
        return "hi"

    return "en"


def is_page_excluded(language: str, allowed_languages: Optional[List[str]] = None) -> bool:
    """Determine whether a page should be excluded from downstream pipeline steps.

    Args:
        language: Language code for the page ('en', 'hi', etc.).
        allowed_languages: Allowed languages list. Defaults to config.ONLY_LANGUAGES.

    Returns:
        True if page language is not allowed downstream, False otherwise.
    """
    allowed = allowed_languages if allowed_languages is not None else ONLY_LANGUAGES
    return language not in allowed
