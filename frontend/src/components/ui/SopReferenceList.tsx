import { BookOpen } from "lucide-react";
import type { SourceReference } from "../../types/common";
import { EmptyState } from "./EmptyState";

interface SopReferenceListProps {
  references: SourceReference[];
  emptyMessage?: string;
}

export function SopReferenceList({
  references,
  emptyMessage = "No published SOP citations were retrieved or linked for this record.",
}: SopReferenceListProps) {
  if (references.length === 0) {
    return (
      <EmptyState
        title="No Approved SOP Citations Available"
        description={emptyMessage}
      />
    );
  }

  return (
    <ul className="space-y-3">
      {references.map((ref, idx) => (
        <li
          key={`${ref.sop_id}-${ref.chunk_id ?? idx}`}
          className="rounded-lg border border-slate-200 bg-slate-50/60 p-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-slate-600" />
              <span className="text-sm font-semibold text-slate-900">
                {ref.sop_id} — {ref.sop_title}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-white px-2 py-0.5 font-medium text-slate-700 ring-1 ring-slate-200">
                Version {ref.version_number}
              </span>
              {ref.section_number && (
                <span className="rounded bg-white px-2 py-0.5 text-slate-700 ring-1 ring-slate-200">
                  Section {ref.section_number}: {ref.section_title}
                </span>
              )}
              {!ref.section_number && ref.section_title && (
                <span className="rounded bg-white px-2 py-0.5 text-slate-700 ring-1 ring-slate-200">
                  {ref.section_title}
                </span>
              )}
              {ref.page_number !== null && ref.page_number !== undefined && (
                <span className="rounded bg-white px-2 py-0.5 text-slate-600 ring-1 ring-slate-200">
                  Page {ref.page_number}
                </span>
              )}
            </div>
          </div>

          {ref.excerpt && (
            <p className="mt-2 whitespace-pre-wrap rounded border border-slate-200/80 bg-white p-3 text-xs leading-relaxed text-slate-700">
              {ref.excerpt}
            </p>
          )}

          <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-500">
            {ref.sop_version_id && <span>Version ID: {ref.sop_version_id}</span>}
            {ref.chunk_id && <span>Chunk ID: {ref.chunk_id}</span>}
            {typeof ref.relevance_score === "number" && (
              <span>Similarity Score: {ref.relevance_score.toFixed(3)}</span>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
