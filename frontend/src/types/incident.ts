import type {
  AgentExecutionStatus,
  AgentName,
  IncidentStatus,
  ProviderMode,
  SourceReference,
} from "./common";

export type ConcernUrgencyLevel =
  | "level_1_immediate_human_attention"
  | "level_2_prompt_human_follow_up"
  | "level_3_routine_support_coordination"
  | "level_4_insufficient_information";

export interface ConcernAssessment {
  concern_category: string;
  operational_indicators: string[];
  incident_indicators?: string[];
  deterministic_rule_triggers?: string[];
  sop_derived_instructions?: string[];
  unsupported_claims_flagged?: string[];
  urgency_level: ConcernUrgencyLevel;
  urgency_label: string;
  information_gaps: string[];
  contradictions: string[];
  recommended_routing_action: string;
  recommendation_rationale: string;
  sop_citations: SourceReference[];
  uncertainty_explanation: string;
  requires_human_review: boolean;
  escalation_required: boolean;
  assessment_version: string;
}

export interface OperationalFlag {
  code: string;
  label: string;
  urgency_level: "routine" | "elevated" | "immediate_coordination";
  triggering_facts: string[];
  rationale: string;
}

export interface ProceduralStep {
  step_number: number;
  action: string;
  responsible_role: string;
  is_source_backed: boolean;
  citation_sop_ids: string[];
  gap_note?: string | null;
}

export interface IncidentCreatePayload {
  title: string;
  incident_category: string;
  reported_at_text?: string | null;
  location_context?: string | null;
  reporter_role: string;
  synthetic_subject_alias: string;
  narrative_summary: string;
  immediate_safety_concern_reported?: boolean | null;
  support_requested?: string | null;
  additional_context?: string | null;
  is_synthetic: boolean;
}

export interface IncidentUpdatePayload {
  title?: string | null;
  incident_category?: string | null;
  reported_at_text?: string | null;
  location_context?: string | null;
  narrative_summary?: string | null;
  immediate_safety_concern_reported?: boolean | null;
  support_requested?: string | null;
  additional_context?: string | null;
}

export interface IncidentSummary {
  id: string;
  reference_code: string;
  title: string;
  incident_category: string;
  status: IncidentStatus;
  created_by_id: string;
  is_synthetic: boolean;
  urgency_level?: ConcernUrgencyLevel | null;
  escalation_required?: boolean | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentDetail extends IncidentSummary {
  reported_at_text?: string | null;
  location_context?: string | null;
  reporter_role: string;
  synthetic_subject_alias: string;
  narrative_summary: string;
  immediate_safety_concern_reported?: boolean | null;
  support_requested?: string | null;
  additional_context?: string | null;
  latest_workflow_run_id?: string | null;
  finalized_by_id?: string | null;
  finalized_at?: string | null;
  closed_at?: string | null;
}

export interface ProposedResponseDetail {
  id: string;
  incident_id: string;
  workflow_run_id: string;
  trace_id: string;
  version_number: number;
  status: string;
  summary: string;
  proposed_steps: ProceduralStep[];
  operational_flags: OperationalFlag[];
  missing_information: string[];
  information_gaps: string[];
  assumptions: string[];
  uncertainty_notes: string[];
  source_references: SourceReference[];
  audit_summary: Record<string, unknown>;
  concern_assessment?: ConcernAssessment | null;
  provider: ProviderMode;
  model: string;
  is_simulated: boolean;
  requires_human_review: boolean;
  created_at: string;
}

export interface AgentExecutionSummary {
  id?: string | null;
  workflow_run_id?: string | null;
  trace_id: string;
  agent_name: AgentName;
  step_order: number;
  attempt_number: number;
  status: AgentExecutionStatus;
  provider: ProviderMode;
  model: string;
  is_simulated: boolean;
  error_type?: string | null;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface PipelineRunResult {
  workflow_run_id?: string | null;
  trace_id: string;
  incident_ref: string;
  final_status: IncidentStatus;
  provider: ProviderMode;
  model: string;
  is_simulated: boolean;
  executions: AgentExecutionSummary[];
  intake_output?: Record<string, unknown> | null;
  triage_output?: Record<string, unknown> | null;
  retrieval_output?: Record<string, unknown> | null;
  response_planning_output?: Record<string, unknown> | null;
  audit_output?: Record<string, unknown> | null;
  error_message?: string | null;
  metadata?: Record<string, unknown>;
}

export interface IncidentWorkflowRunItem {
  workflow_run_id: string;
  trace_id: string;
  status: IncidentStatus;
  provider: ProviderMode;
  model: string;
  is_simulated: boolean;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
  executions: Array<{
    id: string;
    agent_name: AgentName;
    step_order: number;
    attempt_number: number;
    status: AgentExecutionStatus;
    provider: ProviderMode;
    model: string;
    is_simulated: boolean;
    error_type?: string | null;
    error_message?: string | null;
    started_at: string;
    completed_at?: string | null;
    output?: Record<string, unknown> | null;
  }>;
}

export interface IncidentWorkflowsResponse {
  incident_id: string;
  reference_code: string;
  status: IncidentStatus;
  workflow_runs: IncidentWorkflowRunItem[];
  proposed_responses: ProposedResponseDetail[];
}

export interface ActivityTimelineEntry {
  timestamp: string;
  source: string;
  event_type: string;
  actor_id?: string | null;
  actor_role?: string | null;
  summary: string;
  details: Record<string, unknown>;
}

export interface SubmitIncidentResult {
  incident: IncidentDetail;
  workflow_result: PipelineRunResult;
  proposed_response?: ProposedResponseDetail | null;
}
