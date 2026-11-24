"""Tests for document hierarchy module using real regulatory documents.

Validates:
1. Heading regex matchers across RBI, SEBI, and IRDAI formats.
2. Preamble node grouping for pre-chapter paragraphs.
3. Definitions nesting (e.g. RBI 2016 numbered items under Definitions).
4. Genuine SEBI chapter restriction (Chapters I-VII) and Annexure separation.
5. Footnote stripping and noise line filtering.
6. Section path breadcrumb computation.
7. Text coverage calculation and reporting.
8. Regression tests for definition title quote balancing and footnote digit stripping.
"""

import json
from pathlib import Path
from typing import Dict, List
import pytest

from src.structure.hierarchy import (
    HierarchyNode,
    build_document_hierarchy,
    calculate_document_coverage,
    clean_title,
    count_nodes_by_level,
    flatten_tree,
    is_dangling_continuation,
    is_footnote_line,
    is_noise_line,
    is_valid_first_major_heading,
    match_irdai_heading,
    match_rbi_heading,
    match_sebi_heading,
    save_hierarchy_tree,
    strip_leading_footnote_digit,
)

PROCESSED_DIR = Path("data/processed")


def test_structure_module_heading_matchers() -> None:
    """Verify regex heading matchers across RBI, SEBI, and IRDAI formats."""
    # 1. RBI Matcher
    rbi_ch = match_rbi_heading("Chapter I – Preliminary", None, None)
    assert rbi_ch is not None
    assert rbi_ch[1] == "chapter"
    assert "Chapter I" in rbi_ch[2]
    assert rbi_ch[3] == "Preliminary"

    rbi_sec_alpha = match_rbi_heading("A. Short Title and Commencement.", None, None)
    assert rbi_sec_alpha is not None
    assert rbi_sec_alpha[1] == "letter_heading"
    assert rbi_sec_alpha[2] == "A."

    rbi_sec_num = match_rbi_heading("6. Know Your Customer (KYC) Policy:", None, None)
    assert rbi_sec_num is not None
    assert rbi_sec_num[1] == "section"
    assert rbi_sec_num[2] == "6."

    rbi_cl = match_rbi_heading("(1) The bank shall have a KYC policy.", None, None)
    assert rbi_cl is not None
    assert rbi_cl[1] == "clause"
    assert rbi_cl[2] == "(1)"

    rbi_subcl = match_rbi_heading("(i) Customer Acceptance Policy;", None, None)
    assert rbi_subcl is not None
    assert rbi_subcl[1] == "subclause"
    assert rbi_subcl[2] == "(i)"

    # 2. SEBI Matcher
    sebi_ch = match_sebi_heading("CHAPTER I: UNIFORM LISTING AGREEMENT", None, None)
    assert sebi_ch is not None
    assert sebi_ch[1] == "chapter"
    assert sebi_ch[2] == "CHAPTER I"
    assert "UNIFORM LISTING AGREEMENT" in sebi_ch[3]

    sebi_sec = match_sebi_heading("Section II-A: Holding of specified securities", None, None)
    assert sebi_sec is not None
    assert sebi_sec[1] == "section_heading"
    assert "Section II-A" in sebi_sec[2]

    sebi_subpara = match_sebi_heading("2.1 The holding of specified securities shall be divided...", None, None)
    assert sebi_subpara is not None
    assert sebi_subpara[1] == "subparagraph"
    assert sebi_subpara[2] == "2.1"

    sebi_para = match_sebi_heading("1. The requirement of executing a listing agreement...", None, None)
    assert sebi_para is not None
    assert sebi_para[1] == "paragraph"
    assert sebi_para[2] == "1."

    # 3. IRDAI Matcher
    irdai_part = match_irdai_heading("Part - A", None, None)
    assert irdai_part is not None
    assert irdai_part[1] == "part"
    assert "Part A" in irdai_part[2]

    irdai_ch = match_irdai_heading("Chapter 3", "SALE AND ISSUANCE OF POLICIES", None)
    assert irdai_ch is not None
    assert irdai_ch[1] == "chapter"
    assert "Chapter 3" in irdai_ch[2]
    assert irdai_ch[3] == "SALE AND ISSUANCE OF POLICIES"

    irdai_reg = match_irdai_heading("1.", "Short Title, Applicability and Commencement", None)
    assert irdai_reg is not None
    assert irdai_reg[1] == "regulation"
    assert irdai_reg[2] == "1."
    assert "Short Title" in irdai_reg[3]

    irdai_cl = match_irdai_heading("(1) These regulations may be called...", None, None)
    assert irdai_cl is not None
    assert irdai_cl[1] == "clause"
    assert irdai_cl[2] == "(1)"


