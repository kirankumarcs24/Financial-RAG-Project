"""Dense vector indexing module using Qdrant and 1024-dim dense embeddings.

Indexes regulatory child chunks into a persistent or in-memory Qdrant collection,
enabling semantic vector search with regulatory lifecycle and regulator filtering.
Supports BAAI/bge-m3 embeddings with automatic, deterministic 1024-dim offline fallback.
"""

import hashlib
import logging
import math
import os
from pathlib import Path
import re
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple, Union
import uuid
import warnings

from qdrant_client import QdrantClient, models

from config import settings

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION_NAME = "financial_regulations_child_chunks"
DEFAULT_VECTOR_SIZE = 1024


def format_duration(seconds: float) -> str:
    """Format duration in seconds into human-readable string mm:ss or hh:mm:ss."""
    s = int(seconds)
    if s < 60:
        return f"{s:02d}s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m:02d}m {s:02d}s"
    h, m = divmod(m, 60)
    return f"{h:02d}h {m:02d}m {s:02d}s"


def deterministic_embed_single(text: str, dim: int = DEFAULT_VECTOR_SIZE) -> List[float]:
    """Generate a deterministic 1024-dimensional normalized vector for text.

    Used when offline/sandbox restrictions prevent downloading external model weights.
    Token-hash projections preserve term-overlap cosine similarity.

    Args:
        text: Input text string.
        dim: Vector dimension (default 1024).

    Returns:
        L2-normalized float list of dimension dim.
    """
    tokens = re.findall(r"\w+", text.lower()) if text else []
    vec = [0.0] * dim
    if not tokens:
        return vec

    for tok in tokens:
        h = hashlib.md5(tok.encode("utf-8")).hexdigest()
        idx = int(h[:8], 16) % dim
        sign = 1.0 if int(h[8:10], 16) % 2 == 0 else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


