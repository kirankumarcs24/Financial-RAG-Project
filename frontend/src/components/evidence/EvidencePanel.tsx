import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Database, FileText, AlertTriangle, Layers, Copy, Check } from 'lucide-react';
import { Badge } from '../ui/Badge';
import type { ChunkMetadata } from '../../types/api';

interface EvidencePanelProps {
  chunks: ChunkMetadata[];
  /** When set, scroll to and highlight this chunk */
  activeChunkId?: string | null;
  onChunkFocused?: (id: string | null) => void;
}

const REGULATOR_BADGE: Record<string, 'blue' | 'green' | 'navy'> = {
  RBI: 'blue',
  SEBI: 'green',
  IRDAI: 'navy',
};

const LEVEL_LABELS: Record<string, string> = {
  preamble: 'Preamble',
  chapter: 'Chapter',
  section: 'Section',
  clause: 'Clause',
  schedule: 'Schedule',
  annexure: 'Annexure',
};

function ScoreBar({ value, max = 1, label }: { value: number | null; max?: number; label: string }) {
  if (value === null) return null;
  const pct = Math.min(100, (value / max) * 100).toFixed(0);
  return (
    <div className="flex items-center gap-2">
      <span className="text-[9px] text-gray-400 w-16 text-right shrink-0">{label}</span>
      <div className="flex-1 bg-gray-100 rounded-full h-1">
        <div
          className="bg-gold/70 rounded-full h-1 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-[9px] text-gray-400 w-7">{value.toFixed(3)}</span>
    </div>
  );
}

