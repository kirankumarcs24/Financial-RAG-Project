"""Structure module: hierarchical node header parsing, clause hierarchy, and table handling.

Implements structural decomposition of Indian financial regulations (RBI, SEBI, IRDAI)
into tree hierarchies (Song et al., ICCA-RAG).
"""

from src.structure.hierarchy import (
    HierarchyNode,
    build_document_hierarchy,
    count_nodes_by_level,
    flatten_tree,
    save_hierarchy_tree,
)

__all__ = [
    "HierarchyNode",
    "build_document_hierarchy",
    "count_nodes_by_level",
    "flatten_tree",
    "save_hierarchy_tree",
]
