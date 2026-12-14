import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  MOCK_INCIDENT_DETAIL,
  MOCK_PROPOSED_RESPONSE,
  MOCK_WORKFLOWS_RESPONSE,
  jsonResponse,
  renderWithSession,
} from "./testUtils";

describe("Incident Wizard, 7-Tab Detail View, and Agent Executions", () => {
  it("validates 4-step Incident Creation Wizard and submits a synthetic incident", async () => {
    const user = userEvent.setup();
    let createdCount = 0;

    renderWithSession("/incidents/new", "incident_operator", (url, init) => {
      if (url.endsWith("/api/incidents") && init?.method === "POST") {
        createdCount += 1;
        return jsonResponse({ ...MOCK_INCIDENT_DETAIL, status: "draft" }, 201);
      }
      if (url.endsWith("/submit")) {
        return jsonResponse({
          incident: MOCK_INCIDENT_DETAIL,
          workflow_result: {
            trace_id: "trc-demo-001",
            incident_ref: MOCK_INCIDENT_DETAIL.reference_code,
            final_status: "awaiting_human_review",
            provider: "mock",
            model: "deterministic-mock-v1",
            is_simulated: true,
            executions: [],
          },
          proposed_response: MOCK_PROPOSED_RESPONSE,
        });
      }
      if (url.endsWith(`/api/incidents/${MOCK_INCIDENT_DETAIL.reference_code}`)) {
        return jsonResponse(MOCK_INCIDENT_DETAIL);
      }
      if (url.endsWith("/workflows")) {
        return jsonResponse(MOCK_WORKFLOWS_RESPONSE);
      }
      if (url.endsWith("/timeline")) {
        return jsonResponse([
          {
            timestamp: "2026-12-13T10:00:00Z",
            source: "audit",
            event_type: "incident.create",
            actor_role: "incident_operator",
            summary: "Incident created cleanly.",
            details: {},
          },
        ]);
      }
      if (url.endsWith("/history")) {
        return jsonResponse([]);
      }
      return jsonResponse({});
    });

    // Validation blocks blank Step 1 progression
    await user.click(await screen.findByRole("button", { name: /^Next$/i }));
    expect(
      await screen.findByText(/Incident title must be at least 3 characters/i)
    ).toBeInTheDocument();

    // Fill valid Step 1 data
    await user.selectOptions(screen.getByLabelText(/Category \*/i), "referral_request");
    await user.type(
      screen.getByLabelText(/Incident Title/i),
      "Synthetic distress report at campus hall"
    );
    await user.type(
      screen.getByLabelText(/Synthetic Subject Alias/i),
      "Synthetic-Resident-01"
    );
    await user.type(
      screen.getByLabelText(/Operational Narrative Summary/i),
      "Routine support inquiry. No immediate escalation indicator was reported."
    );
    await user.click(screen.getByRole("button", { name: /^Next$/i }));

    // Step 2: selecting 'yes' triggers Step 3 mismatch warning against non-escalation narrative
    expect(await screen.findByText(/Step 2: Additional Context/i)).toBeInTheDocument();
    await user.selectOptions(
      screen.getByLabelText(/Immediate Safety Concern Reported/i),
      "yes"
    );
    await user.click(screen.getByRole("button", { name: /^Next$/i }));

    // Step 3 shows mismatch warning + explicit missing field note & Save Draft
    expect(
      await screen.findByText(/Potential Safety Flag & Narrative\/Category Mismatch/i)
    ).toBeInTheDocument();
    expect(await screen.findByText(/Explicit Missing Context Fields/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Save Draft$/i }));
    await waitFor(() => expect(createdCount).toBe(1));

    // Step 4 submit
    await user.click(screen.getByRole("button", { name: /^Next$/i }));
    await user.click(
      await screen.findByRole("button", { name: /Submit Incident for Processing/i })
    );

    expect(
      await screen.findByRole("heading", { name: MOCK_INCIDENT_DETAIL.title })
    ).toBeInTheDocument();
  });

  it("renders all 7 tabs of Incident Detail including SOP references, proposal boundary, and timeline", async () => {
    const user = userEvent.setup();

    renderWithSession(
      `/incidents/${MOCK_INCIDENT_DETAIL.reference_code}`,
      "incident_operator",
      (url) => {
        if (url.endsWith(`/api/incidents/${MOCK_INCIDENT_DETAIL.reference_code}`)) {
          return jsonResponse(MOCK_INCIDENT_DETAIL);
        }
        if (url.endsWith("/workflows")) {
          return jsonResponse(MOCK_WORKFLOWS_RESPONSE);
        }
        if (url.endsWith("/timeline")) {
          return jsonResponse([
            {
              timestamp: "2026-12-13T10:05:00Z",
              source: "audit",
              event_type: "workflow.complete",
              actor_role: "incident_operator",
              summary: "Routed to human review gate",
              details: {},
            },
          ]);
        }
        if (url.endsWith("/history")) {
          return jsonResponse([]);
        }
        return jsonResponse({});
      }
    );

    expect(
      await screen.findByText(/Operational Incident Overview/i)
    ).toBeInTheDocument();

    // Tab 1 Overview includes AI Concern Assessment section & Human Verification distinction
    expect(
      await screen.findByRole("region", { name: /AI Concern Assessment/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/LEVEL 2 — PROMPT HUMAN FOLLOW-UP/i)).toBeInTheDocument();
    expect(screen.getByText(/Provisional AI Recommendation/i)).toBeInTheDocument();
    expect(screen.getByText(/Incident-Derived Indicators/i)).toBeInTheDocument();
    expect(screen.getByText(/Deterministic Policy Rules Applied/i)).toBeInTheDocument();
    expect(screen.getByText(/SOP-Derived Operational Instructions/i)).toBeInTheDocument();
    expect(screen.getAllByText(/chunk-mw-001-7/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Human Verification Status/i)).toBeInTheDocument();

    // Tab 2: AI Processing
    await user.click(screen.getByRole("tab", { name: /AI Processing/i }));
    expect(await screen.findByText(/Intake Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Audit Agent/i)).toBeInTheDocument();

    // Tab 3: SOP References
    await user.click(screen.getByRole("tab", { name: /SOP References/i }));
    expect(
      await screen.findByText(/MW-001 — Campus Distress Coordination SOP/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Version 1\.0/i)).toBeInTheDocument();

    // Tab 4: Proposed Response
    await user.click(screen.getByRole("tab", { name: /Proposed Response/i }));
    expect(
      await screen.findByText(/AI-Generated Proposal — Mandatory Human Review Required/i)
    ).toBeInTheDocument();

    // Tab 5: Human Review
    await user.click(screen.getByRole("tab", { name: /Human Review/i }));
    expect(
      await screen.findByText(/Human review decisions are strictly restricted/i)
    ).toBeInTheDocument();

    // Tab 6: Activity Timeline
    await user.click(screen.getByRole("tab", { name: /Activity Timeline/i }));
    expect(
      await screen.findByText(/Routed to human review gate/i)
    ).toBeInTheDocument();

    // Tab 7: Reports
    await user.click(screen.getByRole("tab", { name: /^Reports$/i }));
    expect(
      await screen.findByText(/Incident Procedural Report Summary/i)
    ).toBeInTheDocument();
  });

  it("renders all five specialized agents in Agent Execution View", async () => {
    renderWithSession(
      `/agents?incident=${MOCK_INCIDENT_DETAIL.reference_code}`,
      "auditor",
      (url) => {
        if (url.includes("/api/incidents?")) {
          return jsonResponse({ items: [MOCK_INCIDENT_DETAIL], total: 1 });
        }
        if (url.endsWith("/workflows")) {
          return jsonResponse(MOCK_WORKFLOWS_RESPONSE);
        }
        return jsonResponse({});
      }
    );

    expect(await screen.findByText(/Intake Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Triage Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/SOP Retrieval Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Response Planning Agent/i)).toBeInTheDocument();
    expect(screen.getByText(/Audit Agent/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Simulated Mock Output/i).length).toBeGreaterThan(0);
  });

  it("displays the latest workflow run and proposal version instead of stale first entries", async () => {
    const staleProposal = {
      ...MOCK_WORKFLOWS_RESPONSE.proposed_responses[0],
      id: "prop-stale-v1",
      version_number: 1,
      status: "needs_information",
      concern_assessment: {
        ...MOCK_WORKFLOWS_RESPONSE.proposed_responses[0].concern_assessment!,
        urgency_level: "level_4_insufficient_information" as const,
        urgency_label: "LEVEL 4 — INSUFFICIENT INFORMATION",
      },
    };
    const latestProposal = {
      ...MOCK_WORKFLOWS_RESPONSE.proposed_responses[0],
      id: "prop-latest-v2",
      version_number: 2,
      provider: "groq" as const,
      model: "openai/gpt-oss-20b",
      is_simulated: false,
      concern_assessment: {
        ...MOCK_WORKFLOWS_RESPONSE.proposed_responses[0].concern_assessment!,
        urgency_level: "level_1_immediate_human_attention" as const,
        urgency_label: "LEVEL 1 — IMMEDIATE HUMAN ATTENTION",
        escalation_required: true,
      },
    };
    const latestRun = {
      ...MOCK_WORKFLOWS_RESPONSE.workflow_runs[0],
      workflow_run_id: "run-latest-2",
      trace_id: "trace-latest-2",
      provider: "groq" as const,
      model: "openai/gpt-oss-20b",
      is_simulated: false,
      executions: MOCK_WORKFLOWS_RESPONSE.workflow_runs[0].executions.map((ex) => ({
        ...ex,
        id: `${ex.id}-v2`,
        provider: "groq" as const,
        model: "openai/gpt-oss-20b",
        is_simulated: false,
      })),
    };

    renderWithSession(
      `/incidents/${MOCK_INCIDENT_DETAIL.reference_code}`,
      "incident_operator",
      (url) => {
        if (url.endsWith(`/api/incidents/${MOCK_INCIDENT_DETAIL.reference_code}`)) {
          return jsonResponse(MOCK_INCIDENT_DETAIL);
        }
        if (url.endsWith("/workflows")) {
          return jsonResponse({
            ...MOCK_WORKFLOWS_RESPONSE,
            workflow_runs: [MOCK_WORKFLOWS_RESPONSE.workflow_runs[0], latestRun],
            proposed_responses: [staleProposal, latestProposal],
          });
        }
        if (url.endsWith("/timeline")) {
          return jsonResponse([]);
        }
        if (url.endsWith("/history")) {
          return jsonResponse([]);
        }
        return jsonResponse({});
      }
    );

    expect(
      await screen.findByText(/LEVEL 1 — IMMEDIATE HUMAN ATTENTION/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/LEVEL 4 — INSUFFICIENT INFORMATION/i)).not.toBeInTheDocument();
    expect(screen.getAllByText(/openai\/gpt-oss-20b/i).length).toBeGreaterThan(0);
  });
});
