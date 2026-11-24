import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Check, X, ShieldAlert, Cpu } from 'lucide-react';

const PIPELINE_STAGES = [
  {
    id: 'ingestion',
    step: '01',
    title: 'PDF Ingestion & Extraction',
    tech: 'PyMuPDF · pdfplumber',
    color: 'bg-blue-50/70 border-blue-200',
    iconColor: 'text-blue-700',
    stepColor: 'bg-blue-700',
    what: 'Raw regulatory PDF documents from RBI, SEBI, and IRDAI are parsed page-by-page. Text is extracted, cleaned, and classified into content categories (body text, structured tables, headers, and footers).',
    why: 'Regulatory PDFs feature inconsistent multi-column layouts, legal marginalia, and complex tabular schedules. Naive text extraction produces noisy, disordered text that corrupts retrieval.',
    solves: 'Converts unstructured PDF bytes into clean, page-indexed, and semantically segmented text streams ready for structural analysis.',
  },
  {
    id: 'hierarchy',
    step: '02',
    title: 'Regulatory Hierarchy Detection',
    tech: 'Deterministic rule-based hierarchy parser',
    color: 'bg-indigo-50/70 border-indigo-200',
    iconColor: 'text-indigo-700',
    stepColor: 'bg-indigo-700',
    what: 'The document\'s legal tree structure is parsed — Parts, Chapters, Sections, Subsections, and numbered Clauses — constructing an explicit hierarchical taxonomy of nodes.',
    why: 'Indian financial regulations derive legal meaning from their structural placement. A provision under "Chapter III > Section 10 > Clause (a)" must retain its full legislative path for valid compliance citation.',
    solves: 'Preserves the complete contextual lineage and section path for every legal rule, preventing loss of regulatory context.',
  },
  {
    id: 'chunking',
    step: '03',
    title: 'Structure-Aware Parent-Child Chunking',
    tech: 'Token-budget hierarchical splitter (tiktoken)',
    color: 'bg-violet-50/70 border-violet-200',
    iconColor: 'text-violet-700',
    stepColor: 'bg-violet-700',
    what: 'Each structural node becomes a parent chunk. Long parent sections are partitioned into smaller child chunks conforming to embedding token budgets (56–587 tokens). Each child chunk maintains a reference back to its parent node.',
    why: 'Arbitrary character splitting slices sentences and legal clauses in half. Standard chunking strips away the document title, chapter context, and page numbers needed for citations.',
    solves: 'Yields compact, high-precision child chunks for vector matching, while retaining parent-level context headers for generative reasoning.',
  },
  {
    id: 'bm25',
    step: '04',
    title: 'BM25 Sparse Lexical Indexing',
    tech: 'rank-bm25 (Okapi BM25)',
    color: 'bg-cyan-50/70 border-cyan-200',
    iconColor: 'text-cyan-700',
    stepColor: 'bg-cyan-700',
    what: 'All child chunks are indexed with Okapi BM25 based on term frequency and inverse document frequency across the entire regulatory corpus.',
    why: 'Indian financial regulations are dense with domain-specific terms, acronyms ("CDD", "FATF", "LODR"), circular reference numbers ("RBI/DOR/2025-26/169"), and specific clause identifiers that dense embeddings frequently blur.',
    solves: 'Guarantees exact-match retrieval for technical terminology and statutory clause numbers.',
  },
  {
    id: 'dense',
    step: '05',
    title: 'BGE-M3 Dense Semantic Indexing',
    tech: 'BAAI/bge-m3 · Qdrant on-disk vector database',
    color: 'bg-teal-50/70 border-teal-200',
    iconColor: 'text-teal-700',
    stepColor: 'bg-teal-700',
    what: 'Each child chunk is encoded into a 1,024-dimensional semantic embedding vector using BAAI/bge-m3 and indexed in a local, persistent Qdrant vector database collection.',
    why: 'Users frequently phrase queries in everyday language ("Can an insurance company reject my claim after 3 years?") rather than statutory text ("Section 45 indisputability clause"). BM25 fails when vocabulary differs.',
    solves: 'Enables high-recall semantic matching and paraphrase understanding across all 2,684 indexed regulatory chunks.',
  },
  {
    id: 'rrf',
    step: '06',
    title: 'Reciprocal Rank Fusion (RRF)',
    tech: 'Reciprocal Rank Fusion algorithm (k=60)',
    color: 'bg-amber-50/70 border-amber-200',
    iconColor: 'text-amber-700',
    stepColor: 'bg-amber-700',
    what: 'The ranked lists from BM25 sparse retrieval and BGE-M3 dense retrieval are fused using Reciprocal Rank Fusion: Score(d) = Σ 1 / (60 + Rank(d)). Document lifecycle filters (excluding withdrawn regulations) and regulator filters are applied during fusion.',
    why: 'BM25 scores and cosine vector similarity scores exist in non-comparable mathematical spaces. Simple score addition creates severe scale bias. RRF operates solely on rank positions.',
    solves: 'Produces a single, calibrated ranking combining BM25 keyword precision with dense semantic recall, with zero manual tuning of score weights.',
  },
  {
    id: 'reranker',
    step: '07',
    title: 'Cross-Encoder Reranking (Optional)',
    tech: 'sentence-transformers · BAAI/bge-reranker-base',
    color: 'bg-emerald-50/70 border-emerald-200',
    iconColor: 'text-emerald-700',
    stepColor: 'bg-emerald-700',
    what: 'Top-k candidates from RRF fusion are passed through a cross-encoder model that jointly scores the full query-chunk pair with deep multi-head attention.',
    why: 'Bi-encoders embed query and document independently, missing fine-grained word interactions. Cross-encoders score joint token interaction directly.',
    solves: 'Refines precision for high-ambiguity questions where multiple clauses address similar topics with subtle jurisdictional differences.',
  },
  {
    id: 'generation',
    step: '08',
    title: 'Gemini Grounded Answer Generation',
    tech: 'Google Gemini 2.5 Flash (official google-genai SDK)',
    color: 'bg-orange-50/70 border-orange-200',
    iconColor: 'text-orange-700',
    stepColor: 'bg-orange-700',
    what: 'Retrieved regulatory chunks, complete with metadata headers and hierarchical paths, are constructed into a strictly constrained prompt. Gemini is instructed to answer exclusively from the provided context and emit inline [Citation: chunk_id] tags for every factual assertion.',
    why: 'Unconstrained LLMs confabulate regulatory requirements and hallucinate non-existent sections. Strict system instructions enforce verifiable grounding and mandatory abstention when evidence is insufficient.',
    solves: 'Generates formal, objective, legally structured answers where every claim is directly tied to an explicit chunk ID.',
  },
  {
    id: 'validation',
    step: '09',
    title: 'Citation Validation & Hallucination Guard',
    tech: 'Automated post-generation cross-checker',
    color: 'bg-rose-50/70 border-rose-200',
    iconColor: 'text-rose-700',
    stepColor: 'bg-rose-700',
    what: 'Every [Citation: chunk_id] tag in the generated response is parsed and cross-checked against actual retrieved chunks: Does the chunk ID exist? Does the title, regulator, and section path in the answer match the retrieved metadata? Are any cited documents marked with status "withdrawn"?',
    why: 'Even with strict prompting, LLMs can fabricate chunk IDs or attribute provisions to the wrong authority. A second-layer validation barrier is essential for trustworthy compliance research.',
    solves: 'Detects hallucinated citations, issues specific withdrawn-regulation warnings, and marks answers as partially verified if any citation fails.',
  },
];

