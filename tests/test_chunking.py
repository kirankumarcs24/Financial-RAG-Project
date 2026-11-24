"""Tests for structure-aware parent-child chunking module.

Validates:
1. Token counting and offline estimation.
2. Sentence splitting with legal abbreviation preservation.
3. Long text token-based splitting with overlap.
4. Song et al. context header formatting and separation from raw text.
5. Short clause preservation (no artificial padding).
6. Parent-child linkage integrity and absence of circular references.
7. Metadata propagation, specifically verifying RBI 2016 remains 'withdrawn'.
8. Full chunking execution across all four real regulatory documents.
"""

import json
from pathlib import Path
from typing import Dict, List
import pytest

from config import settings
from src.structure.chunking import (
    Chunk,
    count_tokens,
    create_chunks_from_tree,
    format_context_header,
    save_chunks_to_json,
    split_into_sentences,
    split_text_by_tokens,
)

HIERARCHY_DIR = Path("data/processed/hierarchy")
PROCESSED_DIR = Path("data/processed")


def test_token_counter_offline() -> None:
    """Verify offline token count accuracy for words, punctuation, and empty input."""
    assert count_tokens("") == 0
    assert count_tokens("   ") == 0

    text = "Reserve Bank of India (Commercial Banks – Know Your Customer) Directions, 2025."
    # Words + punctuation tokens
    tokens = count_tokens(text)
    assert 15 <= tokens <= 22

    # Number + symbol sequence
    assert count_tokens("Section 5(da)(nc)") >= 6


def test_sentence_splitter_and_abbreviations() -> None:
    """Verify sentence splitting avoids splitting on regulatory abbreviations."""
    text = (
        "In terms of Reg. 5, the bank shall comply with KYC norms. "
        "For e.g. Aadhaar verification shall be done. "
        "The RE shall inform the customer within 30 days."
    )
    sentences = split_into_sentences(text)
    assert len(sentences) == 3
    assert sentences[0].startswith("In terms of Reg. 5")
    assert sentences[1].startswith("For e.g. Aadhaar")
    assert sentences[2].startswith("The RE shall inform")


def test_split_text_by_tokens_overlap() -> None:
    """Verify splitting exceptionally long text at sentence boundaries with overlap."""
    sentence = "The banking company shall conduct customer due diligence in accordance with the prescribed procedure. "
    long_text = sentence * 30  # ~450 words, > 600 tokens

    chunks = split_text_by_tokens(long_text, max_tokens=200, overlap_tokens=50)
    assert len(chunks) > 1

    for c in chunks:
        tokens = count_tokens(c)
        assert tokens <= 250  # Respects boundary with minimal sentence overshoot


def test_context_header_formatting() -> None:
    """Verify Song et al. context header structure and separation from raw text."""
    meta = {
        "doc_id": "rbi_kyc_commercial_banks_2025",
        "title": "Reserve Bank of India KYC Directions 2025",
        "status": "active",
        "reference_number": "RBI/DOR/2025-26/169",
    }
    header = format_context_header(meta, "Chapter I > C. Definitions > 5 > (1)", 5, 6)
    assert header.startswith("[Document: Reserve Bank of India KYC Directions 2025")
    assert "Status: active" in header
    assert "Ref: RBI/DOR/2025-26/169" in header
    assert "Path: Chapter I > C. Definitions > 5 > (1)" in header
    assert "Pages: pp. 5-6" in header

    # Single page formatting
    single_page_header = format_context_header(meta, "Chapter I", 4, 4)
    assert "Pages: p. 4" in single_page_header


def test_short_clause_preservation() -> None:
    """Requirement 2: verify short clauses are preserved as distinct chunks without padding."""
    mock_doc = {
        "metadata": {
            "doc_id": "mock_doc",
            "title": "Mock Directions",
            "status": "active",
            "reference_number": "MOCK/2025/1",
        }
    }
    mock_tree = {
        "tree": {
            "node_id": "mock#root",
            "parent_id": None,
            "level": "document",
            "number": None,
            "title": "Mock Directions",
            "section_path": "",
            "text": "",
            "page_start": 1,
            "page_end": 1,
            "children": [
                {
                    "node_id": "mock#n1",
                    "parent_id": "mock#root",
                    "level": "section",
                    "number": "1.",
                    "title": "Short Title",
                    "section_path": "1 Short Title",
                    "text": "",
                    "page_start": 1,
                    "page_end": 1,
                    "children": [
                        {
                            "node_id": "mock#n2",
                            "parent_id": "mock#n1",
                            "level": "clause",
                            "number": "(a)",
                            "title": None,
                            "section_path": "1 Short Title > (a)",
                            "text": "These directions may be called the Mock Directions, 2025.",  # ~11 tokens
                            "page_start": 1,
                            "page_end": 1,
                            "children": [],
                        }
                    ],
                }
            ],
        }
    }

    chunks = create_chunks_from_tree(mock_doc, mock_tree, chunk_size=600, chunk_overlap=80)
    children = [c for c in chunks if not c.is_parent]
    assert len(children) == 1
    child = children[0]

    # Verify short text is preserved verbatim without artificial padding
    assert child.text == "These directions may be called the Mock Directions, 2025."
    assert child.text_token_count < 20
    assert child.clause == "(a)"
    assert child.section_path == "1 Short Title > (a)"


