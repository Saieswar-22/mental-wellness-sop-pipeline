import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from "lucide-react";
import type { ConcernAssessment, ConcernUrgencyLevel } from "../../types/incident";
import type { HumanReviewRecord } from "../../types/review";
import type { IncidentStatus, ProviderMode } from "../../types/common";
import { formatDateTime, formatLabel } from "../../utils/format";
import { getIncidentStatusMeta } from "../../utils/status";
import { ProviderBadge } from "../ui/ProviderBadge";
import { SopReferenceList } from "../ui/SopReferenceList";
import { StatusBadge } from "../ui/StatusBadge";

interface ConcernAssessmentCardProps {
  assessment: ConcernAssessment;
  incidentStatus: IncidentStatus;
  reviewHistory?: HumanReviewRecord[];
  provider: ProviderMode;
  model: string;
  isSimulated: boolean;
}

function getUrgencyStyle(level: ConcernUrgencyLevel): {
  badgeTone: "rose" | "amber" | "blue" | "indigo";
  panelBorder: string;
  panelBg: string;
} {
  switch (level) {
    case "level_1_immediate_human_attention":
      return {
        badgeTone: "rose",
        panelBorder: "border-rose-300",
        panelBg: "bg-rose-50/70",
      };
    case "level_2_prompt_human_follow_up":
      return {
        badgeTone: "amber",
        panelBorder: "border-amber-300",
        panelBg: "bg-amber-50/60",
      };
    case "level_3_routine_support_coordination":
      return {
        badgeTone: "blue",
        panelBorder: "border-sky-200",
        panelBg: "bg-sky-50/50",
      };
    case "level_4_insufficient_information":
    default:
      return {
        badgeTone: "indigo",
        panelBorder: "border-indigo-300",
        panelBg: "bg-indigo-50/60",
      };
  }
}

