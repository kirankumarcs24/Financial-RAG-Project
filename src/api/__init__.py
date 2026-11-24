"""API module: FastAPI application, request/response models, and dependency injection."""

from src.api.main import app
from src.api.models import (
    AskRequest,
    AskResponse,
    ChunkMetadata,
    CitationResponse,
    CitationValidationResponse,
    ErrorResponse,
    HealthResponse,
    RetrieveRequest,
    RetrieveResponse,
)

__all__ = [
    "app",
    "AskRequest",
    "AskResponse",
    "ChunkMetadata",
    "CitationResponse",
    "CitationValidationResponse",
    "ErrorResponse",
    "HealthResponse",
    "RetrieveRequest",
    "RetrieveResponse",
]