def test_parent_child_linkage_integrity() -> None:
    """Requirement 5: verify every child chunk links to a valid parent with no circularity."""
    mock_doc = {
        "metadata": {
            "doc_id": "mock_tree_doc",
            "title": "Mock Tree",
            "status": "active",
            "reference_number": "MOCK/2",
        }
    }
    mock_tree = {
        "tree": {
            "node_id": "mock#root",
            "parent_id": None,
            "level": "document",
            "number": None,
            "title": "Mock Tree",
            "section_path": "",
            "text": "",
            "page_start": 1,
            "page_end": 1,
            "children": [
                {
                    "node_id": "mock#sec1",
                    "parent_id": "mock#root",
                    "level": "section",
                    "number": "1.",
                    "title": "Section One",
                    "section_path": "1 Section One",
                    "text": "Intro text for section one.",
                    "page_start": 1,
                    "page_end": 1,
                    "children": [
                        {
                            "node_id": "mock#cl1",
                            "parent_id": "mock#sec1",
                            "level": "clause",
                            "number": "(1)",
                            "title": None,
                            "section_path": "1 Section One > (1)",
                            "text": "Clause one body text.",
                            "page_start": 1,
                            "page_end": 1,
                            "children": [],
                        },
                        {
                            "node_id": "mock#cl2",
                            "parent_id": "mock#sec1",
                            "level": "clause",
                            "number": "(2)",
                            "title": None,
                            "section_path": "1 Section One > (2)",
                            "text": "Clause two body text.",
                            "page_start": 1,
                            "page_end": 1,
                            "children": [],
                        },
                    ],
                }
            ],
        }
    }

    chunks = create_chunks_from_tree(mock_doc, mock_tree)
    parents = [c for c in chunks if c.is_parent]
    children = [c for c in chunks if not c.is_parent]

    assert len(parents) == 1
    assert len(children) == 2

    parent = parents[0]
    assert parent.is_parent is True
    assert parent.parent_chunk_id is None
    assert len(parent.child_chunk_ids) == 2

    for child in children:
        assert child.is_parent is False
        assert child.parent_chunk_id == parent.chunk_id
        assert child.chunk_id in parent.child_chunk_ids
        assert child.chunk_id != child.parent_chunk_id  # No self/circular reference


def test_rbi_2016_withdrawn_status_preservation() -> None:
    """Requirement 7: verify RBI 2016 is strictly marked 'withdrawn' and never 'active'."""
    tree_path = HIERARCHY_DIR / "rbi_kyc_md_2016_withdrawn_tree.json"
    doc_path = PROCESSED_DIR / "rbi_kyc_md_2016_withdrawn.json"
    if not tree_path.exists() or not doc_path.exists():
        pytest.skip("RBI 2016 processed files not found")

    with open(tree_path, "r", encoding="utf-8") as f:
        tree_data = json.load(f)
    with open(doc_path, "r", encoding="utf-8") as f:
        doc_data = json.load(f)

    chunks = create_chunks_from_tree(doc_data, tree_data)
    assert len(chunks) > 100

    for c in chunks:
        assert c.metadata["status"] == "withdrawn", f"Chunk {c.chunk_id} has wrong status"
        assert "Status: withdrawn" in c.context_header
        assert "Status: active" not in c.context_header


def test_real_documents_chunking_execution(tmp_path: Path) -> None:
    """Verify chunk generation across all four regulatory documents."""
    doc_ids = [
        "rbi_kyc_commercial_banks_2025",
        "rbi_kyc_md_2016_withdrawn",
        "sebi_lodr_master_circular_2024",
        "irdai_pphi_2024",
    ]

    for doc_id in doc_ids:
        tree_path = HIERARCHY_DIR / f"{doc_id}_tree.json"
        doc_path = PROCESSED_DIR / f"{doc_id}.json"
        assert tree_path.exists(), f"Tree missing: {tree_path}"
        assert doc_path.exists(), f"Doc missing: {doc_path}"

        with open(tree_path, "r", encoding="utf-8") as f:
            tree_data = json.load(f)
        with open(doc_path, "r", encoding="utf-8") as f:
            doc_data = json.load(f)

        chunks = create_chunks_from_tree(doc_data, tree_data)
        assert len(chunks) > 50, f"Expected > 50 chunks for {doc_id}, got {len(chunks)}"

        parents = [c for c in chunks if c.is_parent]
        children = [c for c in chunks if not c.is_parent]
        assert len(parents) > 0
        assert len(children) > 0

        parent_id_set = set(p.chunk_id for p in parents)
        for child in children:
            assert child.parent_chunk_id in parent_id_set
            assert child.section_path != ""
            assert child.page_start <= child.page_end
            assert child.text != ""
            assert child.context_header != ""
            assert child.full_content.startswith(child.context_header)

        # Save to disk
        out_file = save_chunks_to_json(chunks, output_dir=tmp_path)
        assert out_file.exists()

        # Verify saved JSON
        with open(out_file, "r", encoding="utf-8") as f:
            saved_data = json.load(f)
        assert saved_data["total_chunks"] == len(chunks)
        assert saved_data["parent_chunks_count"] == len(parents)
        assert saved_data["child_chunks_count"] == len(children)