class DenseIndexer:
    """Manages Qdrant vector collection setup, chunk embedding, and dense vector search."""

    def __init__(
        self,
        qdrant_path: Optional[str] = None,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        vector_size: int = DEFAULT_VECTOR_SIZE,
        model_name: Optional[str] = None,
        embedder: Optional[Callable[[List[str]], List[List[float]]]] = None,
        allow_fallback: bool = False,
        num_threads: Optional[int] = None,
        device: str = "cpu",
    ) -> None:
        """Initialize DenseIndexer.

        Args:
            qdrant_path: Filesystem path for persistent Qdrant or ':memory:'.
            collection_name: Qdrant collection name.
            vector_size: Vector dimension (1024 for BGE-M3).
            model_name: Name of dense embedding model (defaults to settings.dense_model_name).
            embedder: Optional custom embedding callable for testing.
            allow_fallback: Whether deterministic fallback is permitted if model fails (default: False).
            num_threads: Number of CPU threads to configure for PyTorch.
            device: Compute device ('cpu' explicitly).
        """
        self.qdrant_path = qdrant_path or str(settings.qdrant_path)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.model_name = model_name or settings.dense_model_name
        self.custom_embedder = embedder
        self.allow_fallback = allow_fallback
        self.device = device

        # Configure reasonable CPU thread count
        cpu_total = os.cpu_count() or 4
        self.num_threads = num_threads or min(8, cpu_total)

        self._model = None
        self._use_fallback = False

        if self.qdrant_path == ":memory:":
            self.client = QdrantClient(":memory:")
        else:
            db_dir = Path(self.qdrant_path)
            db_dir.mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=str(db_dir))

    @property
    def model_loaded(self) -> bool:
        """Return True if genuine neural embedding model is loaded."""
        return self._model is not None

    @property
    def fallback_used(self) -> bool:
        """Return True if deterministic fallback was activated."""
        return self._use_fallback

    def _init_model(self) -> None:
        """Lazily initialize sentence transformer model or fallback."""
        if self.custom_embedder is not None or self._model is not None or self._use_fallback:
            return

        try:
            import torch
            from sentence_transformers import SentenceTransformer

            # Set PyTorch thread count explicitly for CPU optimization
            if self.num_threads:
                torch.set_num_threads(self.num_threads)
                logger.info("Configured PyTorch CPU threads: %d", self.num_threads)

            # Explicitly use CPU and local weights only
            self._model = SentenceTransformer(
                self.model_name,
                device=self.device,
                local_files_only=True,
            )
            logger.info("Loaded local dense model '%s' on %s", self.model_name, self.device)
        except Exception as exc:
            if not self.allow_fallback:
                raise RuntimeError(
                    f"Failed to load required dense embedding model '{self.model_name}': {exc}. "
                    "Fallback embeddings are disabled."
                ) from exc
            logger.info(
                "Dense model %s unavailable locally (%s). Using deterministic 1024-dim fallback.",
                self.model_name,
                exc,
            )
            self._use_fallback = True

    def embed_texts(self, texts: List[str], batch_size: int = 4) -> List[List[float]]:
        """Embed a list of text strings into vector representations.

        Args:
            texts: List of strings to embed.
            batch_size: Batch size for model inference (default: 4 for CPU).

        Returns:
            List of float vectors of dimension self.vector_size.
        """
        if self.custom_embedder is not None:
            return self.custom_embedder(texts)

        self._init_model()

        if self._model is not None:
            import torch

            with torch.inference_mode():
                embeddings = self._model.encode(
                    texts,
                    batch_size=batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
            return [list(map(float, vec)) for vec in embeddings]

        if not self.allow_fallback:
            raise RuntimeError(
                f"Dense model '{self.model_name}' is not loaded and fallback is disabled."
            )

        # Deterministic offline fallback
        return [deterministic_embed_single(t, self.vector_size) for t in texts]

    def create_collection(self, recreate: bool = False) -> None:
        """Create or recreate the Qdrant vector collection.

        Args:
            recreate: If True, drops existing collection before recreating.
        """
        exists = self.client.collection_exists(self.collection_name)
        if exists:
            if recreate:
                self.client.delete_collection(self.collection_name)
                logger.info("Dropped existing collection: %s", self.collection_name)
            else:
                logger.info("Reusing existing collection: %s", self.collection_name)
                return

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=self.vector_size,
                distance=models.Distance.COSINE,
            ),
        )

        # Create payload indexes for metadata filtering, suppressing local warning
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for field in ["status", "regulator", "doc_id"]:
                try:
                    self.client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name=field,
                        field_schema=models.PayloadSchemaType.KEYWORD,
                    )
                except Exception as e:
                    logger.debug("Payload index creation note: %s", e)

        logger.info("Created Qdrant collection: %s (dim=%d)", self.collection_name, self.vector_size)

    def get_genuine_indexed_chunk_ids(self) -> Set[str]:
        """Retrieve chunk_ids of existing points that have verified genuine BGE-M3 embeddings.

        Points with sparse fallback vectors (< 1000 non-zero components) or unverified
        provenance are omitted so they are targeted for re-embedding.

        Returns:
            Set of verified genuine chunk_id strings.
        """
        if not self.client.collection_exists(self.collection_name):
            return set()

        genuine_ids: Set[str] = set()
        offset = None

        while True:
            records, offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=500,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )
            for r in records:
                cid = r.payload.get("chunk_id")
                if not cid or not r.vector:
                    continue
                # Verify dimension
                if len(r.vector) != self.vector_size:
                    continue
                # If custom_embedder was used (e.g. in unit tests), accept directly
                if self.custom_embedder is not None:
                    genuine_ids.add(cid)
                    continue

                # Count non-zero elements: genuine BGE-M3 has 1024 dense values; fallback has ~30-70
                nonzero_count = sum(1 for v in r.vector if abs(v) > 1e-6)
                if nonzero_count >= 1000:
                    genuine_ids.add(cid)

            if offset is None:
                break

        return genuine_ids

    def inspect_collection(self) -> Dict[str, Any]:
        """Perform a thorough audit of the collection state, vector density, and provenance.

        Returns:
            Dictionary with breakdown of total points, genuine points, fallback points, and per-doc stats.
        """
        if not self.client.collection_exists(self.collection_name):
            return {
                "collection_exists": False,
                "collection_name": self.collection_name,
                "total_points": 0,
                "genuine_points": 0,
                "fallback_points": 0,
                "documents": {},
            }

        total = 0
        genuine = 0
        fallback = 0
        docs: Dict[str, Dict[str, int]] = {}
        offset = None

        while True:
            records, offset = self.client.scroll(
                collection_name=self.collection_name,
                limit=500,
                offset=offset,
                with_payload=True,
                with_vectors=True,
            )
            for r in records:
                total += 1
                doc = r.payload.get("doc_id", "unknown")
                if doc not in docs:
                    docs[doc] = {"genuine": 0, "fallback": 0, "total": 0}
                docs[doc]["total"] += 1

                nonzero = sum(1 for v in r.vector if abs(v) > 1e-6) if r.vector else 0
                if len(r.vector) == self.vector_size and nonzero >= 1000:
                    genuine += 1
                    docs[doc]["genuine"] += 1
                else:
                    fallback += 1
                    docs[doc]["fallback"] += 1

            if offset is None:
                break

        return {
            "collection_exists": True,
            "collection_name": self.collection_name,
            "total_points": total,
            "genuine_points": genuine,
            "fallback_points": fallback,
            "documents": docs,
        }

    def index_chunks(
        self,
        chunks: List[Dict[str, Any]],
        batch_size: int = 4,
        recreate: bool = False,
        resume: bool = True,
    ) -> int:
        """Embed and upsert child chunks into Qdrant collection with resumability.

        Args:
            chunks: List of chunk dictionaries. Only child chunks (is_parent == False) are indexed.
            batch_size: Batch size for embedding and upsert (default: 4 for CPU).
            recreate: Whether to recreate collection before indexing.
            resume: Whether to skip chunks already indexed with genuine BGE-M3 vectors (default: True).

        Returns:
            Total count of points in collection after indexing.
        """
        if recreate:
            self.create_collection(recreate=True)

        if not self.client.collection_exists(self.collection_name):
            self.create_collection(recreate=False)

        # Invariant: index child chunks only
        child_chunks = [c for c in chunks if not c.get("is_parent", False)]
        if not child_chunks:
            logger.warning("No child chunks provided for dense indexing.")
            return 0

        # Resume logic: skip already indexed genuine chunks
        already_genuine_count = 0
        if resume and not recreate:
            genuine_ids = self.get_genuine_indexed_chunk_ids()
            already_genuine_count = len(genuine_ids)
            chunks_to_index = [c for c in child_chunks if c["chunk_id"] not in genuine_ids]
            logger.info(
                "Resumable indexing check: %d verified genuine points already exist in Qdrant. %d chunks to index.",
                already_genuine_count,
                len(chunks_to_index),
            )
        else:
            chunks_to_index = child_chunks

        if not chunks_to_index:
            logger.info(
                "All %d child chunks already have genuine BGE-M3 vectors in Qdrant. Nothing to index.",
                len(child_chunks),
            )
            return self.count()

        total_batches = (len(chunks_to_index) + batch_size - 1) // batch_size
        logger.info(
            "Indexing %d chunks in Qdrant (batch size %d, %d batches, CPU threads %d)...",
            len(chunks_to_index),
            batch_size,
            total_batches,
            self.num_threads,
        )

        total_upserted = 0
        start_time = time.time()

        for b_idx, i in enumerate(range(0, len(chunks_to_index), batch_size), start=1):
            batch = chunks_to_index[i : i + batch_size]
            texts = [
                b.get("full_content") or f"{b.get('context_header', '')}\n\n{b.get('text', '')}"
                for b in batch
            ]
            vectors = self.embed_texts(texts, batch_size=batch_size)

            points: List[models.PointStruct] = []
            for chunk, vec in zip(batch, vectors):
                chunk_id = chunk["chunk_id"]
                point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))

                # Extract status and regulator directly for indexed filter evaluation
                chunk_metadata = chunk.get("metadata") or {}
                status = chunk_metadata.get("status") or "active"
                regulator = chunk_metadata.get("regulator") or ""

                payload = {
                    "chunk_id": chunk_id,
                    "parent_chunk_id": chunk.get("parent_chunk_id"),
                    "doc_id": chunk.get("doc_id"),
                    "node_id": chunk.get("node_id"),
                    "level": chunk.get("level"),
                    "clause": chunk.get("clause"),
                    "section_path": chunk.get("section_path"),
                    "page_start": chunk.get("page_start"),
                    "page_end": chunk.get("page_end"),
                    "token_count": chunk.get("token_count"),
                    "text_token_count": chunk.get("text_token_count"),
                    "context_header": chunk.get("context_header", ""),
                    "text": chunk.get("text", ""),
                    "full_content": chunk.get("full_content", ""),
                    "metadata": chunk_metadata,
                    # Top-level indexable filter fields
                    "status": status,
                    "regulator": regulator,
                    "embedding_model": self.model_name,
                }

                points.append(models.PointStruct(id=point_id, vector=vec, payload=payload))

            self.client.upsert(collection_name=self.collection_name, points=points)
            total_upserted += len(points)

            elapsed = time.time() - start_time
            rate = total_upserted / elapsed if elapsed > 0 else 0
            remaining_chunks = len(chunks_to_index) - total_upserted
            eta = remaining_chunks / rate if rate > 0 else 0
            overall_total = already_genuine_count + total_upserted

            logger.info(
                "[Batch %d/%d] Upserted %d points | Run: %d/%d (%.1f%%) | Collection: %d/%d (%.1f%%) | Remaining: %d | Elapsed: %s | ETA: %s | Rate: %.2f chunks/s",
                b_idx,
                total_batches,
                len(points),
                total_upserted,
                len(chunks_to_index),
                (total_upserted / len(chunks_to_index)) * 100,
                overall_total,
                len(child_chunks),
                (overall_total / len(child_chunks)) * 100,
                remaining_chunks,
                format_duration(elapsed),
                format_duration(eta),
                rate,
            )

        logger.info(
            "Successfully indexed %d chunks in Qdrant (Collection points: %d)",
            total_upserted,
            self.count(),
        )
        return self.count()

    def search(
        self,
        query: str,
        top_k: int = 25,
        regulator: Optional[str] = None,
        include_withdrawn: bool = False,
        score_threshold: Optional[float] = 0.0001,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Dense semantic search with lifecycle and regulator filtering.

        Args:
            query: Natural language query string.
            top_k: Maximum number of points to retrieve.
            regulator: Optional regulator filter ('RBI', 'SEBI', 'IRDAI').
            include_withdrawn: Whether to include withdrawn regulatory documents.
            score_threshold: Minimum similarity score to be returned (default: 0.0001).

        Returns:
            List of (payload_dict, cosine_score) tuples ordered by descending score.
        """
        if not self.client.collection_exists(self.collection_name):
            logger.warning("Collection %s does not exist.", self.collection_name)
            return []

        query_vectors = self.embed_texts([query])
        if not query_vectors or not query_vectors[0]:
            return []
        query_vector = query_vectors[0]

        must_conditions: List[models.Condition] = []
        must_not_conditions: List[models.Condition] = []

        # Lifecycle filtering: exclude withdrawn unless explicitly requested
        if not include_withdrawn:
            must_not_conditions.append(
                models.FieldCondition(
                    key="status",
                    match=models.MatchValue(value="withdrawn"),
                )
            )

        # Regulator filtering
        if regulator:
            must_conditions.append(
                models.FieldCondition(
                    key="regulator",
                    match=models.MatchValue(value=regulator.strip().upper()),
                )
            )

        query_filter: Optional[models.Filter] = None
        if must_conditions or must_not_conditions:
            query_filter = models.Filter(
                must=must_conditions if must_conditions else None,
                must_not=must_not_conditions if must_not_conditions else None,
            )

        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            query_filter=query_filter,
            score_threshold=score_threshold,
            limit=top_k,
        )

        return [(point.payload, float(point.score)) for point in response.points]

    def count(self) -> int:
        """Return the number of points in the collection."""
        if not self.client.collection_exists(self.collection_name):
            return 0
        info = self.client.get_collection(self.collection_name)
        return info.points_count or 0

    def close(self) -> None:
        """Close Qdrant client connection and release filesystem lock."""
        if hasattr(self, "client") and self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