function StageCard({ stage }: { stage: (typeof PIPELINE_STAGES)[0] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`rounded-xl border ${stage.color} overflow-hidden transition-all duration-200`}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full text-left px-5 py-4 flex items-center gap-4 hover:bg-black/[0.01]"
        aria-expanded={open}
      >
        <span
          className={`flex-none h-8 w-8 rounded-full ${stage.stepColor} text-white text-xs font-bold flex items-center justify-center shadow-sm`}
        >
          {stage.step}
        </span>
        <div className="flex-1 min-w-0">
          <p className={`font-semibold text-sm sm:text-base ${stage.iconColor}`}>{stage.title}</p>
          <p className="text-[11px] text-gray-500 font-mono mt-0.5 truncate">{stage.tech}</p>
        </div>
        <span className="text-gray-400">
          {open ? <ChevronUp className="h-4 w-4" strokeWidth={1.5} /> : <ChevronDown className="h-4 w-4" strokeWidth={1.5} />}
        </span>
      </button>

      {open && (
        <div className="px-5 pb-5 border-t border-black/5 space-y-3.5 pt-4 bg-white/60">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1">
              What it does
            </p>
            <p className="text-sm text-gray-700 leading-relaxed">{stage.what}</p>
          </div>
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1">
              Why it's needed
            </p>
            <p className="text-sm text-gray-700 leading-relaxed">{stage.why}</p>
          </div>
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wider text-gray-400 mb-1">
              Problem it solves
            </p>
            <p className="text-sm text-gray-700 leading-relaxed">{stage.solves}</p>
          </div>
        </div>
      )}
    </div>
  );
}