def test_dangling_continuation_and_noise_filtering() -> None:
    """Verify sentence continuation safeguard and layout noise filtering."""
    assert is_dangling_continuation("referred to in paragraph 28 of") is True
    assert is_dangling_continuation("specified under") is True
    assert is_dangling_continuation("in accordance with") is True
    assert is_dangling_continuation("Short Title and Commencement") is False
    assert is_dangling_continuation("Objective") is False

    # False chapter match prevented when preceded by dangling preposition
    assert match_rbi_heading("Chapter VI.", None, "referred to in paragraph 28 of") is None

    # Noise lines
    assert is_noise_line("Page 12 of 261") is True
    assert is_noise_line(" 18 ") is True
    assert is_noise_line("Chapter I ................................. 4") is True
    assert is_noise_line("Chapter I – Preliminary") is False


def test_clean_title_and_footnote_stripping() -> None:
    """Verify stripping of footnote digits from titles and identification of footnote lines."""
    # Trailing footnote digits
    assert clean_title("Uniform Listing Agreement3") == "Uniform Listing Agreement"
    assert clean_title("Holding of specified securities4") == "Holding of specified securities"
    assert clean_title("Preliminary") == "Preliminary"

    # Leading footnote digits attached to quotes (canonical title has outer quotes stripped)
    assert clean_title('7“Controlling ownership interest”') == 'Controlling ownership interest'
    assert clean_title('12“Customer”') == 'Customer'
    assert clean_title('“Control”') == 'Control'

    # Trailing colons / dashes
    assert clean_title("Know Your Customer Policy:") == "Know Your Customer Policy"
    assert clean_title("Repeal and saving -") == "Repeal and saving"

    # Footnote line identification
    assert is_footnote_line("1 Amended vide circular dated March 31, 2021") is True
    assert is_footnote_line("2 Substituted vide notification no. 45") is True
    assert is_footnote_line("3 Inserted vide Gazette Extraordinary") is True
    assert is_footnote_line("1 vide circular DBOD.AML.BC.No.81") is True
    assert is_footnote_line("1. Short Title and Commencement.") is False
    assert is_footnote_line("A bank shall verify identity...") is False


def test_first_major_heading_validation() -> None:
    """Verify validation of genuine first major headings for preamble closure."""
    assert is_valid_first_major_heading("chapter", "Chapter I") is True
    assert is_valid_first_major_heading("chapter", "CHAPTER I") is True
    assert is_valid_first_major_heading("chapter", "Chapter 1") is True
    assert is_valid_first_major_heading("part", "Part A") is True
    assert is_valid_first_major_heading("part", "Part I") is True
    assert is_valid_first_major_heading("regulation", "1.") is True

    # Mid-document chapters should not be allowed as first heading
    assert is_valid_first_major_heading("chapter", "Chapter IX") is False
    assert is_valid_first_major_heading("chapter", "Chapter IV") is False
    assert is_valid_first_major_heading("regulation", "11.") is False


