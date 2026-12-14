import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../auth/AuthContext";
import { App } from "../App";
import { setStoredToken } from "../api/client";
import type { RoleName } from "../types/common";
import { STANDARD_SOP_SECTIONS } from "../types/sop";

export const ROLE_PERMISSIONS: Record<RoleName, string[]> = {
  administrator: [
    "users:manage",
    "settings:manage",
    "sop:create",
    "sop:edit",
    "sop:review",
    "sop:approve",
    "sop:publish",
    "sop:archive",
    "sop:export_pdf",
    "sop:read_published",
    "sop:read_all_versions",
    "rag:manage",
    "incident:read",
    "reports:read",
    "reports:export",
    "audit:read",
  ],
  incident_operator: [
    "sop:read_published",
    "incident:create",
    "incident:update_own",
    "incident:submit",
    "incident:run_workflow",
    "incident:read",
    "incident:finalize",
  ],
  reviewer: [
    "sop:read_published",
    "incident:read",
    "review:decide",
    "reports:read",
  ],
  auditor: [
    "sop:read_published",
    "sop:read_all_versions",
    "sop:export_pdf",
    "incident:read",
    "reports:read",
    "reports:export",
    "audit:read",
  ],
};

export function makeMePayload(role: RoleName) {
  return {
    user: {
      id: `user-${role}`,
      email: `${role}@example.org`,
      full_name: `Synthetic ${role}`,
      role,
      is_active: true,
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    },
    permissions: ROLE_PERMISSIONS[role],
  };
}

export const MOCK_PROVIDER_STATUS = {
  provider: "mock" as const,
  model: "deterministic-mock-v1",
  is_simulated: true,
  groq_configured: false,
};

export const MOCK_INCIDENT_DETAIL = {
  id: "inc-uuid-1",
  reference_code: "INC-20261213-0001",
  title: "Synthetic distress report at campus hall",
  incident_category: "distress_report",
  status: "awaiting_human_review" as const,
  created_by_id: "user-incident_operator",
  is_synthetic: true,
  created_at: "2026-12-13T10:00:00Z",
  updated_at: "2026-12-13T10:05:00Z",
  reported_at_text: "10:00 AM",
  location_context: "Synthetic North Hall",
  reporter_role: "Resident Advisor",
  synthetic_subject_alias: "Synthetic-Resident-01",
  narrative_summary: "Resident requested operational support coordination.",
  immediate_safety_concern_reported: false,
  support_requested: "Connect with duty coordinator",
  additional_context: "Synthetic test record",
  latest_workflow_run_id: "run-uuid-1",
  finalized_by_id: null,
  finalized_at: null,
  closed_at: null,
};

export const MOCK_PROPOSED_RESPONSE = {
  id: "prop-uuid-1",
  incident_id: "inc-uuid-1",
  workflow_run_id: "run-uuid-1",
  trace_id: "trc-demo-001",
  version_number: 1,
  status: "awaiting_human_review",
  summary: "Coordinate non-clinical support outreach per MW-001.",
  proposed_steps: [
    {
      step_number: 1,
      action: "Notify duty supervisor per escalation matrix.",
      responsible_role: "Incident Operator",
      is_source_backed: true,
      citation_sop_ids: ["MW-001"],
      gap_note: null,
    },
  ],
  operational_flags: [
    {
      code: "COORDINATION_STANDARD",
      label: "Standard Coordination",
      urgency_level: "routine" as const,
      triggering_facts: ["Support requested"],
      rationale: "Routine procedural coordination.",
    },
  ],
  missing_information: ["Preferred follow-up window not specified"],
  information_gaps: [],
  assumptions: ["Synthetic demonstration scenario"],
  uncertainty_notes: ["Confirm staffing availability during human review"],
  source_references: [
    {
      sop_id: "MW-001",
      sop_title: "Campus Distress Coordination SOP",
      sop_version_id: "ver-uuid-1",
      version_number: "1.0",
      section_number: "7",
      section_title: "Procedure / Workflow",
      page_number: 3,
      chunk_id: "chunk-mw-001-7",
      excerpt: "Notify the duty coordinator and document contact attempt.",
      relevance_score: 0.912,
      indexed_at: "2026-12-10T09:00:00Z",
    },
  ],
  audit_summary: { passed: true },
  concern_assessment: {
    concern_category: "distress_report",
    operational_indicators: [
      "Reported category: distress_report",
      "Explicit support request: Connect with duty coordinator",
    ],
    incident_indicators: [
      "Reported category: distress_report",
      "Explicit support request: Connect with duty coordinator",
    ],
    deterministic_rule_triggers: [
      "OP-CAT-01 — Elevated operational category coordination (incident_category=distress_report)",
    ],
    sop_derived_instructions: [
      "[MW-001 v1.0 | Sec. 7 (Procedure / Workflow) | chunk chunk-mw-001-7]: Notify the duty coordinator and document contact attempt.",
    ],
    unsupported_claims_flagged: [],
    urgency_level: "level_2_prompt_human_follow_up" as const,
    urgency_label: "LEVEL 2 — PROMPT HUMAN FOLLOW-UP",
    information_gaps: ["Preferred follow-up window not specified"],
    contradictions: [],
    recommended_routing_action:
      "Route to authorized human personnel for prompt follow-up outreach.",
    recommendation_rationale:
      "Supplied operational indicators reflect elevated support need without immediate emergency contradiction.",
    sop_citations: [
      {
        sop_id: "MW-001",
        sop_title: "Campus Distress Coordination SOP",
        sop_version_id: "ver-uuid-1",
        version_number: "1.0",
        section_number: "7",
        section_title: "Procedure / Workflow",
        page_number: 3,
        chunk_id: "chunk-mw-001-7",
        excerpt: "Notify the duty coordinator and document contact attempt.",
        relevance_score: 0.912,
        indexed_at: "2026-12-10T09:00:00Z",
      },
    ],
    uncertainty_explanation:
      "[SIMULATED MOCK OUTPUT] Provisional operational routing only; mandatory human verification required.",
    requires_human_review: true as const,
    escalation_required: false,
    assessment_version: "concern-assessment-v1",
  },
  provider: "mock" as const,
  model: "deterministic-mock-v1",
  is_simulated: true,
  requires_human_review: true,
  created_at: "2026-12-13T10:05:00Z",
};

