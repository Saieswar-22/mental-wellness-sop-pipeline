import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Play, ShieldAlert } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import {
  closeIncident,
  finalizeIncident,
  getIncident,
  getIncidentTimeline,
  getIncidentWorkflows,
  runIncidentWorkflow,
  submitIncident,
  updateIncident,
} from "../api/incidents";
import { getReviewHistory } from "../api/reviews";
import { ConcernAssessmentCard } from "../components/incidents/ConcernAssessmentCard";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { ProviderBadge } from "../components/ui/ProviderBadge";
import { SopReferenceList } from "../components/ui/SopReferenceList";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, formatLabel, getErrorMessage } from "../utils/format";
import { getAgentStatusMeta, getIncidentStatusMeta } from "../utils/status";

type DetailTab =
  | "overview"
  | "ai_processing"
  | "sop_references"
  | "proposed_response"
  | "human_review"
  | "activity_timeline"
  | "reports";

const TABS: Array<{ id: DetailTab; label: string }> = [
  { id: "overview", label: "Overview" },
  { id: "ai_processing", label: "AI Processing" },
  { id: "sop_references", label: "SOP References" },
  { id: "proposed_response", label: "Proposed Response" },
  { id: "human_review", label: "Human Review" },
  { id: "activity_timeline", label: "Activity Timeline" },
  { id: "reports", label: "Reports" },
];