def test_mock_document_tree_construction() -> None:
    """Verify tree parent-child linkages, preamble, and section path on synthetic mock data."""
    mock_doc = {
        "metadata": {
            "doc_id": "mock_rbi_doc",
            "regulator": "RBI",
            "title": "Mock RBI Direction",
        },
        "pages": [
            {
                "page_no": 1,
                "excluded": False,
                "text": (
                    "Reserve Bank of India Notification\n"
                    "In exercise of powers conferred under Banking Regulation Act...\n"
                    "Chapter I – Preliminary\n"
                    "A. Short Title\n"
                    "1. These directions are for testing.\n"
                    "(1) Subclause test content.\n"
                ),
            },
            {
                "page_no": 2,
                "excluded": False,
                "text": (
                    "(2) Second subclause on page two.\n"
                    "Chapter II – General\n"
                    "2. General requirements.\n"
                ),
            },
        ],
    }

    tree = build_document_hierarchy(mock_doc)
    assert tree.level == "document"
    assert tree.node_id == "mock_rbi_doc#root"
    assert tree.page_start == 1
    assert tree.page_end == 2

    # Preamble node exists as first child
    assert len(tree.children) == 3  # preamble, Chapter I, Chapter II
    preamble = tree.children[0]
    assert preamble.level == "preamble"
    assert preamble.section_path == "Preamble"
    assert "In exercise of powers" in preamble.text

    ch1 = tree.children[1]
    assert ch1.level == "chapter"
    assert ch1.number == "Chapter I"
    assert ch1.title == "Preliminary"
    assert ch1.section_path == "Chapter I"

    # Flatten nodes and check section paths
    all_nodes = flatten_tree(tree)
    for node in all_nodes:
        assert node.page_start <= node.page_end
        if node.level != "document":
            assert len(node.section_path) > 0


def test_rbi_2016_definitions_nesting() -> None:
    """Regression test: verify definition items in RBI 2016 nest under Definitions."""
    doc_path = PROCESSED_DIR / "rbi_kyc_md_2016_withdrawn.json"
    if not doc_path.exists():
        pytest.skip(f"Document {doc_path} not found")

    with open(doc_path, "r", encoding="utf-8") as f:
        doc_data = json.load(f)

    tree = build_document_hierarchy(doc_data)
    nodes = flatten_tree(tree)

    # Locate the Section 3 Definitions node
    def_node = next(
        (n for n in nodes if n.number == "3." and n.title and "Definitions" in n.title),
        None,
    )
    assert def_node is not None, "Section 3. Definitions node not found"
    assert def_node.level == "section"

    # Check that definition items like 1. "Controlling ownership interest" are descendants
    def_descendants = flatten_tree(def_node)
    def_item_1 = next(
        (n for n in def_descendants if n.level == "definition_item" and n.number == "1."),
        None,
    )
    assert def_item_1 is not None, "Definition item 1. not found inside Definitions subtree"
    assert def_item_1.title == "Controlling ownership interest"
    assert "3 Definitions" in def_item_1.section_path
    # Verify definition item text does NOT have leading footnote marker '7'
    assert not def_item_1.text.startswith("7")
    assert def_item_1.text.startswith("“Controlling ownership interest”")

    # Check definition item 2. "Control"
    def_item_2 = next(
        (n for n in def_descendants if n.level == "definition_item" and n.number == "2."),
        None,
    )
    assert def_item_2 is not None, "Definition item 2. not found inside Definitions subtree"
    assert def_item_2.title == "Control"


def test_definition_title_extraction_clean_quotes() -> None:
    """Regression test: verify title extraction handles footnote digits and outer quotes."""
    line = '1. 7“Controlling ownership interest” means ownership of/entitlement to more'
    matched = match_rbi_heading(line, None, None, in_definitions=True)
    assert matched is not None
    depth, lvl_name, num, title, consumed, rem_body = matched
    assert lvl_name == "definition_item"
    assert num == "1."
    assert title == "Controlling ownership interest"  # Canonical title without outer quotes
    assert rem_body is not None
    assert rem_body.startswith("“Controlling ownership interest”")
    assert not rem_body.startswith("7")

    line2 = '2. “Control” shall include the right to appoint majority of the directors'
    matched2 = match_rbi_heading(line2, None, None, in_definitions=True)
    assert matched2 is not None
    _, _, num2, title2, _, rem_body2 = matched2
    assert num2 == "2."
    assert title2 == "Control"
    assert rem_body2.startswith("“Control”")


def test_leading_footnote_digit_stripping_and_preservation() -> None:
    """Regression test: verify removal of attached footnote digits and preservation of legitimate numbers."""
    # 1. Attached footnote numbers must be stripped
    assert strip_leading_footnote_digit('7“Controlling ownership interest” means...') == '“Controlling ownership interest” means...'
    assert strip_leading_footnote_digit('2The Frequently Asked Questions (FAQs)...') == 'The Frequently Asked Questions (FAQs)...'
    assert strip_leading_footnote_digit('38No account is opened where RE is unable...') == 'No account is opened where RE is unable...'
    assert strip_leading_footnote_digit('40REs shall apply the CDD procedure...') == 'REs shall apply the CDD procedure...'

    # 2. Legitimate ordinary numbers must be preserved
    assert strip_leading_footnote_digit('10 percent of the shares or capital') == '10 percent of the shares or capital'
    assert strip_leading_footnote_digit('24 hours notice shall be provided') == '24 hours notice shall be provided'
    assert strip_leading_footnote_digit('1949 Act provisions shall apply') == '1949 Act provisions shall apply'
    assert strip_leading_footnote_digit('3 days timeline') == '3 days timeline'


