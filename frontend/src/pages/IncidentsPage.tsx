import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { FilePlus2, Search } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { listIncidents } from "../api/incidents";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, formatLabel, getErrorMessage } from "../utils/format";
import { getIncidentStatusMeta } from "../utils/status";
import type { IncidentStatus } from "../types/common";

const INCIDENT_STATUS_OPTIONS: IncidentStatus[] = [
  "draft",
  "submitted",
  "processing",
  "needs_information",
  "awaiting_human_review",
  "revision_requested",
  "approved_by_reviewer",
  "rejected_by_reviewer",
  "finalized",
  "closed",
  "processing_failed",
];

export function IncidentsPage() {
  const { hasPermission } = useAuth();
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");

  const incidentsQuery = useQuery({
    queryKey: ["incidents", "list", statusFilter],
    queryFn: () =>
      listIncidents({
        status_filter: statusFilter || undefined,
        limit: 100,
        offset: 0,
      }),
  });

  const filteredItems = useMemo(() => {
    const items = incidentsQuery.data?.items ?? [];
    const term = searchTerm.trim().toLowerCase();
    if (!term) return items;
    return items.filter(
      (inc) =>
        inc.reference_code.toLowerCase().includes(term) ||
        inc.title.toLowerCase().includes(term) ||
        inc.incident_category.toLowerCase().includes(term)
    );
  }, [incidentsQuery.data, searchTerm]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Incident Operations</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track synthetic operational incidents from intake through agent workflow and
            mandatory human review.
          </p>
        </div>

        {hasPermission("incident:create") && (
          <Link
            to="/incidents/new"
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            <FilePlus2 className="h-4 w-4" />
            <span>New Incident</span>
          </Link>
        )}
      </div>

      <Card>
        <div className="mb-5 grid gap-3 sm:grid-cols-3">
          <div className="relative sm:col-span-2">
            <label htmlFor="incident-search" className="sr-only">
              Search incidents
            </label>
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              id="incident-search"
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search by reference code (INC-...), title, or category"
              className="block w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
            />
          </div>

          <div>
            <label htmlFor="incident-status-filter" className="sr-only">
              Filter by workflow status
            </label>
            <select
              id="incident-status-filter"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
            >
              <option value="">All workflow statuses</option>
              {INCIDENT_STATUS_OPTIONS.map((st) => (
                <option key={st} value={st}>
                  {getIncidentStatusMeta(st).label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {incidentsQuery.error && (
          <AlertBanner variant="error" title="Error Loading Incidents" className="mb-4">
            {getErrorMessage(incidentsQuery.error)}
          </AlertBanner>
        )}

        {incidentsQuery.isLoading ? (
          <LoadingState label="Loading incidents..." />
        ) : filteredItems.length === 0 ? (
          <EmptyState
            title="No Matching Incidents"
            description="Adjust your search or status filters, or create a new synthetic incident."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <th className="py-2.5 pr-4">Reference</th>
                  <th className="py-2.5 pr-4">Title</th>
                  <th className="py-2.5 pr-4">Category</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">Created</th>
                  <th className="py-2.5">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredItems.map((inc) => {
                  const meta = getIncidentStatusMeta(inc.status);
                  return (
                    <tr key={inc.id} className="hover:bg-slate-50">
                      <td className="whitespace-nowrap py-3 pr-4 font-mono text-xs font-semibold">
                        <Link
                          to={`/incidents/${inc.reference_code}`}
                          className="text-sky-700 hover:underline"
                        >
                          {inc.reference_code}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 font-medium text-slate-900">
                        <Link
                          to={`/incidents/${inc.reference_code}`}
                          className="hover:underline"
                        >
                          {inc.title}
                        </Link>
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4 text-xs text-slate-600">
                        {formatLabel(inc.incident_category)}
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge label={meta.label} tone={meta.tone} />
                          {(inc.urgency_level === "level_1_immediate_human_attention" ||
                            inc.escalation_required) && (
                            <StatusBadge label="LEVEL 1 Escalation" tone="rose" />
                          )}
                        </div>
                      </td>
                      <td className="whitespace-nowrap py-3 pr-4 text-xs text-slate-500">
                        {formatDateTime(inc.created_at)}
                      </td>
                      <td className="whitespace-nowrap py-3 text-xs text-slate-500">
                        {formatDateTime(inc.updated_at)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