export function IncidentDetailPage() {
  const { incidentRef = "" } = useParams();
  const { user, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<DetailTab>("overview");
  const [confirmAction, setConfirmAction] = useState<"finalize" | "close" | null>(null);
  const [editingDraft, setEditingDraft] = useState(false);
  const [draftTitle, setDraftTitle] = useState("");
  const [draftReportedAt, setDraftReportedAt] = useState("");
  const [draftLocation, setDraftLocation] = useState("");
  const [draftConcern, setDraftConcern] = useState<"unknown" | "yes" | "no">("unknown");
  const [draftSupportRequested, setDraftSupportRequested] = useState("");
  const [draftNarrative, setDraftNarrative] = useState("");
  const [draftContext, setDraftContext] = useState("");
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  const incidentQuery = useQuery({
    queryKey: ["incident", incidentRef],
    queryFn: () => getIncident(incidentRef),
    enabled: Boolean(incidentRef),
  });

  const workflowsQuery = useQuery({
    queryKey: ["incident", incidentRef, "workflows"],
    queryFn: () => getIncidentWorkflows(incidentRef),
    enabled: Boolean(incidentRef),
  });

  const timelineQuery = useQuery({
    queryKey: ["incident", incidentRef, "timeline"],
    queryFn: () => getIncidentTimeline(incidentRef),
    enabled: Boolean(incidentRef),
  });

  const reviewHistoryQuery = useQuery({
    queryKey: ["incident", incidentRef, "reviews"],
    queryFn: () => getReviewHistory(incidentRef),
    enabled: Boolean(incidentRef),
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["incident", incidentRef] });
    void queryClient.invalidateQueries({ queryKey: ["incidents"] });
    void queryClient.invalidateQueries({ queryKey: ["reviews"] });
  };

  useEffect(() => {
    setEditingDraft(false);
    setConfirmAction(null);
    setFeedback(null);
    setActiveTab("overview");
  }, [incidentRef]);

  const submitMutation = useMutation({
    mutationFn: () => submitIncident(incidentRef, { pause_on_needs_info: true }),
    onSuccess: (res) => {
      setFeedback({
        tone: "success",
        text: `Incident submitted. Current workflow state: ${getIncidentStatusMeta(res.incident.status).label}.`,
      });
      refreshAll();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const rerunMutation = useMutation({
    mutationFn: () => runIncidentWorkflow(incidentRef, { pause_on_needs_info: true }),
    onSuccess: (res) => {
      setFeedback({
        tone: "success",
        text: `Workflow processed (${getIncidentStatusMeta(res.incident.status).label}).`,
      });
      refreshAll();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const updateDraftMutation = useMutation({
    mutationFn: () => {
      let concern: boolean | null = null;
      if (draftConcern === "yes") concern = true;
      if (draftConcern === "no") concern = false;
      return updateIncident(incidentRef, {
        title: draftTitle.trim() || undefined,
        reported_at_text: draftReportedAt.trim() || null,
        location_context: draftLocation.trim() || null,
        immediate_safety_concern_reported: concern,
        support_requested: draftSupportRequested.trim() || null,
        narrative_summary: draftNarrative,
        additional_context: draftContext.trim() || null,
      });
    },
    onSuccess: () => {
      setEditingDraft(false);
      setFeedback({ tone: "success", text: "Incident details updated." });
      refreshAll();
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const finalizeMutation = useMutation({
    mutationFn: () => finalizeIncident(incidentRef),
    onSuccess: () => {
      setConfirmAction(null);
      setFeedback({
        tone: "success",
        text: "Incident finalized strictly following authorized human Reviewer approval.",
      });
      refreshAll();
    },
    onError: (err) => {
      setConfirmAction(null);
      setFeedback({ tone: "error", text: getErrorMessage(err) });
    },
  });

  const closeMutation = useMutation({
    mutationFn: () => closeIncident(incidentRef),
    onSuccess: () => {
      setConfirmAction(null);
      setFeedback({ tone: "success", text: "Incident closed." });
      refreshAll();
    },
    onError: (err) => {
      setConfirmAction(null);
      setFeedback({ tone: "error", text: getErrorMessage(err) });
    },
  });

  if (incidentQuery.isLoading) {
    return <LoadingState label={`Loading incident ${incidentRef}...`} />;
  }

  if (incidentQuery.error || !incidentQuery.data) {
    return (
      <AlertBanner variant="error" title="Unable to Load Incident">
        {getErrorMessage(incidentQuery.error)}
      </AlertBanner>
    );
  }

  const incident = incidentQuery.data;
  const statusMeta = getIncidentStatusMeta(incident.status);
  const runs = workflowsQuery.data?.workflow_runs ?? [];
  const latestRun = runs.length > 0 ? runs[runs.length - 1] : undefined;
  const proposals = workflowsQuery.data?.proposed_responses ?? [];
  const latestProposal =
    proposals.length > 0
      ? proposals.reduce((best, cur) =>
          cur.version_number >= best.version_number ? cur : best
        )
      : undefined;
  const timeline = timelineQuery.data ?? [];
  const reviewHistory = reviewHistoryQuery.data ?? [];

  const canEditDraft =
    hasPermission("incident:update_own") &&
    ["draft", "needs_information", "revision_requested"].includes(incident.status);
  const canSubmit =
    hasPermission("incident:submit") && incident.status === "draft";
  const canRerun =
    hasPermission("incident:run_workflow") &&
    ["submitted", "needs_information", "revision_requested", "processing_failed"].includes(
      incident.status
    );
  const canFinalize =
    hasPermission("incident:finalize") && incident.status === "approved_by_reviewer";
  const canClose =
    hasPermission("incident:finalize") &&
    ["finalized", "rejected_by_reviewer"].includes(incident.status);

  const openDraftEditor = () => {
    setDraftTitle(incident.title);
    setDraftReportedAt(incident.reported_at_text ?? "");
    setDraftLocation(incident.location_context ?? "");
    setDraftConcern(
      incident.immediate_safety_concern_reported === true
        ? "yes"
        : incident.immediate_safety_concern_reported === false
          ? "no"
          : "unknown"
    );
    setDraftSupportRequested(incident.support_requested ?? "");
    setDraftNarrative(incident.narrative_summary);
    setDraftContext(incident.additional_context ?? "");
    setEditingDraft(true);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-sm font-semibold text-slate-600">
              {incident.reference_code}
            </span>
            <StatusBadge label={statusMeta.label} tone={statusMeta.tone} />
            {latestProposal && (
              <ProviderBadge
                provider={latestProposal.provider}
                model={latestProposal.model}
                isSimulated={latestProposal.is_simulated}
              />
            )}
          </div>
          <h1 className="mt-1 text-2xl font-bold text-slate-900">{incident.title}</h1>
          <p className="mt-1 text-xs text-slate-500">
            Category: {formatLabel(incident.incident_category)} · Subject Alias:{" "}
            {incident.synthetic_subject_alias} · Updated{" "}
            {formatDateTime(incident.updated_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canEditDraft && !editingDraft && (
            <button
              type="button"
              onClick={openDraftEditor}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Edit Details
            </button>
          )}
          {canSubmit && (
            <button
              type="button"
              onClick={() => submitMutation.mutate()}
              disabled={submitMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              <span>{submitMutation.isPending ? "Submitting..." : "Submit Incident"}</span>
            </button>
          )}
          {canRerun && (
            <button
              type="button"
              onClick={() => rerunMutation.mutate()}
              disabled={rerunMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Play className="h-4 w-4" />
              <span>{rerunMutation.isPending ? "Running..." : "Run AI Workflow"}</span>
            </button>
          )}
          {canFinalize && (
            <button
              type="button"
              onClick={() => setConfirmAction("finalize")}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
            >
              <CheckCircle2 className="h-4 w-4" />
              <span>Finalize Incident</span>
            </button>
          )}
          {canClose && (
            <button
              type="button"
              onClick={() => setConfirmAction("close")}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Close Incident
            </button>
          )}
        </div>
      </div>

      {feedback && (
        <AlertBanner variant={feedback.tone}>{feedback.text}</AlertBanner>
      )}
      {workflowsQuery.error && (
        <AlertBanner variant="error" title="Unable to Load Workflow Results">
          {getErrorMessage(workflowsQuery.error)}
        </AlertBanner>
      )}
      {reviewHistoryQuery.error && (
        <AlertBanner variant="error" title="Unable to Load Review History">
          {getErrorMessage(reviewHistoryQuery.error)}
        </AlertBanner>
      )}
      {timelineQuery.error && (
        <AlertBanner variant="error" title="Unable to Load Activity Timeline">
          {getErrorMessage(timelineQuery.error)}
        </AlertBanner>
      )}

      {/* Seven Tabs Navigation */}
      <div className="border-b border-slate-200">
        <nav
          aria-label="Incident Detail Tabs"
          className="-mb-px flex flex-wrap gap-1 overflow-x-auto"
          role="tablist"
        >
          {TABS.map((tab) => {
            const selected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => setActiveTab(tab.id)}
                className={`whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
                  selected
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Tab 1: Overview */}
      {activeTab === "overview" && (
        <div className="space-y-6">
          <Card title="Operational Incident Overview">
          {editingDraft ? (
            <div className="space-y-4">
              <div>
                <label htmlFor="edit-title" className="block text-sm font-medium text-slate-700">
                  Incident Title
                </label>
                <input
                  id="edit-title"
                  type="text"
                  value={draftTitle}
                  onChange={(e) => setDraftTitle(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-reported-at" className="block text-sm font-medium text-slate-700">
                    Reported Time
                  </label>
                  <input
                    id="edit-reported-at"
                    type="text"
                    value={draftReportedAt}
                    onChange={(e) => setDraftReportedAt(e.target.value)}
                    placeholder="e.g., 14:30 local time"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="edit-location" className="block text-sm font-medium text-slate-700">
                    Location Context
                  </label>
                  <input
                    id="edit-location"
                    type="text"
                    value={draftLocation}
                    onChange={(e) => setDraftLocation(e.target.value)}
                    placeholder="e.g., Campus East Hall"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="edit-concern" className="block text-sm font-medium text-slate-700">
                    Immediate Safety Concern Reported
                  </label>
                  <select
                    id="edit-concern"
                    value={draftConcern}
                    onChange={(e) => setDraftConcern(e.target.value as "unknown" | "yes" | "no")}
                    className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="unknown">Unknown / Not Specified</option>
                    <option value="yes">Yes — Immediate Concern Reported</option>
                    <option value="no">No — Not Reported</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="edit-support" className="block text-sm font-medium text-slate-700">
                    Support Requested
                  </label>
                  <input
                    id="edit-support"
                    type="text"
                    value={draftSupportRequested}
                    onChange={(e) => setDraftSupportRequested(e.target.value)}
                    placeholder="e.g., Duty supervisor consultation"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="edit-narrative" className="block text-sm font-medium text-slate-700">
                  Narrative Summary
                </label>
                <textarea
                  id="edit-narrative"
                  rows={4}
                  value={draftNarrative}
                  onChange={(e) => setDraftNarrative(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="edit-context" className="block text-sm font-medium text-slate-700">
                  Additional Context
                </label>
                <textarea
                  id="edit-context"
                  rows={3}
                  value={draftContext}
                  onChange={(e) => setDraftContext(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => updateDraftMutation.mutate()}
                  disabled={updateDraftMutation.isPending}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white"
                >
                  Save Changes
                </button>
                <button
                  type="button"
                  onClick={() => setEditingDraft(false)}
                  className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <dl className="grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs font-medium text-slate-500">Reference Code</dt>
                <dd className="mt-0.5 font-mono font-semibold text-slate-900">
                  {incident.reference_code}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Reporter Role</dt>
                <dd className="mt-0.5 text-slate-800">{incident.reporter_role}</dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Reported Time Text</dt>
                <dd className="mt-0.5 text-slate-800">
                  {incident.reported_at_text || "Not supplied"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Location Context</dt>
                <dd className="mt-0.5 text-slate-800">
                  {incident.location_context || "Not supplied"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">
                  Immediate Safety Concern Reported
                </dt>
                <dd className="mt-0.5 text-slate-800">
                  {incident.immediate_safety_concern_reported === true
                    ? "Yes (Reported)"
                    : incident.immediate_safety_concern_reported === false
                      ? "No"
                      : "Unknown / Not Specified"}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-medium text-slate-500">Support Requested</dt>
                <dd className="mt-0.5 text-slate-800">
                  {incident.support_requested || "Not specified"}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs font-medium text-slate-500">Narrative Summary</dt>
                <dd className="mt-1 whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-800">
                  {incident.narrative_summary}
                </dd>
              </div>
              {incident.additional_context && (
                <div className="sm:col-span-2">
                  <dt className="text-xs font-medium text-slate-500">Additional Context</dt>
                  <dd className="mt-1 whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-800">
                    {incident.additional_context}
                  </dd>
                </div>
              )}
            </dl>
          )}
          </Card>

          {latestProposal?.concern_assessment && (
            <ConcernAssessmentCard
              assessment={latestProposal.concern_assessment}
              incidentStatus={incident.status}
              reviewHistory={reviewHistory}
              provider={latestProposal.provider}
              model={latestProposal.model}
              isSimulated={latestProposal.is_simulated}
            />
          )}
        </div>
      )}

      {/* Tab 2: AI Processing */}
      {activeTab === "ai_processing" && (
        <div className="space-y-4">
          {workflowsQuery.isLoading ? (
            <LoadingState label="Loading workflow executions..." />
          ) : runs.length === 0 ? (
            <EmptyState
              title="No AI Processing Runs Yet"
              description="Submit this incident to execute the 5-agent procedural pipeline."
            />
          ) : (
            runs.map((run) => {
              const runMeta = getIncidentStatusMeta(run.status);
              return (
                <Card
                  key={run.workflow_run_id}
                  title={`Workflow Trace ${run.trace_id}`}
                  subtitle={`Started ${formatDateTime(run.started_at)} · Completed ${formatDateTime(run.completed_at)}`}
                  actions={
                    <div className="flex flex-wrap items-center gap-2">
                      <ProviderBadge
                        provider={run.provider}
                        model={run.model}
                        isSimulated={run.is_simulated}
                      />
                      <StatusBadge label={runMeta.label} tone={runMeta.tone} />
                    </div>
                  }
                >
                  {run.error_message && (
                    <AlertBanner variant="error" title="Workflow Error" className="mb-4">
                      {run.error_message}
                    </AlertBanner>
                  )}
                  <div className="space-y-3">
                    {run.executions.map((exec) => {
                      const agentMeta = getAgentStatusMeta(exec.status);
                      return (
                        <div
                          key={exec.id}
                          className="rounded-lg border border-slate-200 p-3 text-sm"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                                #{exec.step_order}
                              </span>
                              <span className="font-semibold text-slate-900">
                                {formatLabel(exec.agent_name)} Agent
                              </span>
                            </div>
                            <div className="flex flex-wrap items-center gap-2">
                              <ProviderBadge
                                provider={exec.provider}
                                model={exec.model}
                                isSimulated={exec.is_simulated}
                              />
                              <StatusBadge label={agentMeta.label} tone={agentMeta.tone} />
                            </div>
                          </div>
                          <p className="mt-1 text-xs text-slate-500">
                            Started: {formatDateTime(exec.started_at)} · Completed:{" "}
                            {formatDateTime(exec.completed_at)}
                          </p>
                          {exec.error_message && (
                            <p className="mt-2 rounded bg-rose-50 p-2 text-xs text-rose-700">
                              {exec.error_type ? `${exec.error_type}: ` : ""}
                              {exec.error_message}
                            </p>
                          )}
                          {exec.output && (
                            <details className="mt-2">
                              <summary className="cursor-pointer text-xs font-medium text-sky-700">
                                Inspect validated agent output JSON
                              </summary>
                              <pre className="mt-2 max-h-60 overflow-auto rounded bg-slate-900 p-3 text-xs text-slate-100">
                                {JSON.stringify(exec.output, null, 2)}
                              </pre>
                            </details>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </Card>
              );
            })
          )}
        </div>
      )}

      {/* Tab 3: SOP References */}
      {activeTab === "sop_references" && (
        <Card
          title="Retrieved Published SOP References"
          subtitle="Only active published SOP passages returned by RAG/SOPRetrievalAgent are displayed"
        >
          <SopReferenceList
            references={latestProposal?.source_references ?? []}
            emptyMessage="No published SOP passages were cited for the latest proposal. Do not fabricate or extrapolate ungrounded SOP references."
          />
        </Card>
      )}

      {/* Tab 4: Proposed Response */}
      {activeTab === "proposed_response" && (
        <div className="space-y-4">
          {!latestProposal ? (
            <EmptyState
              title="No Proposed Response Generated"
              description="Run the workflow after supplying required incident information to generate a procedural proposal for human review."
            />
          ) : (
            <div className="space-y-5">
              {latestProposal.concern_assessment && (
                <ConcernAssessmentCard
                  assessment={latestProposal.concern_assessment}
                  incidentStatus={incident.status}
                  reviewHistory={reviewHistory}
                  provider={latestProposal.provider}
                  model={latestProposal.model}
                  isSimulated={latestProposal.is_simulated}
                />
              )}
              <Card
                title={`Proposed Procedural Plan (v${latestProposal.version_number})`}
              subtitle={`Trace ${latestProposal.trace_id} · Created ${formatDateTime(latestProposal.created_at)}`}
              actions={
                <ProviderBadge
                  provider={latestProposal.provider}
                  model={latestProposal.model}
                  isSimulated={latestProposal.is_simulated}
                />
              }
            >
              <AlertBanner
                variant="warning"
                title="AI-Generated Proposal — Mandatory Human Review Required"
                className="mb-4"
              >
                This output is an AI-generated procedural proposal ({latestProposal.status}
                ). It is NOT an approved institutional directive and CANNOT be finalized
                until an authorized human Reviewer approves it.
              </AlertBanner>

              <p className="text-sm leading-relaxed text-slate-800">
                {latestProposal.summary}
              </p>

              {latestProposal.operational_flags.length > 0 && (
                <div className="mt-5">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Operational Coordination Flags
                  </h3>
                  <div className="mt-2 grid gap-3 sm:grid-cols-2">
                    {latestProposal.operational_flags.map((flag, idx) => (
                      <div
                        key={`${flag.code}-${idx}`}
                        className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs"
                      >
                        <p className="font-semibold text-amber-900">
                          {flag.label} ({formatLabel(flag.urgency_level)})
                        </p>
                        <p className="mt-1 text-amber-800">{flag.rationale}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="mt-5">
                <h3 className="text-sm font-semibold text-slate-900">
                  Proposed Procedural Steps
                </h3>
                {latestProposal.proposed_steps.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">
                    No procedural steps were returned.
                  </p>
                ) : (
                  <ol className="mt-2 space-y-2.5">
                    {latestProposal.proposed_steps.map((step) => (
                      <li
                        key={step.step_number}
                        className="rounded-lg border border-slate-200 p-3 text-sm"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">
                            Step {step.step_number}: {step.responsible_role}
                          </span>
                          <span
                            className={`rounded px-2 py-0.5 text-xs font-medium ${
                              step.is_source_backed
                                ? "bg-emerald-50 text-emerald-800"
                                : "bg-amber-50 text-amber-800"
                            }`}
                          >
                            {step.is_source_backed
                              ? `Grounded (${step.citation_sop_ids.join(", ")})`
                              : "Gap / Unsourced"}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-700">{step.action}</p>
                        {step.gap_note && (
                          <p className="mt-1 text-xs text-amber-700">
                            Gap note: {step.gap_note}
                          </p>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
              </div>

              {(latestProposal.missing_information.length > 0 ||
                latestProposal.uncertainty_notes.length > 0 ||
                latestProposal.information_gaps.length > 0) && (
                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <h4 className="font-semibold text-slate-900">
                      Missing Information & Gaps
                    </h4>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-700">
                      {[
                        ...latestProposal.missing_information,
                        ...latestProposal.information_gaps,
                      ].map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                    <h4 className="font-semibold text-slate-900">
                      Assumptions & Uncertainty Notes
                    </h4>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-700">
                      {[
                        ...latestProposal.assumptions,
                        ...latestProposal.uncertainty_notes,
                      ].map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
              </Card>
            </div>
          )}
        </div>
      )}

      {/* Tab 5: Human Review */}
      {activeTab === "human_review" && (
        <Card
          title="Human Review Gate & Decision History"
          subtitle="Only authorized Reviewer accounts can approve, reject, or request revision"
          actions={
            user?.role === "reviewer" &&
            incident.status === "awaiting_human_review" ? (
              <Link
                to={`/reviews?incident=${incident.reference_code}`}
                className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
              >
                Decide in Human Review Workspace →
              </Link>
            ) : undefined
          }
        >
          {user?.role !== "reviewer" && (
            <AlertBanner variant="info" className="mb-4">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                <span>
                  Human review decisions are strictly restricted to users with the{" "}
                  <strong>Reviewer</strong> role. Administrators and Incident Operators cannot
                  approve or reject proposals.
                </span>
              </div>
            </AlertBanner>
          )}

          {(latestProposal?.concern_assessment?.contradictions.length ?? 0) > 0 && (
            <AlertBanner
              variant="error"
              title="Unresolved Conflicting Statements Preserved for Human Verification"
              className="mb-4"
            >
              <ul className="list-disc space-y-1 pl-4 text-xs">
                {latestProposal!.concern_assessment!.contradictions.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </AlertBanner>
          )}

          {reviewHistory.length === 0 ? (
            <EmptyState
              title="No Human Review Decisions Recorded"
              description="Decisions made by authorized Reviewers appear here with mandatory rationale and timestamps."
            />
          ) : (
            <ul className="space-y-3">
              {reviewHistory.map((rev) => (
                <li
                  key={rev.id}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      Decision: {formatLabel(rev.decision)}
                    </span>
                    <span className="text-xs text-slate-500">
                      {rev.reviewer_email ?? rev.reviewer_id} ·{" "}
                      {formatDateTime(rev.decided_at)}
                    </span>
                  </div>
                  <p className="mt-2 text-slate-700">
                    <strong>Rationale:</strong> {rev.rationale}
                  </p>
                  {rev.review_notes && (
                    <p className="mt-1 text-xs text-slate-600">
                      <strong>Notes:</strong> {rev.review_notes}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {/* Tab 6: Activity Timeline */}
      {activeTab === "activity_timeline" && (
        <Card
          title="Chronological Activity Timeline"
          subtitle="Immutable sequence of incident intake, workflow execution, review, and closure events"
        >
          {timelineQuery.isLoading ? (
            <LoadingState label="Loading activity timeline..." />
          ) : timeline.length === 0 ? (
            <EmptyState
              title="No Timeline Events"
              description="Timeline entries will appear as actions occur."
            />
          ) : (
            <ol className="space-y-3">
              {timeline.map((item, idx) => (
                <li
                  key={`${item.timestamp}-${idx}`}
                  className="rounded-lg border border-slate-200 p-3 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{item.summary}</span>
                    <span className="text-xs text-slate-500">
                      {formatDateTime(item.timestamp)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Event: {item.event_type} · Source: {item.source}
                    {item.actor_role ? ` · Role: ${item.actor_role}` : ""}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      )}

      {/* Tab 7: Reports */}
      {activeTab === "reports" && (
        <Card
          title="Incident Procedural Report Summary"
          subtitle="Read-only operational record compiled strictly from persisted backend state"
        >
          <dl className="grid gap-4 text-sm sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 p-3">
              <dt className="text-xs text-slate-500">Workflow Runs</dt>
              <dd className="mt-1 text-2xl font-bold text-slate-900">{runs.length}</dd>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <dt className="text-xs text-slate-500">Cited Published SOP Passages</dt>
              <dd className="mt-1 text-2xl font-bold text-slate-900">
                {latestProposal?.source_references.length ?? 0}
              </dd>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <dt className="text-xs text-slate-500">Recorded Human Reviews</dt>
              <dd className="mt-1 text-2xl font-bold text-slate-900">
                {reviewHistory.length}
              </dd>
            </div>
          </dl>

          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
            <p>
              <strong>Latest Trace ID:</strong> {latestRun?.trace_id ?? "None"}
            </p>
            <p className="mt-1">
              <strong>Finalized Timestamp:</strong> {formatDateTime(incident.finalized_at)}
            </p>
            <p className="mt-1">
              <strong>Closed Timestamp:</strong> {formatDateTime(incident.closed_at)}
            </p>
          </div>
        </Card>
      )}

      <ConfirmDialog
        open={confirmAction !== null}
        title={
          confirmAction === "finalize" ? "Finalize Approved Incident?" : "Close Incident?"
        }
        description={
          confirmAction === "finalize"
            ? `This transitions ${incident.reference_code} to Finalized based on Reviewer approval.`
            : `This transitions ${incident.reference_code} to Closed.`
        }
        confirmLabel={confirmAction === "finalize" ? "Finalize" : "Close Incident"}
        isPending={finalizeMutation.isPending || closeMutation.isPending}
        onCancel={() => setConfirmAction(null)}
        onConfirm={() => {
          if (confirmAction === "finalize") finalizeMutation.mutate();
          if (confirmAction === "close") closeMutation.mutate();
        }}
      />
    </div>
  );
}
