import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "../validation/zodResolver";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, CheckCircle2, Play, Save } from "lucide-react";
import { createIncident, submitIncident, updateIncident } from "../api/incidents";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { getErrorMessage } from "../utils/format";
import {
  INCIDENT_CATEGORIES,
  REPORTER_ROLES,
  incidentWizardSchema,
  toIncidentCreatePayload,
  type IncidentWizardValues,
} from "../validation/incident";
import type { IncidentDetail } from "../types/incident";

const WIZARD_STEPS = [
  { id: 1, label: "Incident Information" },
  { id: 2, label: "Additional Context" },
  { id: 3, label: "Validation and Review" },
  { id: 4, label: "Submit for Processing" },
] as const;

export function IncidentNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [step, setStep] = useState<number>(1);
  const [savedDraft, setSavedDraft] = useState<IncidentDetail | null>(null);
  const [pauseOnNeedsInfo, setPauseOnNeedsInfo] = useState(true);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const form = useForm<IncidentWizardValues>({
    resolver: zodResolver(incidentWizardSchema),
    mode: "onChange",
    defaultValues: {
      title: "",
      incident_category: "distress_report",
      reporter_role: "Incident Operator",
      synthetic_subject_alias: "",
      narrative_summary: "",
      is_synthetic: true,
      reported_at_text: "",
      location_context: "",
      immediate_safety_concern_reported: "unknown",
      support_requested: "",
      additional_context: "",
    },
  });

  const values = form.watch();

  const saveDraftMutation = useMutation({
    mutationFn: async (formValues: IncidentWizardValues) => {
      const payload = toIncidentCreatePayload(formValues);
      if (savedDraft) {
        return updateIncident(savedDraft.reference_code, {
          title: payload.title,
          incident_category: payload.incident_category,
          reported_at_text: payload.reported_at_text,
          location_context: payload.location_context,
          narrative_summary: payload.narrative_summary,
          immediate_safety_concern_reported: payload.immediate_safety_concern_reported,
          support_requested: payload.support_requested,
          additional_context: payload.additional_context,
        });
      }
      return createIncident(payload);
    },
    onSuccess: (record) => {
      setSavedDraft(record);
      setErrorBanner(null);
      setActionMessage(`Draft saved cleanly as ${record.reference_code}.`);
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
    },
    onError: (err) => {
      setActionMessage(null);
      setErrorBanner(getErrorMessage(err));
    },
  });

  const submitMutation = useMutation({
    mutationFn: async (formValues: IncidentWizardValues) => {
      const payload = toIncidentCreatePayload(formValues);
      const record = savedDraft
        ? await updateIncident(savedDraft.reference_code, {
            title: payload.title,
            incident_category: payload.incident_category,
            reported_at_text: payload.reported_at_text,
            location_context: payload.location_context,
            narrative_summary: payload.narrative_summary,
            immediate_safety_concern_reported: payload.immediate_safety_concern_reported,
            support_requested: payload.support_requested,
            additional_context: payload.additional_context,
          })
        : await createIncident(payload);
      setSavedDraft(record);
      return submitIncident(record.reference_code, {
        pause_on_needs_info: pauseOnNeedsInfo,
      });
    },
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["incidents"] });
      navigate(`/incidents/${res.incident.reference_code}`);
    },
    onError: (err) => {
      setErrorBanner(getErrorMessage(err));
    },
  });

  const goNext = async () => {
    setErrorBanner(null);
    if (step === 1) {
      const ok = await form.trigger([
        "title",
        "incident_category",
        "reporter_role",
        "synthetic_subject_alias",
        "narrative_summary",
        "is_synthetic",
      ]);
      if (!ok) return;
    }
    if (step === 2) {
      const ok = await form.trigger([
        "reported_at_text",
        "location_context",
        "immediate_safety_concern_reported",
        "support_requested",
        "additional_context",
      ]);
      if (!ok) return;
    }
    setStep((s) => Math.min(4, s + 1));
  };

  const handleSaveDraft = async () => {
    const ok = await form.trigger();
    if (!ok) {
      setErrorBanner("Resolve validation issues in Steps 1–2 before saving the draft.");
      return;
    }
    saveDraftMutation.mutate(form.getValues());
  };

  const handleSubmitPipeline = async () => {
    const ok = await form.trigger();
    if (!ok) {
      setErrorBanner("Resolve validation issues before submitting for AI processing.");
      return;
    }
    submitMutation.mutate(form.getValues());
  };

  const missingOptionalHints: string[] = [];
  if (!values.reported_at_text?.trim()) missingOptionalHints.push("Reported time text");
  if (!values.location_context?.trim()) missingOptionalHints.push("Location context");
  if (values.immediate_safety_concern_reported === "unknown") {
    missingOptionalHints.push("Immediate safety concern indicator (currently Unknown)");
  }
  if (!values.support_requested?.trim()) missingOptionalHints.push("Support requested");

  const safetyMismatchWarning: string | null = (() => {
    const text = values.narrative_summary ?? "";
    if (values.immediate_safety_concern_reported === "yes") {
      if (
        /\b(?:no|not|without|never)\s+(?:active\s+)?immediate\s+(?:escalation|safety|concern|risk|emergency)\b/i.test(
          text
        ) ||
        /\bnon[- ]urgent\b/i.test(text)
      ) {
        return "Immediate Safety Concern is set to 'Yes', but the narrative states there is no immediate escalation/safety concern or describes a non-urgent inquiry. Clarify Step 2 before submitting to avoid contradiction holds.";
      }
      if (values.incident_category === "referral_request") {
        return "Category is 'Referral Request' while Immediate Safety Concern is set to 'Yes'. Verify whether immediate escalation applies or switch Step 2 to 'No — Not Reported'.";
      }
    }
    if (
      values.immediate_safety_concern_reported === "no" &&
      /\b(?:immediate emergency|immediate safety concern|called emergency services)\b/i.test(
        text
      ) &&
      !/\b(?:no|not|without)\s+immediate\b/i.test(text)
    ) {
      return "Immediate Safety Concern is set to 'No', yet the narrative mentions immediate emergency phrasing. Clarify Step 2 before submitting.";
    }
    return null;
  })();

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">New Incident Intake Wizard</h1>
        <p className="mt-1 text-sm text-slate-600">
          Record only known synthetic operational facts. Missing fields remain explicit so
          downstream agents flag gaps accurately instead of inventing facts.
        </p>
      </div>

      {/* Stepper */}
      <nav aria-label="Incident Wizard Steps">
        <ol className="grid gap-2 sm:grid-cols-4">
          {WIZARD_STEPS.map((item) => {
            const active = item.id === step;
            const completed = item.id < step;
            return (
              <li
                key={item.id}
                className={`rounded-lg border px-3 py-2.5 text-xs font-medium ${
                  active
                    ? "border-slate-900 bg-slate-900 text-white"
                    : completed
                      ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                      : "border-slate-200 bg-white text-slate-600"
                }`}
              >
                <span className="block text-[10px] uppercase opacity-80">
                  Step {item.id}
                </span>
                <span>{item.label}</span>
              </li>
            );
          })}
        </ol>
      </nav>

      {errorBanner && (
        <AlertBanner variant="error" title="Wizard Validation or Submission Error">
          {errorBanner}
        </AlertBanner>
      )}
      {actionMessage && (
        <AlertBanner variant="success" title="Draft Saved">
          {actionMessage}
        </AlertBanner>
      )}

      <Card title={`Step ${step}: ${WIZARD_STEPS[step - 1].label}`}>
        <form onSubmit={(e) => e.preventDefault()} className="space-y-5">
          {step === 1 && (
            <div className="space-y-4">
              <div>
                <label
                  htmlFor="wiz-title"
                  className="block text-sm font-medium text-slate-700"
                >
                  Incident Title *
                </label>
                <input
                  id="wiz-title"
                  type="text"
                  {...form.register("title")}
                  placeholder="Synthetic distress call reported at East Residence Hall"
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {form.formState.errors.title && (
                  <p className="mt-1 text-xs text-rose-600">
                    {form.formState.errors.title.message}
                  </p>
                )}
              </div>

              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label
                    htmlFor="wiz-category"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Category *
                  </label>
                  <select
                    id="wiz-category"
                    {...form.register("incident_category")}
                    className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {INCIDENT_CATEGORIES.map((cat) => (
                      <option key={cat.value} value={cat.value}>
                        {cat.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="wiz-reporter-role"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Reporter Role *
                  </label>
                  <select
                    id="wiz-reporter-role"
                    {...form.register("reporter_role")}
                    className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {REPORTER_ROLES.map((role) => (
                      <option key={role} value={role}>
                        {role}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="wiz-alias"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Synthetic Subject Alias *
                  </label>
                  <input
                    id="wiz-alias"
                    type="text"
                    {...form.register("synthetic_subject_alias")}
                    placeholder="Synthetic-Resident-01"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                  {form.formState.errors.synthetic_subject_alias && (
                    <p className="mt-1 text-xs text-rose-600">
                      {form.formState.errors.synthetic_subject_alias.message}
                    </p>
                  )}
                </div>
              </div>

              <div>
                <label
                  htmlFor="wiz-narrative"
                  className="block text-sm font-medium text-slate-700"
                >
                  Operational Narrative Summary *
                </label>
                <textarea
                  id="wiz-narrative"
                  rows={5}
                  {...form.register("narrative_summary")}
                  placeholder="Describe only observed non-clinical procedural facts..."
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                {form.formState.errors.narrative_summary && (
                  <p className="mt-1 text-xs text-rose-600">
                    {form.formState.errors.narrative_summary.message}
                  </p>
                )}
              </div>

              <label className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
                <input
                  type="checkbox"
                  {...form.register("is_synthetic")}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300"
                />
                <span className="text-slate-700">
                  I confirm this record contains only <strong>synthetic</strong>{" "}
                  demonstration data and no real personal, student, or health information.
                </span>
              </label>
              {form.formState.errors.is_synthetic && (
                <p className="text-xs text-rose-600">
                  {form.formState.errors.is_synthetic.message}
                </p>
              )}
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="wiz-reported-at"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Reported Time (Optional)
                  </label>
                  <input
                    id="wiz-reported-at"
                    type="text"
                    {...form.register("reported_at_text")}
                    placeholder="e.g., 14:30 local campus time"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="wiz-location"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Location Context (Optional)
                  </label>
                  <input
                    id="wiz-location"
                    type="text"
                    {...form.register("location_context")}
                    placeholder="e.g., Campus East Hall Lobby"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="wiz-concern"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Immediate Safety Concern Reported
                  </label>
                  <select
                    id="wiz-concern"
                    {...form.register("immediate_safety_concern_reported")}
                    className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="unknown">Unknown / Not Specified</option>
                    <option value="yes">Yes — Immediate Escalation Concern Reported</option>
                    <option value="no">No — Not Reported</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="wiz-support"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Support Requested (Optional)
                  </label>
                  <input
                    id="wiz-support"
                    type="text"
                    {...form.register("support_requested")}
                    placeholder="e.g., Duty supervisor procedural guidance"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label
                  htmlFor="wiz-additional"
                  className="block text-sm font-medium text-slate-700"
                >
                  Additional Operational Context (Optional)
                </label>
                <textarea
                  id="wiz-additional"
                  rows={4}
                  {...form.register("additional_context")}
                  placeholder="Optional procedural notes supplied by the reporting party..."
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
                <h3 className="font-semibold text-slate-900">Intake Summary</h3>
                <dl className="mt-3 grid gap-3 sm:grid-cols-2">
                  <div>
                    <dt className="text-xs text-slate-500">Title</dt>
                    <dd className="font-medium text-slate-900">{values.title}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Category / Reporter Role</dt>
                    <dd className="text-slate-800">
                      {values.incident_category} · {values.reporter_role}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Synthetic Subject Alias</dt>
                    <dd className="text-slate-800">{values.synthetic_subject_alias}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">
                      Immediate Safety Concern Indicator
                    </dt>
                    <dd className="text-slate-800">
                      {values.immediate_safety_concern_reported}
                    </dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs text-slate-500">Narrative Summary</dt>
                    <dd className="mt-0.5 whitespace-pre-wrap text-slate-800">
                      {values.narrative_summary}
                    </dd>
                  </div>
                </dl>
              </div>

              {safetyMismatchWarning && (
                <AlertBanner
                  variant="warning"
                  title="Potential Safety Flag &amp; Narrative/Category Mismatch"
                >
                  {safetyMismatchWarning}
                </AlertBanner>
              )}

              {missingOptionalHints.length > 0 && (
                <AlertBanner variant="warning" title="Explicit Missing Context Fields">
                  The following optional context fields were left blank and will remain
                  unfilled (not invented): {missingOptionalHints.join(", ")}.
                </AlertBanner>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-4">
                <div>
                  <p className="text-sm font-medium text-slate-900">
                    Save as Draft before AI Processing
                  </p>
                  <p className="text-xs text-slate-500">
                    {savedDraft
                      ? `Draft persisted (${savedDraft.reference_code}). You can update it or continue to Step 4.`
                      : "Save a Draft record in PostgreSQL or proceed directly to Step 4."}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleSaveDraft}
                  disabled={saveDraftMutation.isPending}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  <Save className="h-4 w-4" />
                  <span>{saveDraftMutation.isPending ? "Saving..." : "Save Draft"}</span>
                </button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <AlertBanner variant="info" title="Ready for 5-Agent Procedural Pipeline">
                Submitting will persist this incident (if not already saved), run the
                Intake, SOP Retrieval, Triage (Concern Assessment), Response Planning,
                and Audit agents, and route any generated proposal to the mandatory Human
                Review gate.
              </AlertBanner>

              <label className="flex items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm">
                <input
                  type="checkbox"
                  checked={pauseOnNeedsInfo}
                  onChange={(e) => setPauseOnNeedsInfo(e.target.checked)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300"
                />
                <span>
                  <strong>Pause when Intake detects missing information</strong> (routes
                  incident to <code>Needs Information</code> instead of continuing to SOP
                  planning with incomplete context).
                </span>
              </label>

              {savedDraft && (
                <div className="flex items-center gap-2 text-xs text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>
                    Draft <strong>{savedDraft.reference_code}</strong> is saved and ready for
                    submission.
                  </span>
                </div>
              )}
            </div>
          )}

          {/* Footer controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
            <button
              type="button"
              onClick={() => (step > 1 ? setStep((s) => s - 1) : navigate("/incidents"))}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <ArrowLeft className="h-4 w-4" />
              <span>{step > 1 ? "Back" : "Cancel"}</span>
            </button>

            <div className="flex items-center gap-3">
              {step < 4 ? (
                <button
                  type="button"
                  onClick={goNext}
                  className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                >
                  <span>Next</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              ) : (
                <button
                  type="button"
                  onClick={handleSubmitPipeline}
                  disabled={submitMutation.isPending}
                  className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-5 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                >
                  <Play className="h-4 w-4" />
                  <span>
                    {submitMutation.isPending
                      ? "Processing Workflow..."
                      : "Submit Incident for Processing"}
                  </span>
                </button>
              )}
            </div>
          </div>
        </form>
      </Card>
    </div>
  );
}