export function HowItWorksPage() {
  return (
    <main className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      {/* Title */}
      <div className="mb-8">
        <p className="section-label mb-1">Architecture &amp; Methodology</p>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy mb-3">How ReguLens Works</h1>
        <p className="text-gray-600 text-sm sm:text-base leading-relaxed max-w-3xl">
          ReguLens implements a <strong>Structure-Aware Hybrid Retrieval-Augmented Generation</strong> pipeline.
          Unlike standard naive RAG systems that treat documents as flat text, ReguLens extracts and preserves the
          hierarchical legal taxonomy of Indian financial regulations (RBI, SEBI, IRDAI) from ingestion through citation.
        </p>
      </div>

      {/* Visual Pipeline Flow */}
      <div className="card p-5 sm:p-6 mb-8 bg-gradient-to-r from-navy via-navy-light to-navy text-white">
        <p className="text-xs font-semibold text-gold-light uppercase tracking-wider mb-4 flex items-center gap-1.5">
          <Cpu className="h-3.5 w-3.5 text-gold-light" /> End-to-End System Architecture
        </p>
        <div className="flex flex-wrap gap-2 items-center text-xs">
          {[
            'Official PDFs',
            'PDF Extraction',
            'Hierarchy Detection',
            'Parent-Child Chunking',
            'BM25 + BGE-M3 Retrieval',
            'RRF Fusion',
            'Optional Reranking',
            'Gemini 2.5 Flash Generation',
            'Citation Validation',
            'Grounded Response',
          ].map((item, idx) => (
            <React.Fragment key={item}>
              <span
                className={`px-3 py-1.5 rounded font-medium border ${
                  idx === 0
                    ? 'bg-gold/20 text-gold-light border-gold/40'
                    : idx === 9
                    ? 'bg-green-500/20 text-green-300 border-green-500/40'
                    : 'bg-white/10 text-white/90 border-white/10'
                }`}
              >
                {item}
              </span>
              {idx < 9 && <span className="text-white/30 text-xs font-mono">→</span>}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* Interactive 9-Stage Breakdown */}
      <div className="space-y-3 mb-10">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-500">
            Interactive Stage Breakdown (Click to expand)
          </h2>
          <span className="text-xs text-gray-400">9 Stages · Ingestion to Grounded Output</span>
        </div>
        {PIPELINE_STAGES.map((s) => (
          <StageCard key={s.id} stage={s} />
        ))}
      </div>

      {/* Why Hybrid Retrieval Section */}
      <div className="card p-6 sm:p-8 mb-8 border-gold/30">
        <h2 className="text-xl font-bold text-navy mb-4 accent-left">
          Why Hybrid Retrieval Instead of Keyword or Dense Search Alone?
        </h2>
        <p className="text-gray-600 text-sm leading-relaxed mb-6">
          Indian financial regulatory text presents a dual search challenge: it demands exact-match precision for statutory clause
          references, while simultaneously requiring semantic flexibility for natural language legal queries.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {/* BM25 */}
          <div className="rounded-xl border border-blue-200 bg-blue-50/40 p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-blue-700 uppercase tracking-wider">Sparse Search</span>
                <span className="text-[10px] font-mono text-gray-400">rank-bm25</span>
              </div>
              <h3 className="font-semibold text-navy text-sm mb-3">BM25 Keyword Matching</h3>
              <p className="text-xs text-gray-600 mb-3 leading-relaxed">
                Matches exact keywords, numbers, acronyms, and statutory clause identifiers.
              </p>
            </div>
            <div className="space-y-2 text-xs pt-3 border-t border-blue-100">
              <p className="text-green-800 flex items-start gap-1.5">
                <Check className="h-3.5 w-3.5 text-green-600 mt-0.5 shrink-0" />
                Finds "CDD", "section 10(2)", "FATF", "LODR Regulation 30" precisely.
              </p>
              <p className="text-red-800 flex items-start gap-1.5">
                <X className="h-3.5 w-3.5 text-red-600 mt-0.5 shrink-0" />
                Zero recall when user asks "customer identity verification" (vocabulary mismatch).
              </p>
            </div>
          </div>

          {/* Dense */}
          <div className="rounded-xl border border-teal-200 bg-teal-50/40 p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-teal-700 uppercase tracking-wider">Dense Search</span>
                <span className="text-[10px] font-mono text-gray-400">BAAI/bge-m3</span>
              </div>
              <h3 className="font-semibold text-navy text-sm mb-3">Dense Vector Embeddings</h3>
              <p className="text-xs text-gray-600 mb-3 leading-relaxed">
                Captures high-level semantic meaning and paraphrase intent across 1,024 dimensions.
              </p>
            </div>
            <div className="space-y-2 text-xs pt-3 border-t border-teal-100">
              <p className="text-green-800 flex items-start gap-1.5">
                <Check className="h-3.5 w-3.5 text-green-600 mt-0.5 shrink-0" />
                Understands natural language questions and conceptual legal intent.
              </p>
              <p className="text-red-800 flex items-start gap-1.5">
                <X className="h-3.5 w-3.5 text-red-600 mt-0.5 shrink-0" />
                Frequently confuses numbered sub-clauses with similar phrasing in other chapters.
              </p>
            </div>
          </div>

          {/* Hybrid RRF */}
          <div className="rounded-xl border border-gold/50 bg-gold/10 p-5 flex flex-col justify-between shadow-card">
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs font-bold text-gold-muted uppercase tracking-wider">ReguLens Approach</span>
                <span className="text-[10px] font-mono text-gold-muted">RRF (k=60)</span>
              </div>
              <h3 className="font-semibold text-navy text-sm mb-3">Hybrid RRF Fusion</h3>
              <p className="text-xs text-gray-700 mb-3 leading-relaxed">
                Reciprocal Rank Fusion merges sparse and dense rankings without score calibration.
              </p>
            </div>
            <div className="space-y-2 text-xs pt-3 border-t border-gold/20">
              <p className="text-green-900 flex items-start gap-1.5 font-medium">
                <Check className="h-3.5 w-3.5 text-green-700 mt-0.5 shrink-0" />
                Combines keyword precision with semantic recall for domain-grounded accuracy.
              </p>
              <p className="text-gray-700 flex items-start gap-1.5">
                <span className="text-gold font-bold">★</span>
                Applies regulatory lifecycle filters (withdrawn document exclusion) directly at retrieval time.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Honest Limitations Notice */}
      <div className="bg-amber-50/80 border border-amber-200 rounded-xl p-6 sm:p-7">
        <div className="flex items-center gap-2 mb-3">
          <ShieldAlert className="h-5 w-5 text-amber-700" strokeWidth={1.5} />
          <h3 className="font-bold text-amber-900 text-base">Academic Integrity &amp; Honest Limitations</h3>
        </div>
        <p className="text-xs text-amber-800 mb-4 leading-relaxed">
          Retrieval-Augmented Generation substantially mitigates hallucination by constraining model generation to real evidence chunks,
          but it does not completely eliminate errors. Researchers and students should note:
        </p>
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs text-amber-900">
          {[
            'RAG reduces but does not completely eliminate hallucinations; all citations must be independently cross-checked.',
            'Citation validation checks chunk ID existence and metadata consistency, but cannot verify semantic nuance of generative phrasing.',
            'The prototype indexes 4 representative documents (501 pages, 2,684 chunks); it is not a complete repository of Indian legal gazettes.',
            'Regulations published or amended after the ingestion dates are not retrievable without running the ingestion pipeline again.',
            'Initial query execution requires ~20–50s on local hardware due to BGE-M3 neural model loading and CPU inference.',
            'This system is an academic engineering demonstration, not certified legal counsel or official regulatory interpretation.',
          ].map((item, idx) => (
            <li key={idx} className="flex items-start gap-2 bg-amber-100/50 p-2.5 rounded border border-amber-200/60">
              <span className="font-bold text-amber-700 mt-0.5">•</span>
              <span className="leading-relaxed">{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
