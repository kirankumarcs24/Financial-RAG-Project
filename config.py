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
        default_factory=lambda: os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
    )
    gemini_model_name: str = Field(
        default_factory=lambda: os.getenv("GEMINI_MODEL_NAME", "gemini-3.8-flash")
    )
    gemini_max_retries: int = Field(
        default_factory=lambda: int(os.getenv("GEMINI_MAX_RETRIES", "2")),
        ge=0,
        le=5,
        description="Maximum retry attempts after initial failure for transient Gemini API errors.",
    )
    gemini_retry_backoff_seconds: float = Field(
        default_factory=lambda: float(os.getenv("GEMINI_RETRY_BACKOFF_SECONDS", "1.0")),
        ge=0.0,
        description="Base exponential backoff delay in seconds for transient Gemini API retries.",
    )
    openai_api_key: Optional[str] = Field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "")
    )
    qdrant_path: str = Field(
        default_factory=lambda: os.getenv("QDRANT_PATH", str(BASE_DIR / "data" / "qdrant_db"))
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
        "I could not find sufficient information in the available regulatory documents."
    )


# Global settings singleton
settings = Settings()

# Top-level constant for convenient import
ONLY_LANGUAGES: list[str] = settings.only_languages
