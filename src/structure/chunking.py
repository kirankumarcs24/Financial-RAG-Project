"""Structure-aware parent-child chunking module for Indian financial regulations.

Implements hierarchical parent-child chunking (Song et al. & ICCA-RAG):
- Parent Chunks: Provision-level context containers (sections, regulations, paragraphs, preambles).
- Child Chunks: Retrieval units (individual clauses, subclauses, definition items).
- Context Header: Song et al. hierarchical breadcrumb prefix prepended to full_content.
- Original text is preserved untouched; short provisions are kept intact.
"""

from dataclasses import asdict, dataclass, field
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from config import settings

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    """Represents a discrete text chunk in the parent-child structure."""

    chunk_id: str
    parent_chunk_id: Optional[str]
    doc_id: str
    node_id: str
    level: str
    clause: Optional[str]
    section_path: str
    page_start: int
    page_end: int
    text: str
    context_header: str
    full_content: str
    token_count: int
    text_token_count: int
    is_parent: bool
    child_chunk_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert chunk dataclass to dictionary."""
        return asdict(self)


def count_tokens(text: str) -> int:
    """Estimate token count for legal text.

    Uses regex tokenization matching alphanumeric words and standalone punctuation/symbols,
    accurately approximating BPE/SentencePiece (bge-m3 / cl100k) tokenization without remote dependencies.
    """
    if not text:
        return 0
    return len(re.findall(r"\w+|[^\w\s]", text))


def split_into_sentences(text: str) -> List[str]:
    """Split text into sentences while guarding common legal abbreviations.

    Prevents spurious splits on abbreviations like 'e.g.', 'i.e.', 'No.', 'Reg.', 'Ltd.', etc.
    """
    if not text:
        return []
    raw = re.split(r"(?<=[.!?])\s+", text)
    sentences: List[str] = []
    buf = ""

    for s in raw:
        if not s.strip():
            continue
        if buf:
            buf += " " + s
        else:
            buf = s
        # Check if buf ends with an abbreviation
        if re.search(
            r"\b(e\.g|i\.e|viz|No|Sec|Reg|para|Ltd|Pvt|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.$",
            buf,
            re.IGNORECASE,
        ):
            continue
        sentences.append(buf.strip())
        buf = ""

    if buf.strip():
        sentences.append(buf.strip())

    return sentences


def split_text_by_tokens(
    text: str,
    max_tokens: int = 600,
    overlap_tokens: int = 80,
) -> List[str]:
    """Split exceptionally long text along sentence boundaries with token overlap."""
    if count_tokens(text) <= max_tokens:
        return [text]

    sentences = split_into_sentences(text)
    if not sentences:
        return [text]

    chunks: List[str] = []
    curr_sentences: List[str] = []
    curr_tokens = 0

    for s in sentences:
        s_tokens = count_tokens(s)
        if curr_tokens + s_tokens > max_tokens and curr_sentences:
            chunks.append(" ".join(curr_sentences))
            # Build overlap from trailing sentences
            overlap_sentences: List[str] = []
            overlap_count = 0
            for os in reversed(curr_sentences):
                ot = count_tokens(os)
                if overlap_count + ot <= overlap_tokens:
                    overlap_sentences.insert(0, os)
                    overlap_count += ot
                else:
                    break
            curr_sentences = overlap_sentences + [s]
            curr_tokens = sum(count_tokens(x) for x in curr_sentences)
        else:
            curr_sentences.append(s)
            curr_tokens += s_tokens

    if curr_sentences:
        chunks.append(" ".join(curr_sentences))

    return chunks


def format_context_header(
    meta: Dict[str, Any],
    section_path: str,
    page_start: int,
    page_end: int,
) -> str:
    """Format Song et al. hierarchical context header prefix.

    Example:
        [Document: Reserve Bank of India Directions 2025 | Status: active | Ref: RBI/DOR/2025-26/169 | Path: Chapter I > 1 | Pages: p. 4]
    """
    title = meta.get("title") or meta.get("doc_id")
    status = meta.get("status", "active")
    ref = meta.get("reference_number") or "N/A"
    page_str = f"p. {page_start}" if page_start == page_end else f"pp. {page_start}-{page_end}"
    return (
        f"[Document: {title} | Status: {status} | Ref: {ref} | "
        f"Path: {section_path} | Pages: {page_str}]"
    )


def build_subtree_text(node: Dict[str, Any]) -> str:
    """Recursively accumulate all normative text in a node's subtree."""
    parts: List[str] = []
    if node.get("text"):
        parts.append(node["text"])
    for child in node.get("children", []):
        child_text = build_subtree_text(child)
        if child_text:
            parts.append(child_text)
    return "\n\n".join(p for p in parts if p.strip())


