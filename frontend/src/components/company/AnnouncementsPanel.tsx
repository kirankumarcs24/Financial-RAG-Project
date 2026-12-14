import React, { useState } from 'react';
import { Calendar, ChevronDown, ChevronUp, ExternalLink, Megaphone } from 'lucide-react';
import type { CompanyAnnouncement } from '../../types/company';

interface AnnouncementsPanelProps {
  companyName: string;
  announcements: CompanyAnnouncement[];
}

export function AnnouncementsPanel({
  companyName,
  announcements,
}: AnnouncementsPanelProps) {
  const [expanded, setExpanded] = useState(announcements.length > 0 && announcements.length <= 3);

  return (
    <section
      aria-labelledby="company-announcements-heading"
      className="surface-panel p-6 sm:p-7 space-y-4"
    >
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h3
            id="company-announcements-heading"
            className="font-serif text-xl font-normal text-sage-ink"
          >
            Latest Company Updates
          </h3>
          <p className="text-xs sm:text-sm text-sage-support mt-0.5">
            Key official updates and disclosures recorded for {companyName}.
          </p>
        </div>

        {announcements.length > 0 && (
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs text-olive-light hover:underline self-start sm:self-auto"
          >
            <span>
              {expanded ? 'Hide updates' : `Show ${announcements.length} update(s)`}
            </span>
            {expanded ? (
              <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
            )}
          </button>
        )}
      </div>

      {announcements.length === 0 ? (
        <div className="rounded-xl bg-obsidian border border-[#242820] px-4 py-4 text-xs sm:text-sm text-sage-support flex items-center gap-3">
          <Megaphone className="w-4 h-4 text-sage-dim shrink-0" aria-hidden="true" />
          <span>
            No official company updates have been added for {companyName} yet.
          </span>
        </div>
      ) : (
        expanded && (
          <div className="space-y-3">
            {announcements.map((item) => (
              <article
                key={item.announcement_id}
                className="rounded-xl bg-obsidian border border-[#242820] p-4 sm:p-5 space-y-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2 text-sage-dim">
                    <span className="inline-flex items-center gap-1.5 font-mono text-olive-light">
                      <Calendar className="w-3.5 h-3.5" aria-hidden="true" />
                      {item.announced_date}
                    </span>
                    <span>·</span>
                    <span>{item.category}</span>
                    {item.fiscal_year && (
                      <>
                        <span>·</span>
                        <span>{item.fiscal_year}</span>
                      </>
                    )}
                  </div>

                  {item.source_url && (
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-olive-light hover:underline"
                    >
                      <span>Read source</span>
                      <ExternalLink className="w-3 h-3" aria-hidden="true" />
                    </a>
                  )}
                </div>

                <h4 className="text-sm sm:text-base font-medium text-sage-ink leading-snug">
                  {item.title}
                </h4>

                <p className="text-xs sm:text-sm text-sage-body leading-relaxed">{item.summary}</p>
              </article>
            ))}
          </div>
        )
      )}
    </section>
  );
}
