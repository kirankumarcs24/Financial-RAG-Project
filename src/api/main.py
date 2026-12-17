"""FastAPI application for the Structure-Aware Hybrid RAG system.

Endpoints
---------
GET  /health    — service readiness and configuration status (no secrets exposed)
POST /ask       — full RAG pipeline: retrieve + generate + cite
POST /retrieve  — retrieve evidence chunks without LLM generation

CORS origins are controlled by the CORS_ALLOW_ORIGINS environment variable
(comma-separated list).  When unset in local development, common local Vite/React
origins (localhost/127.0.0.1 on ports 5173, 4173, 3000) are allowed automatically;
set CORS_ALLOW_ORIGINS="none" to disallow all cross-origin browser requests.
"""

import logging
import os
from typing import List

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.company_router import router as company_router
from src.api.dependencies import (
    get_generator,
    get_query_generator,
    get_retriever,
    get_user_reg_doc_store,
)
from src.api.insurance_router import router as insurance_router
from src.api.regulatory_router import router as regulatory_router
from src.regulatory.user_doc_store import InMemoryUserRegDocStore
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
from src.retrieval.query_generator import MultiQueryGenerator

logger = logging.getLogger(__name__)

_DEFAULT_LOCAL_CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def _cors_origins() -> List[str]:
    """Read allowed CORS origins from CORS_ALLOW_ORIGINS (comma-separated).

    Defaults to safe local frontend dev origins when unset so local Vite dev
    and preview servers connect out-of-the-box. Set CORS_ALLOW_ORIGINS=none
    in locked-down deployments to disable cross-origin browser access.
    """
    env_val = os.getenv("CORS_ALLOW_ORIGINS")
    if env_val is None or not env_val.strip():
        return list(_DEFAULT_LOCAL_CORS_ORIGINS)
    raw = env_val.strip()
    if raw.lower() in {"none", "off", "disabled"}:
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
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Admin-Key"],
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
        query_generator: MultiQueryGenerator = Depends(get_query_generator),
        user_doc_store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
    ) -> AskResponse:
        """Full RAG pipeline: multi-query RAG-Fusion retrieve, generate grounded answer, validate citations."""
        return handle_ask(
            body,
            retriever,
            generator,
            query_generator=query_generator,
            user_doc_store=user_doc_store,
        )

    @app.post("/retrieve", response_model=RetrieveResponse, tags=["Retrieval"])
    def retrieve(
        body: RetrieveRequest,
        retriever: HybridRetriever = Depends(get_retriever),
        query_generator: MultiQueryGenerator = Depends(get_query_generator),
        user_doc_store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
    ) -> RetrieveResponse:
        """Retrieve regulatory evidence chunks via RAG-Fusion without answer generation."""
        return handle_retrieve(
            body,
            retriever,
            query_generator=query_generator,
            user_doc_store=user_doc_store,
        )

    @app.post("/generate", response_model=AskResponse, tags=["Question Answering"])
    def generate(
        body: GenerateRequest,
        retriever: HybridRetriever = Depends(get_retriever),
        generator: RegulatoryGenerator = Depends(get_generator),
        user_doc_store: InMemoryUserRegDocStore = Depends(get_user_reg_doc_store),
    ) -> AskResponse:
        """Synthesize a grounded answer from already-retrieved chunk IDs without repeating retrieval."""
        return handle_generate(body, retriever, generator, user_doc_store=user_doc_store)

    app.include_router(company_router)
    app.include_router(insurance_router)
    app.include_router(regulatory_router)

    return app


app = create_app()
