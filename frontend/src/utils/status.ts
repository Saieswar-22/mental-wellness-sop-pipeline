import type { AgentExecutionStatus, IncidentStatus, SOPStatus } from "../types/common";

export type BadgeTone = "slate" | "blue" | "amber" | "emerald" | "rose" | "indigo";

export function getIncidentStatusMeta(status: IncidentStatus): {
  label: string;
  tone: BadgeTone;
} {
  switch (status) {
    case "draft":
      return { label: "Draft", tone: "slate" };
    case "submitted":
      return { label: "Submitted", tone: "blue" };
    case "processing":
      return { label: "Processing", tone: "indigo" };
    case "needs_information":
      return { label: "Needs Information", tone: "amber" };
    case "awaiting_human_review":
      return { label: "Awaiting Human Review", tone: "amber" };
    case "revision_requested":
      return { label: "Revision Requested", tone: "amber" };
    case "approved_by_reviewer":
      return { label: "Approved by Reviewer", tone: "emerald" };
    case "rejected_by_reviewer":
      return { label: "Rejected by Reviewer", tone: "rose" };
    case "finalized":
      return { label: "Finalized", tone: "emerald" };
    case "closed":
      return { label: "Closed", tone: "slate" };
    case "processing_failed":
      return { label: "Processing Failed", tone: "rose" };
    default:
      return { label: status, tone: "slate" };
  }
}

export function getSopStatusMeta(status: SOPStatus): {
  label: string;
  tone: BadgeTone;
} {
  switch (status) {
    case "draft":
      return { label: "Draft", tone: "slate" };
    case "review":
      return { label: "In Review", tone: "amber" };
    case "approved":
      return { label: "Approved", tone: "blue" };
    case "published":
      return { label: "Published", tone: "emerald" };
    case "archived":
      return { label: "Archived", tone: "slate" };
    default:
      return { label: status, tone: "slate" };
  }
}

export function getAgentStatusMeta(status: AgentExecutionStatus): {
  label: string;
  tone: BadgeTone;
} {
  switch (status) {
    case "completed":
      return { label: "Completed", tone: "emerald" };
    case "needs_input":
      return { label: "Needs Input", tone: "amber" };
    case "running":
      return { label: "Running", tone: "indigo" };
    case "failed":
      return { label: "Failed", tone: "rose" };
    default:
      return { label: "Pending", tone: "slate" };
  }
}