def flatten_tree_nodes(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return flat list of all nodes in subtree."""
    res = [node]
    for child in node.get("children", []):
        res.extend(flatten_tree_nodes(child))
    return res


def collect_provision_nodes(tree_root: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Identify logical provision nodes that form parent chunks.

    Provisions correspond to: section, regulation, paragraph, preamble, annexure,
    or standalone container nodes without sub-provisions.
    """
    def _traverse(node: Dict[str, Any]) -> List[Dict[str, Any]]:
        lvl = node.get("level")
        if lvl in ("preamble", "section", "regulation", "paragraph", "annexure"):
            return [node]

        # For structural containers (chapter, part, letter_heading)
        sub_nodes = flatten_tree_nodes(node)[1:]
        has_sub_provisions = any(
            c.get("level") in ("section", "regulation", "paragraph", "annexure")
            for c in sub_nodes
        )
        if not has_sub_provisions:
            # Standalone container provision with its own text or child clauses
            if node.get("text") or node.get("children"):
                return [node]
            return []

        res: List[Dict[str, Any]] = []
        for child in node.get("children", []):
            res.extend(_traverse(child))
        return res

    return _traverse(tree_root)


def collect_retrieval_leaves(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Collect individual child retrieval units (clauses, subclauses, definition items)."""
    children = node.get("children", [])
    if not children:
        return [node] if node.get("text") else []

    leaves: List[Dict[str, Any]] = []
    for child in children:
        leaves.extend(collect_retrieval_leaves(child))

    return leaves if leaves else ([node] if node.get("text") else [])


def create_chunks_from_tree(
    doc_data: Dict[str, Any],
    tree_data: Dict[str, Any],
    chunk_size: int = settings.chunk_size,
    chunk_overlap: int = settings.chunk_overlap,
) -> List[Chunk]:
    """Parse hierarchy tree and document metadata into parent-child chunks.

    Args:
        doc_data: Loaded document JSON dictionary (from data/processed/{doc_id}.json).
        tree_data: Loaded hierarchy tree JSON dictionary (from data/processed/hierarchy/{doc_id}_tree.json).
        chunk_size: Maximum token size for child chunks (default 600).
        chunk_overlap: Token overlap for split leaf chunks (default 80).

    Returns:
        List of parent and child Chunk objects.
    """
    meta = doc_data["metadata"]
    doc_id = meta["doc_id"]
    tree_root = tree_data["tree"]

    chunks: List[Chunk] = []
    chunk_counter = 0

    # Strict metadata preservation
    common_metadata = {
        "doc_id": doc_id,
        "regulator": meta.get("regulator"),
        "doc_type": meta.get("doc_type"),
        "reference_number": meta.get("reference_number"),
        "title": meta.get("title"),
        "status": meta.get("status"),  # 'withdrawn' strictly preserved for RBI 2016
        "publication_date": meta.get("publication_date"),
        "last_updated_date": meta.get("last_updated_date"),
        "effective_date": meta.get("effective_date"),
        "language": meta.get("language", "en"),
    }

    provision_nodes = collect_provision_nodes(tree_root)

    for prov in provision_nodes:
        prov_text = build_subtree_text(prov)
        if not prov_text.strip():
            continue

        prov_tokens = count_tokens(prov_text)
        chunk_counter += 1
        parent_chunk_id = f"{doc_id}#p{chunk_counter}"

        prov_path = prov.get("section_path") or prov.get("title") or prov.get("level", "Provision")
        parent_header = format_context_header(
            meta, prov_path, prov["page_start"], prov["page_end"]
        )

        parent_chunk = Chunk(
            chunk_id=parent_chunk_id,
            parent_chunk_id=None,
            doc_id=doc_id,
            node_id=prov["node_id"],
            level=prov["level"],
            clause=prov.get("number"),
            section_path=prov_path,
            page_start=prov["page_start"],
            page_end=prov["page_end"],
            text=prov_text,
            context_header=parent_header,
            full_content=f"{parent_header}\n\n{prov_text}",
            token_count=count_tokens(f"{parent_header}\n\n{prov_text}"),
            text_token_count=prov_tokens,
            is_parent=True,
            child_chunk_ids=[],
            metadata={
                **common_metadata,
                "node_level": prov["level"],
                "clause": prov.get("number"),
            },
        )
        chunks.append(parent_chunk)

        # Generate child retrieval units
        leaves = collect_retrieval_leaves(prov)
        if not leaves and prov.get("text"):
            leaves = [prov]

        for leaf in leaves:
            leaf_text = leaf.get("text") or ""
            if not leaf_text.strip():
                continue

            leaf_path = leaf.get("section_path") or prov_path
            leaf_clause = leaf.get("number") or prov.get("number")
            leaf_tokens = count_tokens(leaf_text)

            # If leaf exceeds chunk_size, split at sentence boundaries with overlap
            if leaf_tokens > chunk_size:
                sub_texts = split_text_by_tokens(
                    leaf_text, max_tokens=chunk_size, overlap_tokens=chunk_overlap
                )
                for part_idx, sub_t in enumerate(sub_texts, start=1):
                    chunk_counter += 1
                    child_id = f"{doc_id}#c{chunk_counter}"
                    sub_path = f"{leaf_path} [Part {part_idx}]"
                    header = format_context_header(
                        meta, sub_path, leaf["page_start"], leaf["page_end"]
                    )
                    child_chunk = Chunk(
                        chunk_id=child_id,
                        parent_chunk_id=parent_chunk_id,
                        doc_id=doc_id,
                        node_id=leaf["node_id"],
                        level=leaf["level"],
                        clause=leaf_clause,
                        section_path=leaf_path,
                        page_start=leaf["page_start"],
                        page_end=leaf["page_end"],
                        text=sub_t,
                        context_header=header,
                        full_content=f"{header}\n\n{sub_t}",
                        token_count=count_tokens(f"{header}\n\n{sub_t}"),
                        text_token_count=count_tokens(sub_t),
                        is_parent=False,
                        metadata={
                            **common_metadata,
                            "node_level": leaf["level"],
                            "clause": leaf_clause,
                            "part": part_idx,
                        },
                    )
                    chunks.append(child_chunk)
                    parent_chunk.child_chunk_ids.append(child_id)
            else:
                # Preserve intact leaf clause without artificial padding
                chunk_counter += 1
                child_id = f"{doc_id}#c{chunk_counter}"
                header = format_context_header(
                    meta, leaf_path, leaf["page_start"], leaf["page_end"]
                )
                child_chunk = Chunk(
                    chunk_id=child_id,
                    parent_chunk_id=parent_chunk_id,
                    doc_id=doc_id,
                    node_id=leaf["node_id"],
                    level=leaf["level"],
                    clause=leaf_clause,
                    section_path=leaf_path,
                    page_start=leaf["page_start"],
                    page_end=leaf["page_end"],
                    text=leaf_text,
                    context_header=header,
                    full_content=f"{header}\n\n{leaf_text}",
                    token_count=count_tokens(f"{header}\n\n{leaf_text}"),
                    text_token_count=leaf_tokens,
                    is_parent=False,
                    metadata={
                        **common_metadata,
                        "node_level": leaf["level"],
                        "clause": leaf_clause,
                    },
                )
                chunks.append(child_chunk)
                parent_chunk.child_chunk_ids.append(child_id)

    return chunks


def save_chunks_to_json(
    chunks: List[Chunk],
    output_dir: Union[str, Path] = "data/processed/chunks",
) -> Path:
    """Save generated chunks to JSON.

    Args:
        chunks: List of Chunk objects.
        output_dir: Target directory path.

    Returns:
        Path to saved JSON file.
    """
    out_dir_path = Path(output_dir)
    out_dir_path.mkdir(parents=True, exist_ok=True)

    if not chunks:
        raise ValueError("Cannot save empty chunk list")

    doc_id = chunks[0].doc_id
    out_file = out_dir_path / f"{doc_id}_chunks.json"

    parents = [c for c in chunks if c.is_parent]
    children = [c for c in chunks if not c.is_parent]
    child_tokens = [c.token_count for c in children]

    stats = {
        "doc_id": doc_id,
        "total_chunks": len(chunks),
        "parent_chunks_count": len(parents),
        "child_chunks_count": len(children),
        "token_stats": {
            "child_min_tokens": min(child_tokens) if child_tokens else 0,
            "child_max_tokens": max(child_tokens) if child_tokens else 0,
            "child_avg_tokens": round(sum(child_tokens) / len(child_tokens), 1) if child_tokens else 0,
        },
        "chunks": [c.to_dict() for c in chunks],
    }

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)

    return out_file
