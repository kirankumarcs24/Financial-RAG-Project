"""FastAPI application for the Structure-Aware Hybrid RAG system.

Endpoints
---------
GET  /health    — service readiness and configuration status (no secrets exposed)
POST /ask       — full RAG pipeline: retrieve + generate + cite
POST /retrieve  — retrieve evidence chunks without LLM generation

CORS origins are controlled by the CORS_ALLOW_ORIGINS environment variable
(comma-separated list).  The default is an empty list — no cross-origin
access — which is intentionally restrictive for production.  Set the variable
to, e.g., "http://localhost:3000" for local React development.
"""

import logging
import os
from typing import List

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.dependencies import get_generator, get_retriever
from src.api.models import (
    AskRequest,
    AskResponse,
    GenerateRequest,
    HealthResponse,
    RetrieveRequest,
    RetrieveResponse,
)
from src.api.router import handle_ask, handle_generate, handle_health, handle_retrieve
from src.generation.generator import RegulatoryGenerator
from src.retrieval.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)


def _cors_origins() -> List[str]:
    """Read allowed CORS origins from CORS_ALLOW_ORIGINS (comma-separated).

    Returns an empty list when the variable is absent or blank — no
    cross-origin access is permitted (safe production default).
    """
    raw = os.getenv("CORS_ALLOW_ORIGINS", "").strip()
    if not raw:
        return []
    return [o.strip() for o in raw.split(",") if o.strip()]


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    app = FastAPI(
        title="Indian Financial Regulatory RAG API",
        description=(
            "Structure-Aware Hybrid Retrieval-Augmented Generation for "
            "Indian Financial Regulatory Question Answering (RBI · SEBI · IRDAI)."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    origins = _cors_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Internal server error: {type(exc).__name__}"},
        )

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health() -> HealthResponse:
        """Service readiness and configuration status. Never exposes secrets."""
        return handle_health()

    @app.post("/ask", response_model=AskResponse, tags=["Question Answering"])
    def ask(
        body: AskRequest,
        retriever: HybridRetriever = Depends(get_retriever),
        generator: RegulatoryGenerator = Depends(get_generator),
    ) -> AskResponse:
        """Full RAG pipeline: retrieve evidence, generate grounded answer, validate citations."""
        return handle_ask(body, retriever, generator)

    @app.post("/retrieve", response_model=RetrieveResponse, tags=["Retrieval"])
    def retrieve(
        body: RetrieveRequest,
        retriever: HybridRetriever = Depends(get_retriever),
    ) -> RetrieveResponse:
        """Retrieve regulatory evidence chunks without LLM generation."""
        return handle_retrieve(body, retriever)

    @app.post("/generate", response_model=AskResponse, tags=["Question Answering"])
    def generate(
        body: GenerateRequest,
        retriever: HybridRetriever = Depends(get_retriever),
        generator: RegulatoryGenerator = Depends(get_generator),
    ) -> AskResponse:
        """Synthesize a grounded answer from already-retrieved chunk IDs without repeating retrieval."""
        return handle_generate(body, retriever, generator)

    return app


app = create_app()
