import { z } from "zod";

export const INCIDENT_CATEGORIES = [
  { value: "distress_report", label: "Distress Report" },
  { value: "referral_request", label: "Referral Request" },
  { value: "welfare_check_coordination", label: "Welfare Check Coordination" },
  { value: "follow_up_coordination", label: "Follow-Up Coordination" },
  { value: "staff_escalation", label: "Staff Escalation" },
] as const;

export const REPORTER_ROLES = [
  "Incident Operator",
  "Resident Advisor",
  "Program Coordinator",
  "Campus Safety Liaison",
  "Support Intake Staff",
] as const;

export const incidentStep1Schema = z.object({
  title: z
    .string()
    .trim()
    .min(3, "Incident title must be at least 3 characters.")
    .max(200, "Incident title must be 200 characters or fewer."),
  incident_category: z
    .string()
    .trim()
    .min(2, "Select an operational category.")
    .max(100),
  reporter_role: z
    .string()
    .trim()
    .min(2, "Specify the reporter operational role.")
    .max(100),
  synthetic_subject_alias: z
    .string()
    .trim()
    .min(2, "Provide a fictional/synthetic subject alias (e.g., Synthetic-Student-A).")
    .max(100),
  narrative_summary: z
    .string()
    .trim()
    .min(10, "Narrative summary must be at least 10 characters.")
    .max(5000, "Narrative summary must be 5,000 characters or fewer."),
  is_synthetic: z.boolean().refine((v) => v === true, {
    message: "Only synthetic demonstration records are permitted in this environment.",
  }),
});

export const incidentStep2Schema = z.object({
  reported_at_text: z.string().max(100, "Maximum 100 characters.").optional().default(""),
  location_context: z.string().max(200, "Maximum 200 characters.").optional().default(""),
  immediate_safety_concern_reported: z.enum(["unknown", "yes", "no"]).default("unknown"),
  support_requested: z.string().max(500, "Maximum 500 characters.").optional().default(""),
  additional_context: z.string().max(3000, "Maximum 3,000 characters.").optional().default(""),
});

export const incidentWizardSchema = incidentStep1Schema.merge(incidentStep2Schema);

export type IncidentWizardValues = z.infer<typeof incidentWizardSchema>;

export function toIncidentCreatePayload(values: IncidentWizardValues) {
  let concern: boolean | null = null;
  if (values.immediate_safety_concern_reported === "yes") concern = true;
  if (values.immediate_safety_concern_reported === "no") concern = false;

  return {
    title: values.title.trim(),
    incident_category: values.incident_category.trim(),
    reporter_role: values.reporter_role.trim(),
    synthetic_subject_alias: values.synthetic_subject_alias.trim(),
    narrative_summary: values.narrative_summary.trim(),
    reported_at_text: values.reported_at_text?.trim() || null,
    location_context: values.location_context?.trim() || null,
    immediate_safety_concern_reported: concern,
    support_requested: values.support_requested?.trim() || null,
    additional_context: values.additional_context?.trim() || null,
    is_synthetic: true,
  };
}
