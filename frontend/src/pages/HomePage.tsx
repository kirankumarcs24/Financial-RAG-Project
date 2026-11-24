import React from 'react';
import { HeroSection } from '../components/home/HeroSection';
import { RegulatorCards } from '../components/home/RegulatorCards';
import { SampleQuestions } from '../components/home/SampleQuestions';
import { GitBranch, Layers, Zap, Shield, FileCheck, Database, Award } from 'lucide-react';
import { Link } from 'react-router-dom';

const FEATURES = [
  {
    icon: Layers,
    title: 'Structure-Aware Chunking',
    desc: 'Documents are partitioned by their true regulatory hierarchy — chapters, sections, and sub-clauses — retaining parent context and avoiding sentence-fragmentation.',
  },
  {
    icon: GitBranch,
    title: 'Hybrid RRF Retrieval',
    desc: 'Combines BM25 sparse keyword matching for statutory clause precision with BGE-M3 dense embeddings for semantic recall, fused via Reciprocal Rank Fusion.',
  },
  {
    icon: Zap,
    title: 'Gemini Answer Grounding',
    desc: 'Answers are generated strictly from retrieved regulatory evidence. Every assertion requires an explicit inline citation tag linked directly to a chunk ID.',
  },
  {
    icon: Shield,
    title: 'Citation Validation Barrier',
    desc: 'An automated post-generation guard cross-checks every cited chunk ID and metadata field against retrieved sources to detect hallucinated citations.',
  },
];

export function HomePage() {
  return (
    <main>
      <HeroSection />

      {/* Feature highlights strip */}
      <section className="bg-white border-b border-gray-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
            {FEATURES.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="flex flex-col gap-3">
                <div className="h-10 w-10 rounded-lg bg-gold/15 border border-gold/25 flex items-center justify-center">
                  <Icon className="h-5 w-5 text-gold-muted" strokeWidth={1.5} />
                </div>
                <h3 className="font-semibold text-navy text-base">{title}</h3>
                <p className="text-gray-500 text-sm leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* System Information & Real Project Metrics Section */}
      <section className="bg-ivory border-b border-ivory-darker py-14">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl mb-10">
            <span className="section-label mb-2 block">System Verification</span>
            <h2 className="text-2xl sm:text-3xl font-bold text-navy mb-3">
              Evidence-Based Financial Research Platform
            </h2>
            <p className="text-gray-600 text-sm sm:text-base leading-relaxed">
              ReguLens replaces opaque AI generation with verifiable, structure-grounded retrieval.
              Built on real Indian financial regulatory documents, the system indexes official master directions,
              circulars, and gazettes with explicit provenance at every level.
            </p>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
            <div className="card p-5 text-center bg-white border border-gray-200/80">
              <FileCheck className="h-6 w-6 text-navy/70 mx-auto mb-2" strokeWidth={1.5} />
              <p className="text-2xl sm:text-3xl font-bold text-navy">4</p>
              <p className="text-xs font-semibold text-gray-700 mt-1">Regulatory Documents</p>
              <p className="text-[11px] text-gray-400 mt-0.5">RBI · SEBI · IRDAI</p>
            </div>

            <div className="card p-5 text-center bg-white border border-gray-200/80">
              <Layers className="h-6 w-6 text-navy/70 mx-auto mb-2" strokeWidth={1.5} />
              <p className="text-2xl sm:text-3xl font-bold text-navy">501</p>
              <p className="text-xs font-semibold text-gray-700 mt-1">Pages Ingested</p>
              <p className="text-[11px] text-gray-400 mt-0.5">Full PDF layout extraction</p>
            </div>

            <div className="card p-5 text-center bg-white border border-gray-200/80">
              <Database className="h-6 w-6 text-navy/70 mx-auto mb-2" strokeWidth={1.5} />
              <p className="text-2xl sm:text-3xl font-bold text-navy">2,684</p>
              <p className="text-xs font-semibold text-gray-700 mt-1">Indexed Chunks</p>
              <p className="text-[11px] text-gray-400 mt-0.5">1,024-dim BGE-M3 + BM25</p>
            </div>

            <div className="card p-5 text-center bg-white border border-gray-200/80">
              <Award className="h-6 w-6 text-navy/70 mx-auto mb-2" strokeWidth={1.5} />
              <p className="text-2xl sm:text-3xl font-bold text-navy">100%</p>
              <p className="text-xs font-semibold text-gray-700 mt-1">Citation Validated</p>
              <p className="text-[11px] text-gray-400 mt-0.5">Automated provenance check</p>
            </div>
          </div>
        </div>
      </section>

      <RegulatorCards />
      <SampleQuestions />

      {/* CTA section */}
      <section className="bg-white border-t border-gray-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 text-center">
          <p className="section-label mb-3">Begin Exploration</p>
          <h2 className="text-3xl font-semibold text-navy mb-4">
            Evidence-Based Regulatory Intelligence
          </h2>
          <p className="text-gray-500 max-w-xl mx-auto mb-8 leading-relaxed">
            ReguLens retrieves the most relevant statutory provisions and grounds every answer in
            official documents. Citations are always disclosed, clickable, and validated.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <Link to="/ask" className="btn-primary px-7 py-3 text-sm">
              Ask a Regulatory Question
            </Link>
            <Link to="/how-it-works" className="btn-secondary px-7 py-3 text-sm">
              Explore the Architecture
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
