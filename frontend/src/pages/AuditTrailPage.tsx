import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { listAuditEvents } from "../api/audit";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { formatDateTime, getErrorMessage } from "../utils/format";

export function AuditTrailPage() {
  const [actionFilter, setActionFilter] = useState("");
  const [entityTypeFilter, setEntityTypeFilter] = useState("");

  const auditQuery = useQuery({
    queryKey: ["audit", actionFilter, entityTypeFilter],
    queryFn: () =>
      listAuditEvents({
        limit: 100,
        offset: 0,
        action: actionFilter.trim() || undefined,
        entity_type: entityTypeFilter.trim() || undefined,
      }),
  });

  const events = auditQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Immutable Audit Trail</h1>
        <p className="mt-1 text-sm text-slate-600">
          Chronological record of authentication, SOP lifecycle changes, RAG indexing,
          incident workflows, and human review decisions.
        </p>
      </div>

      <Card>
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="audit-action-filter"
              className="block text-xs font-medium text-slate-600"
            >
              Filter by Action
            </label>
            <input
              id="audit-action-filter"
              type="text"
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              placeholder="e.g., review.approve, sop.published, incident.created"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label
              htmlFor="audit-entity-filter"
              className="block text-xs font-medium text-slate-600"
            >
              Filter by Entity Type
            </label>
            <input
              id="audit-entity-filter"
              type="text"
              value={entityTypeFilter}
              onChange={(e) => setEntityTypeFilter(e.target.value)}
              placeholder="e.g., incident, sop_version, user, rag_index"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        {auditQuery.error && (
          <AlertBanner variant="error" className="mb-4">
            {getErrorMessage(auditQuery.error)}
          </AlertBanner>
        )}

        {auditQuery.isLoading ? (
          <LoadingState label="Loading audit log..." />
        ) : events.length === 0 ? (
          <EmptyState
            title="No Matching Audit Events"
            description="Adjust filter inputs to inspect recorded system events."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead>
                <tr className="text-left font-semibold uppercase tracking-wide text-slate-500">
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="py-2 pr-3">Action</th>
                  <th className="py-2 pr-3">Entity</th>
                  <th className="py-2 pr-3">Actor Role</th>
                  <th className="py-2 pr-3">Summary</th>
                  <th className="py-2">Provider / Trace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50">
                    <td className="whitespace-nowrap py-2.5 pr-3 text-slate-500">
                      {formatDateTime(ev.created_at)}
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-3 font-mono font-semibold text-slate-800">
                      {ev.action}
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-3 text-slate-600">
                      {ev.entity_type}:{ev.entity_id}
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-3 text-slate-600">
                      {ev.actor_role ?? "system"}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-800">{ev.summary}</td>
                    <td className="whitespace-nowrap py-2.5 text-slate-500">
                      {ev.provider ?? "—"} {ev.trace_id ? `· ${ev.trace_id}` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