export function ConcernAssessmentCard({
  assessment,
  incidentStatus,
  reviewHistory = [],
  provider,
  model,
  isSimulated,
}: ConcernAssessmentCardProps) {
  const style = getUrgencyStyle(assessment.urgency_level);
  const latestReview = reviewHistory[reviewHistory.length - 1];
  const statusMeta = getIncidentStatusMeta(incidentStatus);

  return (
    <section
      aria-label="AI Concern Assessment"
      className={`rounded-xl border ${style.panelBorder} bg-white p-5 shadow-sm`}
    >
      {/* Header distinguishing Provisional AI Recommendation */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded bg-slate-900 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-white">
              Provisional AI Recommendation
            </span>
            <span className="font-mono text-xs text-slate-500">
              {assessment.assessment_version}
            </span>
            <ProviderBadge
              provider={provider}
              model={model}
              isSimulated={isSimulated}
            />
          </div>
          <h2 className="mt-2 text-lg font-semibold text-slate-900">
            AI Concern Assessment (Non-Clinical Operational Routing)
          </h2>
          <p className="mt-0.5 text-xs text-slate-600">
            Operational support-routing classification only — never a psychiatric diagnosis,
            clinical risk score, or safety determination.
          </p>
        </div>

        <div className="flex flex-col items-end gap-1.5">
          <StatusBadge label={assessment.urgency_label} tone={style.badgeTone} />
          {assessment.escalation_required && (
            <StatusBadge
              label="Immediate Coordinator Escalation Required"
              tone="rose"
            />
          )}
        </div>
      </div>

      {/* Urgent / Level 3 safety callout */}
      {assessment.urgency_level === "level_1_immediate_human_attention" && (
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-rose-300 bg-rose-50 p-3 text-xs text-rose-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
          <div>
            <strong>Immediate Human Attention:</strong> Supplied indicators matched an
            explicit escalation rule. Do not delay coordination behind the ordinary review
            queue; engage authorized human duty personnel immediately per approved policy.
          </div>
        </div>
      )}

      {assessment.urgency_level === "level_3_routine_support_coordination" && (
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-sky-200 bg-sky-50 p-3 text-xs text-sky-900">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
          <div>
            <strong>Routine Support Coordination:</strong> Level 3 does{" "}
            <strong>not</strong> indicate that a person is safe or that human support is
            unnecessary. Routine human coordination and Reviewer verification remain
            mandatory.
          </div>
        </div>
      )}

      {/* Core 9 Assessment Dimensions */}
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className={`rounded-lg border ${style.panelBorder} ${style.panelBg} p-3.5 text-sm`}>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Concern Category
          </p>
          <p className="mt-1 font-medium text-slate-900">
            {formatLabel(assessment.concern_category)}
          </p>

          <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-600">
            Recommended Support-Routing Action
          </p>
          <p className="mt-1 text-slate-800">{assessment.recommended_routing_action}</p>
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Recommendation Rationale
          </p>
          <p className="mt-1 text-slate-800">{assessment.recommendation_rationale}</p>

          <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-600">
            Uncertainty &amp; Limitations
          </p>
          <p className="mt-1 text-xs leading-relaxed text-slate-700">
            {assessment.uncertainty_explanation}
          </p>
        </div>
      </div>

      {/* Flagged unsupported AI claims alert (if Python guardrails rejected fabricated claims) */}
      {(assessment.unsupported_claims_flagged?.length ?? 0) > 0 && (
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <strong>Unsupported AI Claims Flagged (Not Approved Procedure):</strong>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {(assessment.unsupported_claims_flagged ?? []).map((claim, idx) => (
                <li key={idx}>{claim}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Distinction: Incident-Derived Indicators vs Deterministic Rules + Missing Info/Contradictions */}
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div className="rounded-lg border border-slate-200 p-3.5 text-xs">
          <h3 className="font-semibold text-slate-900">
            Incident-Derived Indicators (
            {(assessment.incident_indicators ?? assessment.operational_indicators).length})
          </h3>
          {(assessment.incident_indicators ?? assessment.operational_indicators).length ===
          0 ? (
            <p className="mt-1.5 text-slate-500">No explicit indicators recorded.</p>
          ) : (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-700">
              {(assessment.incident_indicators ?? assessment.operational_indicators).map(
                (ind, idx) => (
                  <li key={idx}>{ind}</li>
                )
              )}
            </ul>
          )}

          {(assessment.deterministic_rule_triggers?.length ?? 0) > 0 && (
            <div className="mt-3 border-t border-slate-100 pt-3">
              <h4 className="font-semibold text-slate-900">
                Deterministic Policy Rules Applied (
                {assessment.deterministic_rule_triggers?.length ?? 0})
              </h4>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-700">
                {(assessment.deterministic_rule_triggers ?? []).map((rule, idx) => (
                  <li key={idx}>{rule}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 p-3.5 text-xs">
          <h3 className="font-semibold text-slate-900">
            Information Gaps &amp; Contradictions
          </h3>
          {assessment.information_gaps.length === 0 &&
          assessment.contradictions.length === 0 ? (
            <p className="mt-1.5 text-slate-600">
              No missing required operational fields or field contradictions detected.
            </p>
          ) : (
            <div className="mt-2 space-y-2">
              {assessment.information_gaps.length > 0 && (
                <div>
                  <p className="font-semibold text-amber-800">Missing Information:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-700">
                    {assessment.information_gaps.map((gap, idx) => (
                      <li key={idx}>{gap}</li>
                    ))}
                  </ul>
                </div>
              )}
              {assessment.contradictions.length > 0 && (
                <div>
                  <p className="font-semibold text-rose-800">Contradictions:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-rose-700">
                    {assessment.contradictions.map((c, idx) => (
                      <li key={idx}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* SOP-Derived Procedural Instructions */}
      {(assessment.sop_derived_instructions?.length ?? 0) > 0 && (
        <div className="mt-4 rounded-lg border border-teal-200 bg-teal-50/40 p-3.5 text-xs">
          <h3 className="font-semibold text-teal-950">
            SOP-Derived Operational Instructions (Published Evidence Only)
          </h3>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-800">
            {(assessment.sop_derived_instructions ?? []).map((inst, idx) => (
              <li key={idx}>{inst}</li>
            ))}
          </ul>
        </div>
      )}

      {/* SOP Citations */}
      <div className="mt-4">
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-700">
          Published SOP Citations (Version, Section &amp; Chunk)
        </h3>
        <SopReferenceList
          references={assessment.sop_citations}
          emptyMessage="No published SOP passage matched in the active FAISS index. Review limitations above; citations are never fabricated."
        />
      </div>

      {/* Distinct Human Verification Box */}
      <div className="mt-5 rounded-lg border-2 border-slate-300 bg-slate-50 p-3.5 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            {latestReview?.decision === "approve" ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            ) : (
              <ShieldAlert className="h-4 w-4 text-amber-700" />
            )}
            <span className="font-semibold uppercase tracking-wide text-slate-900">
              Human Verification Status
            </span>
          </div>
          <StatusBadge label={statusMeta.label} tone={statusMeta.tone} />
        </div>

        {latestReview ? (
          <div className="mt-2 text-slate-700">
            <p>
              <strong>Latest Reviewer Decision:</strong>{" "}
              {formatLabel(latestReview.decision)} by{" "}
              {latestReview.reviewer_email ?? latestReview.reviewer_id} on{" "}
              {formatDateTime(latestReview.decided_at)}
            </p>
            <p className="mt-1">
              <strong>Recorded Rationale:</strong> {latestReview.rationale}
            </p>
          </div>
        ) : (
          <p className="mt-2 text-slate-700">
            <strong>Pending Mandatory Human Verification:</strong> The AI Concern
            Assessment above is provisional only. Authorized human Reviewer sign-off (or
            immediate escalation coordination) is required before any institutional action is
            finalized.
          </p>
        )}
      </div>
    </section>
  );
}