export const MOCK_WORKFLOWS_RESPONSE = {
  incident_id: "inc-uuid-1",
  reference_code: "INC-20261213-0001",
  status: "awaiting_human_review" as const,
  workflow_runs: [
    {
      workflow_run_id: "run-uuid-1",
      trace_id: "trc-demo-001",
      status: "awaiting_human_review" as const,
      provider: "mock" as const,
      model: "deterministic-mock-v1",
      is_simulated: true,
      error_message: null,
      started_at: "2026-12-13T10:04:00Z",
      completed_at: "2026-12-13T10:05:00Z",
      executions: [
        {
          id: "ex-1",
          agent_name: "intake" as const,
          step_order: 1,
          attempt_number: 1,
          status: "completed" as const,
          provider: "mock" as const,
          model: "deterministic-mock-v1",
          is_simulated: true,
          started_at: "2026-12-13T10:04:01Z",
          completed_at: "2026-12-13T10:04:05Z",
          output: { completeness: "sufficient" },
        },
        {
          id: "ex-2",
          agent_name: "triage" as const,
          step_order: 2,
          attempt_number: 1,
          status: "completed" as const,
          provider: "mock" as const,
          model: "deterministic-mock-v1",
          is_simulated: true,
          started_at: "2026-12-13T10:04:06Z",
          completed_at: "2026-12-13T10:04:10Z",
          output: { rubric: "rubric-v1" },
        },
        {
          id: "ex-3",
          agent_name: "sop_retrieval" as const,
          step_order: 3,
          attempt_number: 1,
          status: "completed" as const,
          provider: "mock" as const,
          model: "deterministic-mock-v1",
          is_simulated: true,
          started_at: "2026-12-13T10:04:11Z",
          completed_at: "2026-12-13T10:04:15Z",
          output: { matched_chunks: 1 },
        },
        {
          id: "ex-4",
          agent_name: "response_planning" as const,
          step_order: 4,
          attempt_number: 1,
          status: "completed" as const,
          provider: "mock" as const,
          model: "deterministic-mock-v1",
          is_simulated: true,
          started_at: "2026-12-13T10:04:16Z",
          completed_at: "2026-12-13T10:04:20Z",
          output: { requires_human_review: true },
        },
        {
          id: "ex-5",
          agent_name: "audit" as const,
          step_order: 5,
          attempt_number: 1,
          status: "completed" as const,
          provider: "mock" as const,
          model: "deterministic-mock-v1",
          is_simulated: true,
          started_at: "2026-12-13T10:04:21Z",
          completed_at: "2026-12-13T10:05:00Z",
          output: { approved_for_human_review: true },
        },
      ],
    },
  ],
  proposed_responses: [MOCK_PROPOSED_RESPONSE],
};

export const MOCK_SOP_VERSION = {
  id: "ver-uuid-1",
  sop_id: "sop-uuid-1",
  sop_code: "MW-001",
  title: "Campus Distress Coordination SOP",
  owner_department: "Wellness Operations",
  version_number: "1.0",
  status: "published" as const,
  effective_date: "2026-12-01",
  review_date: "2027-06-01",
  change_summary: "Initial controlled release",
  sections: STANDARD_SOP_SECTIONS.map((title, idx) => ({
    section_number: idx + 1,
    title,
    content: `Controlled guidance for ${title}.`,
  })),
  references: [
    {
      id: "ref-uuid-1",
      sop_version_id: "ver-uuid-1",
      title: "Institutional Duty Guide",
      publisher: "Wellness Ops",
      publication_date: "2026",
      url: null,
      exact_location: "Section 3.2",
    },
  ],
  approvals: [
    {
      id: "app-uuid-1",
      sop_version_id: "ver-uuid-1",
      actor_id: "user-administrator",
      actor_email: "administrator@example.org",
      from_status: "approved" as const,
      to_status: "published" as const,
      decision: "publish",
      comment: "Published for operational workflows",
      decided_at: "2026-12-05T12:00:00Z",
    },
  ],
  rag_index_status: "indexed",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-05T12:00:00Z",
  published_at: "2026-12-05T12:00:00Z",
  archived_at: null,
};

export function jsonResponse(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export type FetchRouter = (url: string, init?: RequestInit) => Response | Promise<Response>;

export function renderWithSession(
  initialPath: string,
  role: RoleName | null,
  handler: FetchRouter,
  options?: { passThroughProviderStatus?: boolean }
) {
  if (role) {
    setStoredToken(`fake-jwt-${role}`);
  }

  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      if (role && url.endsWith("/api/auth/me")) {
        return jsonResponse(makeMePayload(role));
      }
      if (!options?.passThroughProviderStatus && url.endsWith("/api/settings/provider-status")) {
        return jsonResponse(MOCK_PROVIDER_STATUS);
      }
      return handler(url, init);
    })
  );

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}
