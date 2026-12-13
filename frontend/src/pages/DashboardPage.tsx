import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Activity, BookCheck, ClipboardCheck, FilePlus2, FolderKanban } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { ROLE_DESCRIPTIONS, ROLE_LABELS } from "../auth/rbac";
import { listIncidents } from "../api/incidents";
import { getReportsSummary } from "../api/reports";
import { listPublishedSops } from "../api/sops";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, formatLabel, getErrorMessage } from "../utils/format";
import { getIncidentStatusMeta } from "../utils/status";
import type { IncidentStatus } from "../types/common";

export function DashboardPage() {
  const { user, hasPermission } = useAuth();
  const canReadReports = hasPermission("reports:read");

  const summaryQuery = useQuery({
    queryKey: ["reports", "summary"],
    queryFn: getReportsSummary,
    enabled: canReadReports,
  });

  const incidentsQuery = useQuery({
    queryKey: ["incidents", "recent"],
    queryFn: () => listIncidents({ limit: 25, offset: 0 }),
  });

  const publishedSopsQuery = useQuery({
    queryKey: ["sops", "published"],
    queryFn: listPublishedSops,
    enabled: !canReadReports,
  });

  const isLoading =
    incidentsQuery.isLoading ||
    (canReadReports ? summaryQuery.isLoading : publishedSopsQuery.isLoading);

  const error =
    incidentsQuery.error ||
    (canReadReports ? summaryQuery.error : publishedSopsQuery.error);

  const recentIncidents = incidentsQuery.data?.items ?? [];

  const computedByStatus: Record<string, number> = {};
  for (const item of recentIncidents) {
    computedByStatus[item.status] = (computedByStatus[item.status] ?? 0) + 1;
  }

  const totalIncidents = canReadReports
    ? summaryQuery.data?.total_incidents ?? 0
    : incidentsQuery.data?.total ?? recentIncidents.length;
  const awaitingReviewCount = canReadReports
    ? summaryQuery.data?.awaiting_human_review_count ?? 0
    : computedByStatus["awaiting_human_review"] ?? 0;
  const totalReviews = canReadReports ? summaryQuery.data?.total_human_reviews : null;
  const publishedSopVersions = canReadReports
    ? summaryQuery.data?.published_sop_versions ?? 0
    : publishedSopsQuery.data?.items.length ?? 0;
  const statusMap = canReadReports
    ? summaryQuery.data?.incidents_by_status ?? {}
    : computedByStatus;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Operational Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            {user ? `${ROLE_LABELS[user.role]} Workspace — ${ROLE_DESCRIPTIONS[user.role]}` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {hasPermission("incident:create") && (
            <Link
              to="/incidents/new"
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              <FilePlus2 className="h-4 w-4" />
              <span>New Incident</span>
            </Link>
          )}
          {user?.role === "reviewer" && (
            <Link
              to="/reviews"
              className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
            >
              <ClipboardCheck className="h-4 w-4" />
              <span>Open Review Queue</span>
            </Link>
          )}
        </div>
      </div>

      <AlertBanner variant="info" title="Procedural Governance Boundary">
        This system retrieves approved institutional SOP procedures and prepares structured
        procedural options for authorized staff review. It does not perform clinical
        diagnosis, risk scoring, treatment recommendations, or autonomous approvals.
      </AlertBanner>

      {error && (
        <AlertBanner variant="error" title="Failed to Load Dashboard Metrics">
          {getErrorMessage(error)}
        </AlertBanner>
      )}

      {isLoading ? (
        <LoadingState label="Loading operational metrics..." />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-semibold uppercase tracking-wide">
                  Total Incidents
                </span>
                <FolderKanban className="h-4 w-4" />
              </div>
              <p className="mt-2 text-3xl font-bold text-slate-900">{totalIncidents}</p>
              <p className="mt-1 text-xs text-slate-500">
                {canReadReports ? "System-wide records" : "Authorized workspace scope"}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-amber-700">
                <span className="text-xs font-semibold uppercase tracking-wide">
                  Awaiting Human Review
                </span>
                <ClipboardCheck className="h-4 w-4" />
              </div>
              <p className="mt-2 text-3xl font-bold text-slate-900">
                {awaitingReviewCount}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Held at mandatory human review gate
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-slate-500">
                <span className="text-xs font-semibold uppercase tracking-wide">
                  Total Human Reviews
                </span>
                <Activity className="h-4 w-4" />
              </div>
              <p className="mt-2 text-3xl font-bold text-slate-900">
                {totalReviews !== null ? totalReviews : "—"}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {totalReviews !== null
                  ? "Recorded Reviewer decisions"
                  : "Available to Reviewer, Auditor, Admin"}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between text-teal-700">
                <span className="text-xs font-semibold uppercase tracking-wide">
                  Published SOP Versions
                </span>
                <BookCheck className="h-4 w-4" />
              </div>
              <p className="mt-2 text-3xl font-bold text-slate-900">
                {publishedSopVersions}
              </p>
              <p className="mt-1 text-xs text-slate-500">Active retrieval-eligible SOPs</p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card
              title="Incidents by Status"
              subtitle="Live workflow distribution across operational states"
              className="lg:col-span-1"
            >
              {Object.keys(statusMap).length === 0 ? (
                <EmptyState
                  title="No Status Counts Yet"
                  description="Create and submit a synthetic incident to observe workflow states."
                />
              ) : (
                <ul className="space-y-2.5">
                  {Object.entries(statusMap).map(([statusKey, count]) => {
                    const meta = getIncidentStatusMeta(statusKey as IncidentStatus);
                    return (
                      <li
                        key={statusKey}
                        className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
                      >
                        <StatusBadge label={meta.label} tone={meta.tone} />
                        <span className="text-sm font-semibold text-slate-900">{count}</span>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Card>

            <Card
              title="Recent Incident Activity"
              subtitle="Most recently updated synthetic operational incidents"
              actions={
                <Link
                  to="/incidents"
                  className="text-xs font-semibold text-slate-700 hover:text-slate-900"
                >
                  View all incidents →
                </Link>
              }
              className="lg:col-span-2"
            >
              {recentIncidents.length === 0 ? (
                <EmptyState
                  title="No Incidents Recorded"
                  description="No incidents are visible in your workspace yet."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <thead>
                      <tr className="text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <th className="py-2 pr-4">Reference</th>
                        <th className="py-2 pr-4">Title</th>
                        <th className="py-2 pr-4">Category</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2">Updated</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {recentIncidents.slice(0, 6).map((inc) => {
                        const meta = getIncidentStatusMeta(inc.status);
                        return (
                          <tr key={inc.id} className="hover:bg-slate-50">
                            <td className="whitespace-nowrap py-2.5 pr-4 font-mono text-xs font-semibold text-slate-800">
                              <Link
                                to={`/incidents/${inc.reference_code}`}
                                className="text-sky-700 hover:underline"
                              >
                                {inc.reference_code}
                              </Link>
                            </td>
                            <td className="py-2.5 pr-4 font-medium text-slate-900">
                              {inc.title}
                            </td>
                            <td className="whitespace-nowrap py-2.5 pr-4 text-xs text-slate-600">
                              {formatLabel(inc.incident_category)}
                            </td>
                            <td className="whitespace-nowrap py-2.5 pr-4">
                              <StatusBadge label={meta.label} tone={meta.tone} />
                            </td>
                            <td className="whitespace-nowrap py-2.5 text-xs text-slate-500">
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
        </>
      )}
    </div>
  );
}
