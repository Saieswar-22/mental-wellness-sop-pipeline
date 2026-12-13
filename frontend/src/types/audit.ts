import type { ProviderMode, RoleName } from "./common";

export interface AuditEvent {
  id: string;
  actor_id?: string | null;
  actor_role?: RoleName | null;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  before_state?: Record<string, unknown> | null;
  after_state?: Record<string, unknown> | null;
  trace_id?: string | null;
  provider?: ProviderMode | null;
  model?: string | null;
  created_at: string;
}

export interface ReportsSummary {
  total_users: number;
  total_audit_events: number;
  total_incidents: number;
  awaiting_human_review_count: number;
  total_human_reviews: number;
  published_sop_versions: number;
  incidents_by_status: Record<string, number>;
}
