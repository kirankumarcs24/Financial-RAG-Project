"""Configuration module for structure-aware hybrid RAG.

Handles environment variables, tunable retrieval and chunking parameters,
and filesystem path definitions for regulatory document processing.
"""

from enum import Enum
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load environment variables from .env file
load_dotenv()

BASE_DIR: Path = Path(__file__).resolve().parent


class DocumentStatus(str, Enum):
    """Status lifecycle for regulatory documents."""
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


class Settings(BaseModel):
    """Application settings and tunable RAG parameters."""

    # Project directories
    base_dir: Path = BASE_DIR
    data_raw_dir: Path = BASE_DIR / "data" / "raw_pdfs"
    data_processed_dir: Path = BASE_DIR / "data" / "processed"
    papers_dir: Path = BASE_DIR / "papers"

    # API Keys & DB Config
    gemini_api_key: Optional[str] = Field(
        default_factory=lambda: (
            os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or ""
        ).strip()
    )
    gemini_model_name: str = Field(
        default_factory=lambda: (os.getenv("GEMINI_MODEL_NAME") or "gemini-3.5-flash").strip()
    )
    gemini_fallback_models: list[str] = Field(
        default_factory=lambda: [
            m.strip()
            for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.6-flash,gemini-3.5-flash-lite").split(",")
            if m.strip()
        ],
        description="Fallback Gemini models tried only after the primary model exhausts transient retries.",
    )
    gemini_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_TIMEOUT_SECONDS", "18.0")),
        ge=1.0,
        description="Per-request HTTP timeout in seconds for Gemini API calls.",
    )
    gemini_total_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_TOTAL_TIMEOUT_SECONDS", "45.0")),
        ge=1.0,
        description="Overall generation time budget in seconds across initial attempt, retries, and fallbacks.",
    )
    gemini_max_retries: int = Field(
        default_factory=lambda: min(2, max(0, int(os.getenv("GEMINI_MAX_RETRIES", "2")))),
        ge=0,
        le=2,
        description="Maximum retry attempts after initial failure for transient Gemini API errors (capped at 2).",
    )
    gemini_retry_backoff_seconds: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_RETRY_BACKOFF_SECONDS", "1.0")),
        ge=0.0,
        description="Base exponential backoff delay in seconds for transient Gemini API retries.",
    )
    gemini_retry_jitter_ratio: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_RETRY_JITTER_RATIO", "0.15")),
        ge=0.0,
        le=1.0,
        description="Maximum random jitter ratio applied on top of exponential backoff delay.",
    )
    gemini_max_retry_delay_seconds: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_MAX_RETRY_DELAY_SECONDS", "15.0")),
        ge=0.1,
        description="Upper cap in seconds for any single retry sleep (including API-suggested delays).",
    )
    openai_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "")
    )
    qdrant_path: str = Field(
        default_factory=lambda: os.getenv("QDRANT_PATH", str(BASE_DIR / "data" / "qdrant_db"))
    )

    # Isolated Deep Company Analysis Paths (strictly separate from regulatory indexes)
    company_data_dir: Path = BASE_DIR / "data" / "company"
    company_db_path: str = Field(
        default_factory=lambda: os.getenv(
            "COMPANY_DB_PATH",
            str(BASE_DIR / "data" / "company" / "company_financials.db"),
        )
    )
    company_bm25_dir: Path = BASE_DIR / "data" / "company" / "bm25_index"
    company_qdrant_path: str = Field(
        default_factory=lambda: os.getenv(
            "COMPANY_QDRANT_PATH",
            str(BASE_DIR / "data" / "company" / "qdrant_db"),
        )
    )

    # Tunable Chunking Parameters (500-800 tokens, 50-100 overlap)
    chunk_size: int = Field(
        default=600,
        ge=500,
        le=800,
        description="Chunk size in tokens (allowed range: 500-800)",
    )
    chunk_overlap: int = Field(
        default=80,
        ge=50,
        le=100,
        description="Chunk overlap in tokens (allowed range: 50-100)",
    )

    # Tunable Retrieval Parameters
    top_k: int = Field(
        default=25,
        ge=1,
        description="Number of candidate chunks to retrieve initially",
    )
    rerank_top_n: int = Field(
        default=5,
        ge=1,
        description="Number of top chunks to retain after reranking",
    )
    rrf_k: int = Field(
        default=60,
        ge=1,
        description="Reciprocal Rank Fusion smoothing parameter k",
    )
    multi_query_count: int = Field(
        default_factory=lambda: min(4, max(1, int(os.getenv("MULTI_QUERY_COUNT", "4")))),
        ge=1,
        le=4,
        description="Maximum number of alternative search queries generated per user question (capped at 4).",
    )
    multi_query_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("MULTI_QUERY_TIMEOUT_SECONDS", "10.0")),
        ge=1.0,
        description="HTTP timeout in seconds for multi-query expansion calls.",
    )

    # Downstream language filtering
    only_languages: list[str] = Field(
        default=["en"],
        description="Allowed languages for downstream chunking and indexing.",
    )

    # Embedding and Generation Models
    dense_model_name: str = "BAAI/bge-m3"
    llm_model_name: str = "gpt-4o-mini"

    # Strict Grounding Compliance
    insufficient_evidence_message: str = (
        "I could not find enough information in the available official documents to answer this confidently."
    )


# Global settings singleton
settings = Settings()

# Top-level constant for convenient import
ONLY_LANGUAGES: list[str] = settings.only_languages
