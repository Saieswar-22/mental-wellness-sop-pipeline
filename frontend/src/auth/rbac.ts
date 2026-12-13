import type { RoleName } from "../types/common";

export const ROLE_LABELS: Record<RoleName, string> = {
  administrator: "Administrator",
  incident_operator: "Incident Operator",
  reviewer: "Reviewer",
  auditor: "Auditor",
};

export const ROLE_DESCRIPTIONS: Record<RoleName, string> = {
  administrator:
    "Manages SOP lifecycle, RAG indexing, system settings, and user accounts. Cannot make Reviewer approval decisions.",
  incident_operator:
    "Registers synthetic incidents, saves drafts, submits workflows, and executes authorized finalization. Cannot approve proposals or manage SOPs.",
  reviewer:
    "Inspects proposals in the Human Review Queue and issues Approve, Reject, or Request Revision decisions with mandatory rationale. Cannot manage SOPs.",
  auditor:
    "Read-only oversight of incidents, published & historical SOPs, reports, and immutable audit trails.",
};

export function hasPermission(permissions: string[], permission: string): boolean {
  return permissions.includes(permission);
}

export function hasAnyPermission(permissions: string[], required: string[]): boolean {
  return required.some((perm) => permissions.includes(perm));
}

export function isReviewer(role?: RoleName): boolean {
  return role === "reviewer";
}

export function isAdministrator(role?: RoleName): boolean {
  return role === "administrator";
}

export function isAuditor(role?: RoleName): boolean {
  return role === "auditor";
}

export function isIncidentOperator(role?: RoleName): boolean {
  return role === "incident_operator";
}