function ChunkCard({
  chunk,
  index,
  isActive,
  onExpand,
}: {
  chunk: ChunkMetadata;
  index: number;
  isActive: boolean;
  onExpand: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const cardRef = useRef<HTMLDivElement>(null);
  const isWithdrawn = chunk.status === 'withdrawn';

  // Auto-expand and scroll when activated from a citation click
  useEffect(() => {
    if (isActive) {
      setExpanded(true);
      setTimeout(() => {
        cardRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        cardRef.current?.classList.add('chunk-highlighted');
        setTimeout(() => cardRef.current?.classList.remove('chunk-highlighted'), 1500);
      }, 60);
    }
  }, [isActive]);

  const handleCopy = (e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(chunk.text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }).catch(() => {});
  };

  return (
    <div
      ref={cardRef}
      id={`chunk-${chunk.chunk_id}`}
      className={`
        rounded-lg border transition-all duration-200
        ${isWithdrawn
          ? 'border-amber-200 bg-amber-50/50'
          : isActive
          ? 'border-navy/25 bg-navy-50/40 shadow-card ring-2 ring-gold/40'
          : 'border-gray-200 bg-white hover:border-gray-300'}
      `}
    >
      {/* Card header */}
      <button
        onClick={() => { setExpanded((e) => !e); onExpand(); }}
        className="w-full text-left px-4 py-3.5 flex items-start gap-3"
        aria-expanded={expanded}
      >
        {/* Rank badge */}
        <span
          className={`
            flex-none h-6 w-6 rounded-full flex items-center justify-center
            text-[10px] font-bold mt-0.5
            ${isWithdrawn ? 'bg-amber-200 text-amber-800' : 'bg-navy/8 text-navy/70'}
          `}
        >
          {index + 1}
        </span>

        <div className="flex-1 min-w-0">
          {/* Withdrawn banner */}
          {isWithdrawn && (
            <div className="flex items-center gap-1 mb-1.5">
              <AlertTriangle className="h-3 w-3 text-amber-600" strokeWidth={2} />
              <span className="text-[10px] font-semibold text-amber-700 uppercase tracking-wide">
                Withdrawn — Not current law
              </span>
            </div>
          )}

          {/* Title + regulator */}
          <p className={`text-sm font-semibold leading-snug ${isWithdrawn ? 'text-amber-900' : 'text-navy'}`}>
            {isWithdrawn ? (
              <span className="withdrawn-title">{chunk.title}</span>
            ) : (
              chunk.title
            )}
          </p>

          <div className="flex flex-wrap items-center gap-1.5 mt-1.5">
            <Badge variant={REGULATOR_BADGE[chunk.regulator] ?? 'gray'} size="xs">
              {chunk.regulator}
            </Badge>
            <Badge variant={isWithdrawn ? 'amber' : 'green'} size="xs">
              {chunk.status}
            </Badge>
            <Badge variant="gray" size="xs">
              {LEVEL_LABELS[chunk.level] ?? chunk.level}
            </Badge>
            {chunk.reference_number && (
              <span className="text-[10px] font-mono text-gray-400">{chunk.reference_number}</span>
            )}
            {chunk.parent_chunk_id && (
              <span className="text-[10px] font-mono text-gray-400 bg-gray-50 border border-gray-200 px-1.5 py-0.5 rounded">
                Parent: {chunk.parent_chunk_id}
              </span>
            )}
          </div>

          <p className="text-[10px] text-gray-500 mt-1.5 leading-snug">
            <span className="font-medium text-navy/80">{chunk.section_path}</span>
            {chunk.clause && <span className="ml-1 text-gray-500">· Clause {chunk.clause}</span>}
            <span className="ml-2 text-gray-400">· pp. {chunk.page_start}–{chunk.page_end}</span>
          </p>
        </div>

        {/* Expand icon */}
        <span className="text-gray-400 mt-0.5 shrink-0">
          {expanded
            ? <ChevronUp className="h-4 w-4" strokeWidth={1.5} />
            : <ChevronDown className="h-4 w-4" strokeWidth={1.5} />}
        </span>
      </button>

      {/* Expanded content */}
      {expanded && (
        <div className="px-4 pb-4 border-t border-gray-100 pt-3 space-y-3">
          {/* Parent Structure & Context Header */}
          {chunk.context_header && (
            <div className="bg-ivory border border-ivory-darker rounded p-3">
              <p className="text-[10px] font-semibold text-gold-muted uppercase tracking-wider mb-1 flex items-center gap-1">
                <Layers className="h-3 w-3 text-gold" /> Structure & Hierarchy Context
              </p>
              <p className="text-xs text-navy/90 font-mono leading-relaxed break-words">
                {chunk.context_header}
              </p>
            </div>
          )}

          {/* Chunk text with copy button */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <p className="text-[10px] font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1">
                <FileText className="h-3 w-3" /> Provision Text
              </p>
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-[10px] text-gray-500 hover:text-navy transition-colors px-1.5 py-0.5 rounded hover:bg-gray-100"
                title="Copy provision text"
              >
                {copied ? <Check className="h-3 w-3 text-green-600" /> : <Copy className="h-3 w-3" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
            <div className="bg-gray-50 border border-gray-100 rounded p-3 text-xs text-gray-700 leading-relaxed whitespace-pre-wrap max-h-72 overflow-y-auto font-sans">
              {chunk.text}
            </div>
          </div>

          {/* Retrieval scores */}
          <div>
            <p className="text-[10px] font-semibold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1">
              <Database className="h-3 w-3" /> Retrieval Scores & Fusion Ranks
            </p>
            <div className="space-y-1.5 bg-gray-50/60 p-2.5 rounded border border-gray-100">
              <ScoreBar value={chunk.bm25_score} max={20} label="BM25" />
              <ScoreBar value={chunk.dense_score} max={1} label="Dense (BGE-M3)" />
              <ScoreBar value={chunk.rrf_score} max={0.05} label="RRF Fusion" />
              <ScoreBar value={chunk.final_score} max={0.05} label="Final Rank" />
            </div>
          </div>

          {/* Chunk ID */}
          <div className="flex flex-wrap items-center justify-between text-[10px] text-gray-400 font-mono border-t border-gray-100 pt-2 gap-2">
            <span>Chunk ID: {chunk.chunk_id}</span>
            {chunk.parent_chunk_id && (
              <span>Parent ID: {chunk.parent_chunk_id}</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function EvidencePanel({ chunks, activeChunkId, onChunkFocused }: EvidencePanelProps) {
  if (chunks.length === 0) {
    return (
      <div className="card p-8 text-center">
        <Database className="h-8 w-8 text-gray-200 mx-auto mb-2" strokeWidth={1} />
        <p className="text-sm text-gray-400">No evidence chunks retrieved.</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between mb-1">
        <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider">
          Evidence ({chunks.length} chunks)
        </h3>
        <span className="text-[10px] text-gray-400">
          Click a citation in the answer to highlight
        </span>
      </div>
      {chunks.map((chunk, idx) => (
        <ChunkCard
          key={chunk.chunk_id}
          chunk={chunk}
          index={idx}
          isActive={activeChunkId === chunk.chunk_id}
          onExpand={() => onChunkFocused?.(chunk.chunk_id)}
        />
      ))}
    </div>
  );
}
