export type RoleName = "administrator" | "incident_operator" | "reviewer" | "auditor";

export type ProviderMode = "mock" | "groq";

export type AgentName =
  | "intake"
  | "triage"
  | "sop_retrieval"
  | "response_planning"
  | "audit";

export type AgentExecutionStatus =
  | "pending"
  | "running"
  | "completed"
  | "needs_input"
  | "failed";

export type IncidentStatus =
  | "draft"
  | "submitted"
  | "processing"
  | "needs_information"
  | "awaiting_human_review"
  | "revision_requested"
  | "approved_by_reviewer"
  | "rejected_by_reviewer"
  | "finalized"
  | "closed"
  | "processing_failed";

export type SOPStatus = "draft" | "review" | "approved" | "published" | "archived";

export type ReviewDecision = "approve" | "reject" | "request_revision";

export interface SourceReference {
  sop_id: string;
  sop_title: string;
  sop_version_id?: string | null;
  version_number: string;
  section_number?: string | null;
  section_title: string;
  page_number?: number | null;
  chunk_id?: string | null;
  excerpt?: string | null;
  relevance_score?: number | null;
  indexed_at?: string | null;
}
