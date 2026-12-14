import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "../validation/zodResolver";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { listReviewQueue, submitReviewDecision } from "../api/reviews";
import { ConcernAssessmentCard } from "../components/incidents/ConcernAssessmentCard";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { ProviderBadge } from "../components/ui/ProviderBadge";
import { SopReferenceList } from "../components/ui/SopReferenceList";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, formatLabel, getErrorMessage } from "../utils/format";
import { getIncidentStatusMeta } from "../utils/status";
import {
  reviewDecisionSchema,
  type ReviewDecisionFormValues,
} from "../validation/review";
import type { ReviewDecision } from "../types/common";

export function HumanReviewPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const queryClient = useQueryClient();
  const [selectedRef, setSelectedRef] = useState<string>(
    searchParams.get("incident") ?? ""
  );
  const [pendingSubmitValues, setPendingSubmitValues] =
    useState<ReviewDecisionFormValues | null>(null);
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  const queueQuery = useQuery({
    queryKey: ["reviews", "queue"],
    queryFn: listReviewQueue,
  });

  const form = useForm<ReviewDecisionFormValues>({
    resolver: zodResolver(reviewDecisionSchema),
    defaultValues: {
      decision: "approve",
      rationale: "",
      review_notes: "",
    },
  });

  useEffect(() => {
    const items = queueQuery.data ?? [];
    if (items.length === 0) {
      setSelectedRef("");
      return;
    }
    const exists = items.some((i) => i.incident.reference_code === selectedRef);
    if (!exists) {
      setSelectedRef(items[0].incident.reference_code);
    }
  }, [queueQuery.data, selectedRef]);

  useEffect(() => {
    form.reset({ decision: "approve", rationale: "", review_notes: "" });
    setPendingSubmitValues(null);
  }, [selectedRef, form]);

  const decisionMutation = useMutation({
    mutationFn: (payload: ReviewDecisionFormValues) =>
      submitReviewDecision(selectedRef, {
        decision: payload.decision,
        rationale: payload.rationale,
        review_notes: payload.review_notes?.trim() || null,
      }),
    onSuccess: (res) => {
      setPendingSubmitValues(null);
      form.reset({ decision: "approve", rationale: "", review_notes: "" });
      setFeedback({
        tone: "success",
        text: `Decision '${formatLabel(res.review.decision)}' persisted for ${res.incident.reference_code}. Status is now ${getIncidentStatusMeta(res.incident.status).label}.`,
      });
      void queryClient.invalidateQueries({ queryKey: ["reviews"] });
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
    onError: (err) => {
      setPendingSubmitValues(null);
      setFeedback({ tone: "error", text: getErrorMessage(err) });
    },
  });

  const queueItems = queueQuery.data ?? [];
  const activeItem =
    queueItems.find((i) => i.incident.reference_code === selectedRef) ?? queueItems[0];

  const triggerConfirmation = async (decision: ReviewDecision) => {
    form.setValue("decision", decision, { shouldValidate: false });
    const ok = await form.trigger();
    if (!ok) {
      setPendingSubmitValues(null);
      return;
    }
    setPendingSubmitValues({ ...form.getValues(), decision });
  };

  if (user?.role !== "reviewer") {
    return (
      <AlertBanner variant="error" title="Reviewer Authorization Required">
        Only accounts with the <strong>Reviewer</strong> role can access the Human Review
        decision workspace. Administrators and Incident Operators cannot make review
        decisions.
      </AlertBanner>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Human Review Workspace</h1>
        <p className="mt-1 text-sm text-slate-600">
          Mandatory human oversight gate. Inspect retrieved SOP citations, missing
          information, and proposed steps before recording an explicit decision.
        </p>
      </div>

      {feedback && <AlertBanner variant={feedback.tone}>{feedback.text}</AlertBanner>}
      {queueQuery.error && (
        <AlertBanner variant="error">{getErrorMessage(queueQuery.error)}</AlertBanner>
      )}

      {queueQuery.isLoading ? (
        <LoadingState label="Loading incidents awaiting human review..." />
      ) : queueItems.length === 0 ? (
        <EmptyState
          title="Human Review Queue Empty"
          description="No incidents are currently held in 'Awaiting Human Review'."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Left queue list */}
          <Card title={`Queue (${queueItems.length})`} className="lg:col-span-1">
            <ul className="space-y-2">
              {queueItems.map((item) => {
                const isSelected =
                  item.incident.reference_code === activeItem?.incident.reference_code;
                return (
                  <li key={item.incident.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedRef(item.incident.reference_code);
                        setSearchParams({ incident: item.incident.reference_code });
                        setFeedback(null);
                      }}
                      className={`w-full rounded-lg border p-3 text-left text-sm transition-colors ${
                        isSelected
                          ? "border-slate-900 bg-slate-900 text-white"
                          : "border-slate-200 bg-white text-slate-800 hover:bg-slate-50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-semibold">
                          {item.incident.reference_code}
                        </span>
                        <span className="text-[11px] opacity-80">
                          {formatLabel(item.incident.incident_category)}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 font-medium">
                        {item.incident.title}
                      </p>
                      {(item.proposed_response.concern_assessment?.urgency_level ===
                        "level_1_immediate_human_attention" ||
                        item.proposed_response.concern_assessment?.escalation_required) && (
                        <span
                          className={`mt-1.5 inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                            isSelected
                              ? "bg-rose-500 text-white"
                              : "bg-rose-100 text-rose-800"
                          }`}
                        >
                          LEVEL 1 — Immediate Attention
                        </span>
                      )}
                    </button>
                  </li>
                );
              })}
            </ul>
          </Card>

          {/* Right review workspace */}
          {activeItem && (
            <div className="space-y-5 lg:col-span-2">
              {activeItem.proposed_response.concern_assessment && (
                <ConcernAssessmentCard
                  assessment={activeItem.proposed_response.concern_assessment}
                  incidentStatus={activeItem.incident.status}
                  reviewHistory={activeItem.review_history}
                  provider={activeItem.proposed_response.provider}
                  model={activeItem.proposed_response.model}
                  isSimulated={activeItem.proposed_response.is_simulated}
                />
              )}
              <Card
                title={`${activeItem.incident.reference_code}: ${activeItem.incident.title}`}
                subtitle={`Subject Alias: ${activeItem.incident.synthetic_subject_alias} · Proposal v${activeItem.proposed_response.version_number}`}
                actions={
                  <div className="flex flex-wrap items-center gap-2">
                    <ProviderBadge
                      provider={activeItem.proposed_response.provider}
                      model={activeItem.proposed_response.model}
                      isSimulated={activeItem.proposed_response.is_simulated}
                    />
                    <StatusBadge
                      label={getIncidentStatusMeta(activeItem.incident.status).label}
                      tone={getIncidentStatusMeta(activeItem.incident.status).tone}
                    />
                  </div>
                }
              >
                <div className="space-y-4 text-sm">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                    <p className="text-xs font-semibold uppercase text-slate-500">
                      Incident Narrative
                    </p>
                    <p className="mt-1 whitespace-pre-wrap text-slate-800">
                      {activeItem.incident.narrative_summary}
                    </p>
                  </div>

                  <div>
                    <h3 className="font-semibold text-slate-900">
                      Proposed Procedural Plan
                    </h3>
                    <p className="mt-1 text-slate-700">
                      {activeItem.proposed_response.summary}
                    </p>
                    <ol className="mt-3 space-y-2">
                      {activeItem.proposed_response.proposed_steps.map((step) => (
                        <li
                          key={step.step_number}
                          className="rounded-lg border border-slate-200 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">
                              Step {step.step_number} ({step.responsible_role}):
                            </span>
                            <span
                              className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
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
                            <p className="mt-1 text-[11px] text-amber-700">
                              Gap note: {step.gap_note}
                            </p>
                          )}
                        </li>
                      ))}
                    </ol>
                  </div>

                  <div>
                    <h3 className="mb-2 font-semibold text-slate-900">
                      Retrieved Published SOP References
                    </h3>
                    <SopReferenceList
                      references={activeItem.proposed_response.source_references}
                    />
                  </div>

                  {(activeItem.proposed_response.concern_assessment?.contradictions.length ?? 0) > 0 && (
                    <AlertBanner
                      variant="error"
                      title="Unresolved Conflicting Statements Preserved for Reviewer Verification"
                    >
                      <ul className="list-disc space-y-1 pl-4 text-xs">
                        {activeItem.proposed_response.concern_assessment!.contradictions.map(
                          (item, idx) => (
                            <li key={idx}>{item}</li>
                          )
                        )}
                      </ul>
                    </AlertBanner>
                  )}

                  {(activeItem.proposed_response.missing_information.length > 0 ||
                    activeItem.proposed_response.uncertainty_notes.length > 0) && (
                    <AlertBanner
                      variant="warning"
                      title="Missing Information & Uncertainty Notes"
                    >
                      <ul className="list-disc space-y-1 pl-4 text-xs">
                        {[
                          ...activeItem.proposed_response.missing_information,
                          ...activeItem.proposed_response.uncertainty_notes,
                        ].map((item, idx) => (
                          <li key={idx}>{item}</li>
                        ))}
                      </ul>
                    </AlertBanner>
                  )}
                </div>
              </Card>

              <Card title="Record Reviewer Decision">
                <form onSubmit={(e) => e.preventDefault()} className="space-y-4">
                  <div>
                    <label
                      htmlFor="review-rationale"
                      className="block text-sm font-medium text-slate-700"
                    >
                      Mandatory Review Rationale *
                    </label>
                    <textarea
                      id="review-rationale"
                      rows={3}
                      {...form.register("rationale")}
                      placeholder="Explain why this procedural proposal is approved, rejected, or requires revision..."
                      className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                    {form.formState.errors.rationale && (
                      <p className="mt-1 text-xs text-rose-600">
                        {form.formState.errors.rationale.message}
                      </p>
                    )}
                  </div>

                  <div>
                    <label
                      htmlFor="review-notes"
                      className="block text-sm font-medium text-slate-700"
                    >
                      Additional Reviewer Notes (Optional)
                    </label>
                    <textarea
                      id="review-notes"
                      rows={2}
                      {...form.register("review_notes")}
                      placeholder="Optional follow-up notes for operators..."
                      className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>

                  <div className="flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={() => void triggerConfirmation("approve")}
                      disabled={decisionMutation.isPending}
                      className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-4 w-4" />
                      <span>Approve Proposal</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => void triggerConfirmation("request_revision")}
                      disabled={decisionMutation.isPending}
                      className="inline-flex items-center gap-2 rounded-lg bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      <RotateCcw className="h-4 w-4" />
                      <span>Request Revision</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => void triggerConfirmation("reject")}
                      disabled={decisionMutation.isPending}
                      className="inline-flex items-center gap-2 rounded-lg bg-rose-700 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-800 disabled:opacity-50"
                    >
                      <XCircle className="h-4 w-4" />
                      <span>Reject Proposal</span>
                    </button>
                  </div>
                </form>
              </Card>

              <Card title="Prior Review History">
                {activeItem.review_history.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    No prior human review decisions recorded for this incident.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {activeItem.review_history.map((rev) => (
                      <li
                        key={rev.id}
                        className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs"
                      >
                        <div className="flex justify-between font-semibold text-slate-900">
                          <span>{formatLabel(rev.decision)}</span>
                          <span className="font-normal text-slate-500">
                            {formatDateTime(rev.decided_at)}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-700">{rev.rationale}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </div>
          )}
        </div>
      )}

      <ConfirmDialog
        open={pendingSubmitValues !== null}
        title="Confirm Human Review Decision"
        description={
          pendingSubmitValues
            ? `Submit '${formatLabel(pendingSubmitValues.decision)}' for ${activeItem?.incident.reference_code ?? ""}? This decision is permanently audited.`
            : ""
        }
        confirmLabel="Confirm Decision"
        confirmTone={pendingSubmitValues?.decision === "reject" ? "danger" : "primary"}
        isPending={decisionMutation.isPending}
        onCancel={() => setPendingSubmitValues(null)}
        onConfirm={() => {
          if (pendingSubmitValues) decisionMutation.mutate(pendingSubmitValues);
        }}
      />
    </div>
  );
}