def test_sebi_genuine_chapters_and_annexures() -> None:
    """Regression test: verify SEBI circular has exactly 7 genuine chapters and separate annexures."""
    doc_path = PROCESSED_DIR / "sebi_lodr_master_circular_2024.json"
    if not doc_path.exists():
        pytest.skip(f"Document {doc_path} not found")

    with open(doc_path, "r", encoding="utf-8") as f:
        doc_data = json.load(f)

    tree = build_document_hierarchy(doc_data)
    nodes = flatten_tree(tree)

    # Genuine chapters must be exactly 7 (CHAPTER I to CHAPTER VII)
    chapter_nodes = [n for n in nodes if n.level == "chapter"]
    assert len(chapter_nodes) == 7, f"Expected exactly 7 chapters, found {len(chapter_nodes)}"

    expected_chapter_numbers = [
        "CHAPTER I",
        "CHAPTER II",
        "CHAPTER III",
        "CHAPTER IV",
        "CHAPTER V",
        "CHAPTER VI",
        "CHAPTER VII",
    ]
    actual_numbers = [n.number for n in chapter_nodes]
    assert actual_numbers == expected_chapter_numbers

    # Preamble must group initial circular pages (pages 1-6)
    preamble = next((n for n in nodes if n.level == "preamble"), None)
    assert preamble is not None
    assert preamble.page_start == 1
    assert preamble.page_end <= 6

    # Annexures must be classified under level 'annexure', not 'chapter'
    annexure_nodes = [n for n in nodes if n.level == "annexure"]
    assert len(annexure_nodes) >= 20, f"Expected >= 20 annexures, found {len(annexure_nodes)}"

    # Ensure no TOC noise like "Chapter Section" is present as a node number
    for n in nodes:
        assert n.number != "Chapter Section"


def test_real_documents_hierarchy_and_coverage(tmp_path: Path) -> None:
    """Verify tree extraction and coverage calculation on all 4 regulatory documents."""
    expected_docs = [
        "rbi_kyc_commercial_banks_2025.json",
        "rbi_kyc_md_2016_withdrawn.json",
        "sebi_lodr_master_circular_2024.json",
        "irdai_pphi_2024.json",
    ]

    for doc_name in expected_docs:
        doc_path = PROCESSED_DIR / doc_name
        assert doc_path.exists(), f"Processed document missing: {doc_path}"

        with open(doc_path, "r", encoding="utf-8") as f:
            doc_data = json.load(f)

        tree = build_document_hierarchy(doc_data)
        assert tree is not None
        assert tree.level == "document"

        nodes = flatten_tree(tree)
        assert len(nodes) > 50, f"Expected > 50 nodes for {doc_name}, found {len(nodes)}"

        counts = count_nodes_by_level(tree)
        assert "document" in counts
        assert "preamble" in counts
        assert counts["document"] == 1
        assert counts["preamble"] == 1

        # Every node must have a valid section path (except root document)
        for node in nodes:
            assert node.node_id is not None
            assert node.page_start <= node.page_end
            if node.level != "document":
                assert node.section_path != ""

        # Coverage check
        cov = calculate_document_coverage(doc_data, tree)
        assert cov["total_page_chars"] > 0
        assert cov["total_node_chars"] > 0
        assert 90.0 <= cov["coverage_percentage"] <= 101.0

        # IRDAI, RBI 2025, and SEBI must achieve >= 95%
        if "irdai" in doc_name or "2025" in doc_name or "sebi" in doc_name:
            assert cov["meets_target"] is True, f"{doc_name} coverage {cov['coverage_percentage']}% < 95%"

        # Save to disk test
        out_file = save_hierarchy_tree(tree, output_dir=tmp_path, coverage_info=cov)
        assert out_file.exists()
