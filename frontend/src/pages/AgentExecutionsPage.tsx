import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Cpu } from "lucide-react";
import { getIncidentWorkflows, listIncidents } from "../api/incidents";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { ProviderBadge } from "../components/ui/ProviderBadge";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { getAgentStatusMeta, getIncidentStatusMeta } from "../utils/status";
import type { AgentName } from "../types/common";

const ORDERED_AGENTS: Array<{ name: AgentName; title: string; scope: string }> = [
  {
    name: "intake",
    title: "Intake Agent",
    scope: "Normalizes operational facts and detects missing intake details.",
  },
  {
    name: "sop_retrieval",
    title: "SOP Retrieval Agent",
    scope: "Queries FAISS index for active published SOP citations only.",
  },
  {
    name: "triage",
    title: "Triage Agent",
    scope: "Applies non-clinical operational coordination flags and generates Concern Assessment.",
  },
  {
    name: "response_planning",
    title: "Response Planning Agent",
    scope: "Assembles source-backed procedural steps and flags human review.",
  },
  {
    name: "audit",
    title: "Audit Agent",
    scope: "Verifies source citations, missing info handling, and workflow completeness.",
  },
];

export function AgentExecutionsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialRef = searchParams.get("incident") ?? "";
  const [selectedRef, setSelectedRef] = useState<string>(initialRef);

  const incidentsQuery = useQuery({
    queryKey: ["incidents", "for-agents"],
    queryFn: () => listIncidents({ limit: 50, offset: 0 }),
  });

  useEffect(() => {
    const items = incidentsQuery.data?.items ?? [];
    if (!selectedRef && items.length > 0) {
      setSelectedRef(items[0].reference_code);
    }
  }, [incidentsQuery.data, selectedRef]);

  const workflowsQuery = useQuery({
    queryKey: ["incident", selectedRef, "workflows"],
    queryFn: () => getIncidentWorkflows(selectedRef),
    enabled: Boolean(selectedRef),
  });

  const handleSelect = (ref: string) => {
    setSelectedRef(ref);
    setSearchParams(ref ? { incident: ref } : {});
  };

  const runs = workflowsQuery.data?.workflow_runs ?? [];
  const latestRun = runs.length > 0 ? runs[runs.length - 1] : undefined;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Agent Execution View</h1>
          <p className="mt-1 text-sm text-slate-600">
            Inspect persisted execution status, timestamps, provider labels, errors, and
            outputs across the five specialized pipeline agents.
          </p>
        </div>

        <div className="min-w-[260px]">
          <label
            htmlFor="agent-incident-select"
            className="block text-xs font-medium text-slate-600"
          >
            Select Incident Record
          </label>
          <select
            id="agent-incident-select"
            value={selectedRef}
            onChange={(e) => handleSelect(e.target.value)}
            className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">-- Select an incident --</option>
            {(incidentsQuery.data?.items ?? []).map((inc) => (
              <option key={inc.id} value={inc.reference_code}>
                {inc.reference_code} — {inc.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {incidentsQuery.error && (
        <AlertBanner variant="error">{getErrorMessage(incidentsQuery.error)}</AlertBanner>
      )}
      {workflowsQuery.error && (
        <AlertBanner variant="error">{getErrorMessage(workflowsQuery.error)}</AlertBanner>
      )}

      {!selectedRef ? (
        <EmptyState
          title="No Incident Selected"
          description="Select an incident or create and submit one to inspect live agent execution traces."
        />
      ) : workflowsQuery.isLoading ? (
        <LoadingState label="Loading agent execution traces..." />
      ) : !latestRun ? (
        <EmptyState
          title="Workflow Not Run Yet"
          description={`Incident ${selectedRef} has no executed workflow runs yet. No agent outputs are fabricated.`}
        />
      ) : (
        <div className="space-y-4">
          <Card
            title={`Latest Run for ${selectedRef} (Trace ${latestRun.trace_id})`}
            subtitle={`Started ${formatDateTime(latestRun.started_at)} · Completed ${formatDateTime(latestRun.completed_at)}`}
            actions={
              <div className="flex flex-wrap items-center gap-2">
                <ProviderBadge
                  provider={latestRun.provider}
                  model={latestRun.model}
                  isSimulated={latestRun.is_simulated}
                />
                <StatusBadge
                  label={getIncidentStatusMeta(latestRun.status).label}
                  tone={getIncidentStatusMeta(latestRun.status).tone}
                />
              </div>
            }
          >
            {latestRun.error_message && (
              <AlertBanner variant="error" title="Pipeline Failure" className="mb-4">
                {latestRun.error_message}
              </AlertBanner>
            )}

            <div className="grid gap-4 lg:grid-cols-2">
              {ORDERED_AGENTS.map((agentDef, index) => {
                const exec = latestRun.executions.find(
                  (item) => item.agent_name === agentDef.name
                );
                const statusMeta = exec
                  ? getAgentStatusMeta(exec.status)
                  : { label: "Not Executed", tone: "slate" as const };

                return (
                  <div
                    key={agentDef.name}
                    className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-slate-900 text-xs font-semibold text-white">
                          {index + 1}
                        </span>
                        <div>
                          <h2 className="text-sm font-semibold text-slate-900">
                            {agentDef.title}
                          </h2>
                          <p className="text-xs text-slate-500">{agentDef.scope}</p>
                        </div>
                      </div>
                      <StatusBadge label={statusMeta.label} tone={statusMeta.tone} />
                    </div>

                    {exec ? (
                      <div className="mt-3 space-y-2 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-slate-600">
                          <span>Started: {formatDateTime(exec.started_at)}</span>
                          <span>Completed: {formatDateTime(exec.completed_at)}</span>
                        </div>
                        <ProviderBadge
                          provider={exec.provider}
                          model={exec.model}
                          isSimulated={exec.is_simulated}
                        />
                        {exec.error_message && (
                          <p className="rounded border border-rose-200 bg-rose-50 p-2 text-rose-800">
                            {exec.error_type ? `${exec.error_type}: ` : ""}
                            {exec.error_message}
                          </p>
                        )}
                        {exec.output && (
                          <div className="rounded-lg border border-slate-200 bg-white p-3">
                            <p className="mb-1 flex items-center gap-1 font-semibold text-slate-700">
                              <Cpu className="h-3.5 w-3.5" />
                              <span>Output Summary Payload</span>
                            </p>
                            <pre className="max-h-48 overflow-auto text-[11px] text-slate-700">
                              {JSON.stringify(exec.output, null, 2)}
                            </pre>
                          </div>
                        )}
                      </div>
                    ) : (
                      <p className="mt-3 text-xs italic text-slate-500">
                        Agent did not run in this trace (pipeline paused or halted earlier).
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
