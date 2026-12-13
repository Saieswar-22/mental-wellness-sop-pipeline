import type { SOPStatus } from "./common";

export const STANDARD_SOP_SECTIONS: readonly string[] = [
  "Document Control",
  "Purpose",
  "Scope",
  "Definitions and Abbreviations",
  "Roles and Responsibilities",
  "Preconditions and Required Resources",
  "Procedure / Workflow",
  "Decision Points and Escalation",
  "Documentation and Records",
  "Exceptions and Special Cases",
  "References",
  "Related Documents",
  "Revision History",
  "Approval and Authorization",
];

export interface SOPSectionData {
  section_number: number;
  title: string;
  content: string;
}

export interface SOPReferenceCreatePayload {
  title: string;
  publisher: string;
  publication_date?: string | null;
  url?: string | null;
  exact_location: string;
}

export interface SOPReferenceItem extends SOPReferenceCreatePayload {
  id: string;
  sop_version_id: string;
}

export interface SOPApprovalItem {
  id: string;
  sop_version_id: string;
  actor_id?: string | null;
  actor_email?: string | null;
  from_status: SOPStatus;
  to_status: SOPStatus;
  decision: string;
  comment: string;
  decided_at: string;
}

export interface SOPVersionSummary {
  id: string;
  sop_id: string;
  sop_code: string;
  title: string;
  owner_department: string;
  version_number: string;
  status: SOPStatus;
  effective_date?: string | null;
  review_date?: string | null;
  change_summary?: string | null;
  rag_index_status: string;
  created_at: string;
  updated_at: string;
  published_at?: string | null;
  archived_at?: string | null;
}

export interface SOPVersionDetail {
  id: string;
  sop_id: string;
  sop_code: string;
  title: string;
  owner_department: string;
  version_number: string;
  status: SOPStatus;
  effective_date?: string | null;
  review_date?: string | null;
  change_summary?: string | null;
  sections: SOPSectionData[];
  references: SOPReferenceItem[];
  approvals: SOPApprovalItem[];
  rag_index_status: string;
  created_at: string;
  updated_at?: string | null;
  published_at?: string | null;
  archived_at?: string | null;
}

export interface SOPSummary {
  id: string;
  sop_code: string;
  title: string;
  owner_department: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  versions: SOPVersionSummary[];
}

export interface SOPCreatePayload {
  sop_code: string;
  title: string;
  owner_department: string;
}

export interface SOPVersionCreatePayload {
  version_number: string;
  effective_date?: string | null;
  review_date?: string | null;
  sections?: SOPSectionData[];
  references?: SOPReferenceCreatePayload[];
  change_summary?: string | null;
}
