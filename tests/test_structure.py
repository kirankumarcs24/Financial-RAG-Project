"""Tests for document hierarchy module using real regulatory documents."""

from pathlib import Path
from typing import Dict
import pytest

from src.structure.hierarchy import (
    HierarchyNode,
    build_document_hierarchy,
    count_nodes_by_level,
    flatten_tree,
    is_dangling_continuation,
    is_noise_line,
    match_irdai_heading,
    match_rbi_heading,
    match_sebi_heading,
    save_hierarchy_tree,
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
    assert rbi_sec_alpha[1] == "section"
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
    assert sebi_sec[1] == "section"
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
    # Dangling connective words must prevent false heading detection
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


def test_mock_document_tree_construction() -> None:
    """Verify tree parent-child linkages and page boundaries on synthetic mock data."""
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
    assert len(tree.children) == 2  # Chapter I and Chapter II

    ch1 = tree.children[0]
    assert ch1.level == "chapter"
    assert ch1.number == "Chapter I"
    assert ch1.title == "Preliminary"
    assert ch1.parent_id == tree.node_id

    # Flatten nodes
    all_nodes = flatten_tree(tree)
    assert len(all_nodes) >= 6
    for node in all_nodes:
        assert node.page_start <= node.page_end
        if node.parent_id is not None:
            # Confirm parent exists in tree
            parent = next((n for n in all_nodes if n.node_id == node.parent_id), None)
            assert parent is not None


def test_real_documents_hierarchy_extraction(tmp_path: Path) -> None:
    """Verify tree construction on all 4 real regulatory JSON documents."""
    expected_docs = [
        "rbi_kyc_commercial_banks_2025.json",
        "rbi_kyc_md_2016_withdrawn.json",
        "sebi_lodr_master_circular_2024.json",
        "irdai_pphi_2024.json",
    ]

    for doc_name in expected_docs:
        doc_path = PROCESSED_DIR / doc_name
        assert doc_path.exists(), f"Processed document missing: {doc_path}"

        tree = build_document_hierarchy(doc_path)
        assert tree is not None
        assert tree.level == "document"

        nodes = flatten_tree(tree)
        assert len(nodes) > 50, f"Expected > 50 nodes for {doc_name}, found {len(nodes)}"

        counts = count_nodes_by_level(tree)
        assert "document" in counts
        assert counts["document"] == 1

        # Every document must have chapter/part/regulation/section levels
        assert any(k in counts for k in ("chapter", "part", "section", "paragraph", "regulation"))

        # Verify parent-child ID integrity and page spans across all nodes
        for node in nodes:
            assert node.node_id is not None
            assert node.page_start <= node.page_end
            if node.parent_id is not None:
                parent = next((p for p in nodes if p.node_id == node.parent_id), None)
                assert parent is not None, f"Parent ID {node.parent_id} not found in tree"

        # Verify IRDAI skips excluded Hindi pages (first English page is 18)
        if "irdai" in doc_name:
            assert tree.page_start == 18
            for n in nodes:
                assert n.page_start >= 18

        # Test serialization to disk
        out_file = save_hierarchy_tree(tree, output_dir=tmp_path)
        assert out_file.exists()
