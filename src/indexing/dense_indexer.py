"""Dense vector indexing module using Qdrant and 1024-dim dense embeddings.

Indexes regulatory child chunks into a persistent or in-memory Qdrant collection,
enabling semantic vector search with regulatory lifecycle and regulator filtering.
Supports BAAI/bge-m3 embeddings with automatic, deterministic 1024-dim offline fallback.
"""

from array import array
import hashlib
import logging
import math
import os
from pathlib import Path
import re
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union
import uuid
import warnings

from qdrant_client import QdrantClient, models

from config import settings

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION_NAME = "financial_regulations_child_chunks"
DEFAULT_VECTOR_SIZE = 1024

_MODEL_CACHE: Dict[Tuple[str, str, int], Any] = {}
_MODEL_CACHE_LOCK = threading.Lock()
_MODEL_INFER_LOCK = threading.Lock()


def clear_dense_model_cache() -> None:
    """Clear the shared in-process SentenceTransformer model cache (useful in tests)."""
    with _MODEL_CACHE_LOCK:
        _MODEL_CACHE.clear()


class EmbeddingCache:
    """SQLite-backed SHA-256 vector cache keyed by (model_name, max_seq_length, embed_text)."""

    def __init__(self, db_path: Union[str, Path], vector_size: int = DEFAULT_VECTOR_SIZE) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.vector_size = vector_size
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS embedding_cache (
                cache_key TEXT PRIMARY KEY,
                model_name TEXT NOT NULL,
                max_seq_limit TEXT NOT NULL,
                text_sha256 TEXT NOT NULL,
                vector_blob BLOB NOT NULL,
                created_at REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    @staticmethod
    def build_key(model_name: str, max_seq_limit: Optional[int], text: str) -> Tuple[str, str, str]:
        seq_str = str(max_seq_limit) if max_seq_limit is not None else "default"
        text_hash = hashlib.sha256((text or "").encode("utf-8")).hexdigest()
        composite = hashlib.sha256(f"{model_name}::{seq_str}::{text_hash}".encode("utf-8")).hexdigest()
        return composite, seq_str, text_hash

    def get_many(self, cache_keys: Sequence[str]) -> Dict[str, List[float]]:
        if not cache_keys:
            return {}
        out: Dict[str, List[float]] = {}
        unique_keys = list(dict.fromkeys(cache_keys))
        with self._lock:
            for i in range(0, len(unique_keys), 200):
                batch = unique_keys[i : i + 200]
                placeholders = ",".join("?" for _ in batch)
                rows = self._conn.execute(
                    f"SELECT cache_key, vector_blob FROM embedding_cache WHERE cache_key IN ({placeholders})",
                    batch,
                ).fetchall()
                for k, blob in rows:
                    arr = array("f")
                    arr.frombytes(blob)
                    if len(arr) == self.vector_size:
                        out[k] = list(map(float, arr))
        return out

    def put_many(
        self,
        entries: Sequence[Tuple[str, str, str, str, Sequence[float]]],
    ) -> None:
        if not entries:
            return
        now_ts = time.time()
        rows = []
        for cache_key, model_name, seq_str, text_hash, vec in entries:
            if len(vec) != self.vector_size:
                continue
            arr = array("f", (float(x) for x in vec))
            rows.append((cache_key, model_name, seq_str, text_hash, arr.tobytes(), now_ts))
        if not rows:
            return
        with self._lock:
            self._conn.executemany(
                """
                INSERT INTO embedding_cache (
                    cache_key, model_name, max_seq_limit, text_sha256, vector_blob, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    vector_blob = excluded.vector_blob,
                    created_at = excluded.created_at
                """,
                rows,
            )
            self._conn.commit()

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM embedding_cache").fetchone()
            return int(row[0]) if row else 0

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except Exception:
                    pass
                self._conn = None  # type: ignore[assignment]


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
        max_seq_length: Optional[int] = None,
        cache_path: Optional[Union[str, Path]] = None,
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
            max_seq_length: Optional max sequence length override (None keeps model default).
            cache_path: Optional SQLite path for SHA-256 embedding cache.
        """
        self.qdrant_path = qdrant_path or str(settings.qdrant_path)
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.model_name = model_name or settings.dense_model_name
        self.custom_embedder = embedder
        self.allow_fallback = allow_fallback
        self.device = device
        self.max_seq_length = int(max_seq_length) if max_seq_length is not None else None
        self.cache_path = Path(cache_path) if cache_path is not None else None
        self._embedding_cache: Optional[EmbeddingCache] = (
            EmbeddingCache(self.cache_path, vector_size=self.vector_size)
            if self.cache_path is not None
            else None
        )
        self.last_index_stats: Dict[str, int] = {}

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
        """Lazily initialize or reuse cached sentence transformer model or fallback."""
        if self.custom_embedder is not None or self._model is not None or self._use_fallback:
            return

        cache_key = (self.model_name, self.device, int(self.num_threads))
        with _MODEL_CACHE_LOCK:
            cached = _MODEL_CACHE.get(cache_key)
            if cached is not None:
                self._model = cached
                logger.info("Reusing cached dense model '%s' on %s", self.model_name, self.device)
                return

        try:
            import torch
            from sentence_transformers import SentenceTransformer

            # Set PyTorch thread count explicitly for CPU optimization
            if self.num_threads:
                torch.set_num_threads(self.num_threads)
                logger.info("Configured PyTorch CPU threads: %d", self.num_threads)

            with _MODEL_CACHE_LOCK:
                cached = _MODEL_CACHE.get(cache_key)
                if cached is not None:
                    self._model = cached
                    return
                # Explicitly use CPU and local weights only
                model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                    local_files_only=True,
                )
                _MODEL_CACHE[cache_key] = model
                self._model = model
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

            with _MODEL_INFER_LOCK:
                prev_len = getattr(self._model, "max_seq_length", None)
                changed_len = (
                    self.max_seq_length is not None
                    and prev_len != self.max_seq_length
                )
                if changed_len:
                    self._model.max_seq_length = self.max_seq_length
                try:
                    with torch.inference_mode():
                        embeddings = self._model.encode(
                            texts,
                            batch_size=batch_size,
                            normalize_embeddings=True,
                            show_progress_bar=False,
                        )
                finally:
                    if changed_len and prev_len is not None:
                        self._model.max_seq_length = prev_len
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

    @staticmethod
    def _select_embed_input(chunk: Dict[str, Any]) -> str:
        return (
            chunk.get("embed_text")
            or chunk.get("full_content")
            or f"{chunk.get('context_header', '')}\n\n{chunk.get('text', '')}"
        )

    def index_chunks(
        self,
        chunks: List[Dict[str, Any]],
        batch_size: int = 4,
        recreate: bool = False,
        resume: bool = True,
        upsert_batch_size: Optional[int] = None,
        sort_by_length: bool = False,
    ) -> int:
        """Embed and upsert child chunks into Qdrant collection with resumability.

        Args:
            chunks: List of chunk dictionaries. Only child chunks (is_parent == False) are indexed.
            batch_size: Batch size for model inference (default: 4 for CPU).
            recreate: Whether to recreate collection before indexing.
            resume: Whether to skip chunks already indexed with genuine BGE-M3 vectors (default: True).
            upsert_batch_size: Optional Qdrant checkpoint size (defaults to batch_size).
            sort_by_length: Whether to sort chunks by text length before batching to minimize padding.

        Returns:
            Total count of points in collection after indexing.
        """
        if recreate:
            self.create_collection(recreate=True)

        if not self.client.collection_exists(self.collection_name):
            self.create_collection(recreate=False)

        # Invariant: index unique child chunks only
        raw_children = [c for c in chunks if not c.get("is_parent", False)]
        dedup_children: List[Dict[str, Any]] = []
        seen_ids: Set[str] = set()
        for c in raw_children:
            cid = c.get("chunk_id")
            if cid and cid not in seen_ids:
                seen_ids.add(cid)
                dedup_children.append(c)
        child_chunks = dedup_children

        if not child_chunks:
            logger.warning("No child chunks provided for dense indexing.")
            self.last_index_stats = {
                "skipped_existing": 0,
                "targeted": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "vectors_computed": 0,
                "qdrant_upserted": 0,
            }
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
            chunks_to_index = list(child_chunks)

        if not chunks_to_index:
            logger.info(
                "All %d child chunks already have genuine BGE-M3 vectors in Qdrant. Nothing to index.",
                len(child_chunks),
            )
            self.last_index_stats = {
                "skipped_existing": len(child_chunks),
                "targeted": 0,
                "cache_hits": 0,
                "cache_misses": 0,
                "vectors_computed": 0,
                "qdrant_upserted": 0,
            }
            return self.count()

        if sort_by_length:
            chunks_to_index = sorted(
                chunks_to_index,
                key=lambda c: len(self._select_embed_input(c)),
            )

        eff_upsert_bs = max(batch_size, int(upsert_batch_size)) if upsert_batch_size is not None else batch_size
        total_batches = (len(chunks_to_index) + eff_upsert_bs - 1) // eff_upsert_bs
        logger.info(
            "Indexing %d chunks in Qdrant (embed batch %d, upsert checkpoint %d, %d checkpoints, CPU threads %d, max_seq=%s)...",
            len(chunks_to_index),
            batch_size,
            eff_upsert_bs,
            total_batches,
            self.num_threads,
            self.max_seq_length or "default",
        )

        total_upserted = 0
        cache_hits = 0
        cache_misses = 0
        start_time = time.time()

        for b_idx, i in enumerate(range(0, len(chunks_to_index), eff_upsert_bs), start=1):
            batch = chunks_to_index[i : i + eff_upsert_bs]
            texts = [self._select_embed_input(b) for b in batch]

            vectors: List[Optional[List[float]]] = [None] * len(batch)
            key_tuples: List[Tuple[str, str, str]] = []
            if self._embedding_cache is not None:
                key_tuples = [
                    EmbeddingCache.build_key(self.model_name, self.max_seq_length, t)
                    for t in texts
                ]
                cached_map = self._embedding_cache.get_many([kt[0] for kt in key_tuples])
                for idx_in_batch, kt in enumerate(key_tuples):
                    if kt[0] in cached_map:
                        vectors[idx_in_batch] = cached_map[kt[0]]
                        cache_hits += 1

            miss_indices = [idx_in_batch for idx_in_batch, v in enumerate(vectors) if v is None]
            if miss_indices:
                miss_texts = [texts[idx_in_batch] for idx_in_batch in miss_indices]
                computed_vecs = self.embed_texts(miss_texts, batch_size=batch_size)
                cache_misses += len(miss_indices)

                cache_entries: List[Tuple[str, str, str, str, Sequence[float]]] = []
                for idx_in_batch, vec in zip(miss_indices, computed_vecs):
                    vectors[idx_in_batch] = vec
                    if self._embedding_cache is not None and not self._use_fallback:
                        ck, seq_s, th = key_tuples[idx_in_batch]
                        cache_entries.append((ck, self.model_name, seq_s, th, vec))
                if self._embedding_cache is not None and cache_entries:
                    self._embedding_cache.put_many(cache_entries)

            points: List[models.PointStruct] = []
            for chunk, vec in zip(batch, vectors):
                if vec is None:
                    continue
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

            if points:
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

        self.last_index_stats = {
            "skipped_existing": len(child_chunks) - len(chunks_to_index),
            "targeted": len(chunks_to_index),
            "cache_hits": cache_hits,
            "cache_misses": cache_misses,
            "vectors_computed": cache_misses,
            "qdrant_upserted": total_upserted,
        }
        logger.info(
            "Successfully indexed %d chunks in Qdrant (Collection points: %d, cache hits=%d, computed=%d)",
            total_upserted,
            self.count(),
            cache_hits,
            cache_misses,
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

        # Lifecycle filtering: exclude withdrawn/superseded unless explicitly requested
        if not include_withdrawn:
            for excluded_status in ("withdrawn", "superseded"):
                must_not_conditions.append(
                    models.FieldCondition(
                        key="status",
                        match=models.MatchValue(value=excluded_status),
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
        """Close Qdrant client connection, embedding cache, and release filesystem lock."""
        if getattr(self, "_embedding_cache", None) is not None:
            try:
                self._embedding_cache.close()  # type: ignore[union-attr]
            except Exception:
                pass
        if hasattr(self, "client") and self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
