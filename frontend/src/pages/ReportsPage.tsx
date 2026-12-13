import { useQuery } from "@tanstack/react-query";
import { getReportsSummary } from "../api/reports";
import { listPublishedSops } from "../api/sops";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { getIncidentStatusMeta } from "../utils/status";
import type { IncidentStatus } from "../types/common";

export function ReportsPage() {
  const summaryQuery = useQuery({
    queryKey: ["reports", "summary"],
    queryFn: getReportsSummary,
  });

  const publishedSopsQuery = useQuery({
    queryKey: ["sops", "published"],
    queryFn: listPublishedSops,
  });

  if (summaryQuery.isLoading || publishedSopsQuery.isLoading) {
    return <LoadingState label="Loading system reports..." />;
  }

  const error = summaryQuery.error || publishedSopsQuery.error;
  if (error) {
    return (
      <AlertBanner variant="error" title="Error Loading Reports">
        {getErrorMessage(error)}
      </AlertBanner>
    );
  }

  const summary = summaryQuery.data;
  const publishedSops = publishedSopsQuery.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Operational Reports</h1>
        <p className="mt-1 text-sm text-slate-600">
          Aggregate incident counts, human review gate throughput, and active published
          SOP metadata.
        </p>
      </div>

      {summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Total Incidents</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {summary.total_incidents}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Awaiting Human Review</p>
            <p className="mt-1 text-2xl font-bold text-amber-700">
              {summary.awaiting_human_review_count}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Human Reviews Recorded</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {summary.total_human_reviews}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Published SOP Versions</p>
            <p className="mt-1 text-2xl font-bold text-emerald-700">
              {summary.published_sop_versions}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Audit Events</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {summary.total_audit_events}
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Incident Status Distribution">
          {!summary || Object.keys(summary.incidents_by_status).length === 0 ? (
            <EmptyState
              title="No Incident Status Data"
              description="Submit incidents to populate status distribution metrics."
            />
          ) : (
            <ul className="space-y-2">
              {Object.entries(summary.incidents_by_status).map(([statusKey, count]) => {
                const meta = getIncidentStatusMeta(statusKey as IncidentStatus);
                return (
                  <li
                    key={statusKey}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-sm"
                  >
                    <StatusBadge label={meta.label} tone={meta.tone} />
                    <span className="font-semibold text-slate-900">{count}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card title="Published SOP Inventory">
          {publishedSops.length === 0 ? (
            <EmptyState
              title="No Published SOPs"
              description="Administrators must publish an SOP before it becomes active here."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase text-slate-500">
                    <th className="py-2 pr-3">Code</th>
                    <th className="py-2 pr-3">Title</th>
                    <th className="py-2 pr-3">Version</th>
                    <th className="py-2">Published</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {publishedSops.map((sop) => (
                    <tr key={sop.id}>
                      <td className="py-2 pr-3 font-mono text-xs font-semibold">
                        {sop.sop_code}
                      </td>
                      <td className="py-2 pr-3 font-medium text-slate-900">{sop.title}</td>
                      <td className="py-2 pr-3 text-xs">v{sop.version_number}</td>
                      <td className="py-2 text-xs text-slate-500">
                        {formatDateTime(sop.published_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
