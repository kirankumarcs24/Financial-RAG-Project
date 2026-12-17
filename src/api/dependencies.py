"""FastAPI dependency injection for lazy-loaded retriever and generator singletons.

Both services are initialised on first use, not at import time, so importing
the FastAPI application does not trigger BGE-M3 loading or require a Gemini
API key to be present.  Tests override these dependencies via app.dependency_overrides.
Thread locks ensure concurrent first requests (e.g. parallel /ask + /retrieve)
never race on the local Qdrant storage lock.
"""

import logging
import threading
from typing import Optional

from src.company.company_rag import CompanyRAG
from src.company.database import CompanyDatabase
from src.company.report_builder import CompanyReportBuilder
from src.company.seed_data import seed_verified_companies
from src.generation.generator import RegulatoryGenerator
from src.insurance.chat_assistant import InMemoryInsuranceChatStore
from src.insurance.insurance_rag import InMemoryPolicyStore
from src.regulatory.source_registry import RegulatorySourceRegistry
from src.regulatory.user_doc_store import InMemoryUserRegDocStore
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.query_generator import MultiQueryGenerator

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Module-level singletons and initialization locks
# ---------------------------------------------------------------------------
_retriever: Optional[HybridRetriever] = None
_generator: Optional[RegulatoryGenerator] = None
_query_generator: Optional[MultiQueryGenerator] = None
_company_db: Optional[CompanyDatabase] = None
_company_rag: Optional[CompanyRAG] = None
_company_report_builder: Optional[CompanyReportBuilder] = None
_insurance_store: Optional[InMemoryPolicyStore] = None
_insurance_chat_store: Optional[InMemoryInsuranceChatStore] = None
_regulatory_registry: Optional[RegulatorySourceRegistry] = None
_user_reg_doc_store: Optional[InMemoryUserRegDocStore] = None
_retriever_lock = threading.Lock()
_generator_lock = threading.Lock()
_query_generator_lock = threading.Lock()
_company_db_lock = threading.Lock()
_company_rag_lock = threading.Lock()
_company_report_lock = threading.Lock()
_insurance_store_lock = threading.Lock()
_insurance_chat_store_lock = threading.Lock()
_regulatory_registry_lock = threading.Lock()
_user_reg_doc_store_lock = threading.Lock()


def get_retriever() -> HybridRetriever:
    """Return the shared HybridRetriever, loading it once in a thread-safe manner."""
    global _retriever
    if _retriever is None:
        with _retriever_lock:
            if _retriever is None:
                logger.info("Initialising HybridRetriever (first request) …")
                _retriever = HybridRetriever.load_default()
                logger.info("HybridRetriever ready.")
    return _retriever


def get_generator() -> RegulatoryGenerator:
    """Return the shared RegulatoryGenerator, initialising it once in a thread-safe manner."""
    global _generator
    if _generator is None:
        with _generator_lock:
            if _generator is None:
                logger.info("Initialising RegulatoryGenerator (first request) …")
                _generator = RegulatoryGenerator()
                logger.info("RegulatoryGenerator ready (has_key=%s).", _generator.has_key)
    return _generator


def get_query_generator() -> MultiQueryGenerator:
    """Return a MultiQueryGenerator sharing the singleton RegulatoryGenerator Gemini client."""
    global _query_generator
    if _query_generator is None:
        with _query_generator_lock:
            if _query_generator is None:
                _query_generator = MultiQueryGenerator(generator=get_generator())
    return _query_generator


def get_company_db() -> CompanyDatabase:
    """Return the isolated CompanyDatabase singleton, idempotently ensuring verified catalogue seeding."""
    global _company_db
    if _company_db is None:
        with _company_db_lock:
            if _company_db is None:
                db = CompanyDatabase()
                seed_verified_companies(db)
                _company_db = db
    return _company_db


def get_company_rag() -> CompanyRAG:
    """Return the isolated CompanyRAG singleton pointing strictly to data/company/."""
    global _company_rag
    if _company_rag is None:
        with _company_rag_lock:
            if _company_rag is None:
                _company_rag = CompanyRAG(db=get_company_db())
    return _company_rag


def get_company_report_builder() -> CompanyReportBuilder:
    """Return CompanyReportBuilder sharing get_generator()'s single Gemini client."""
    global _company_report_builder
    if _company_report_builder is None:
        with _company_report_lock:
            if _company_report_builder is None:
                _company_report_builder = CompanyReportBuilder(
                    db=get_company_db(),
                    rag=get_company_rag(),
                    generator=get_generator(),
                )
    return _company_report_builder


def get_insurance_store() -> InMemoryPolicyStore:
    """Return the isolated in-memory store for uploaded insurance policies."""
    global _insurance_store
    if _insurance_store is None:
        with _insurance_store_lock:
            if _insurance_store is None:
                _insurance_store = InMemoryPolicyStore()
    return _insurance_store


def get_insurance_chat_store() -> InMemoryInsuranceChatStore:
    """Return the isolated in-memory store for conversational insurance threads."""
    global _insurance_chat_store
    if _insurance_chat_store is None:
        with _insurance_chat_store_lock:
            if _insurance_chat_store is None:
                _insurance_chat_store = InMemoryInsuranceChatStore()
    return _insurance_chat_store


def get_regulatory_registry() -> RegulatorySourceRegistry:
    """Return the RegulatorySourceRegistry singleton (SQLite catalog + baseline docs)."""
    global _regulatory_registry
    if _regulatory_registry is None:
        with _regulatory_registry_lock:
            if _regulatory_registry is None:
                _regulatory_registry = RegulatorySourceRegistry()
    return _regulatory_registry


def get_user_reg_doc_store() -> InMemoryUserRegDocStore:
    """Return the isolated in-memory store for user-uploaded regulatory PDFs."""
    global _user_reg_doc_store
    if _user_reg_doc_store is None:
        with _user_reg_doc_store_lock:
            if _user_reg_doc_store is None:
                _user_reg_doc_store = InMemoryUserRegDocStore()
    return _user_reg_doc_store


def reset_singletons() -> None:
    """Reset cached singletons — used only during testing."""
    global _retriever, _generator, _query_generator, _company_db, _company_rag, _company_report_builder, _insurance_store, _insurance_chat_store, _regulatory_registry, _user_reg_doc_store
    with _retriever_lock:
        _retriever = None
    with _generator_lock:
        _generator = None
    with _query_generator_lock:
        _query_generator = None
    with _company_report_lock:
        _company_report_builder = None
    with _insurance_store_lock:
        _insurance_store = None
    with _insurance_chat_store_lock:
        _insurance_chat_store = None
    with _regulatory_registry_lock:
        _regulatory_registry = None
    with _user_reg_doc_store_lock:
        _user_reg_doc_store = None
    with _company_rag_lock:
        if _company_rag is not None:
            _company_rag.close()
        _company_rag = None
    with _company_db_lock:
        if _company_db is not None:
            _company_db.close()
        _company_db = None
