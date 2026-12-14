import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  MOCK_INCIDENT_DETAIL,
  MOCK_PROPOSED_RESPONSE,
  MOCK_SOP_VERSION,
  jsonResponse,
  renderWithSession,
} from "./testUtils";

describe("Human Review Workspace, SOP Administration, and Audit Trail", () => {
  it("enforces mandatory rationale and confirmation dialog before submitting a Reviewer decision", async () => {
    const user = userEvent.setup();
    let submittedDecision: string | null = null;

    renderWithSession("/reviews", "reviewer", (url, init) => {
      if (url.endsWith("/api/reviews/queue")) {
        return jsonResponse([
          {
            incident: MOCK_INCIDENT_DETAIL,
            proposed_response: MOCK_PROPOSED_RESPONSE,
            review_history: [],
          },
        ]);
      }
      if (url.endsWith("/decide") && init?.method === "POST") {
        const parsed = JSON.parse(String(init.body)) as { decision: string };
        submittedDecision = parsed.decision;
        return jsonResponse({
          review: {
            id: "rev-1",
            incident_id: MOCK_INCIDENT_DETAIL.id,
            proposed_response_id: MOCK_PROPOSED_RESPONSE.id,
            reviewer_id: "user-reviewer",
            reviewer_email: "reviewer@example.org",
            decision: parsed.decision,
            rationale: "Steps align cleanly with MW-001 Section 7.",
            review_notes: null,
            decided_at: "2026-12-13T10:15:00Z",
          },
          incident: { ...MOCK_INCIDENT_DETAIL, status: "approved_by_reviewer" },
        });
      }
      return jsonResponse({});
    });

    expect(
      (await screen.findAllByText(/MW-001 — Campus Distress Coordination SOP/i)).length
    ).toBeGreaterThan(0);
    expect(
      screen.getByRole("region", { name: /AI Concern Assessment/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/LEVEL 2 — PROMPT HUMAN FOLLOW-UP/i)).toBeInTheDocument();

    // Missing or under-5-char rationale triggers Zod validation error and blocks confirmation dialog
    await user.click(screen.getByRole("button", { name: /Approve Proposal/i }));
    expect(
      await screen.findByText(/Mandatory review rationale must be at least 5 characters/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/Confirm Human Review Decision/i)).not.toBeInTheDocument();

    const rationaleInput = screen.getByLabelText(/Mandatory Review Rationale/i);
    await user.type(rationaleInput, "ok");
    await user.click(screen.getByRole("button", { name: /Approve Proposal/i }));
    expect(
      await screen.findByText(/Mandatory review rationale must be at least 5 characters/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/Confirm Human Review Decision/i)).not.toBeInTheDocument();
    expect(submittedDecision).toBeNull();

    // Valid 5+ char rationale opens confirmation modal
    await user.clear(rationaleInput);
    await user.type(rationaleInput, "Steps align cleanly with MW-001 Section 7.");
    await user.click(screen.getByRole("button", { name: /Approve Proposal/i }));
    expect(
      await screen.findByText(/Confirm Human Review Decision/i)
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^Confirm Decision$/i }));
    await waitFor(() => expect(submittedDecision).toBe("approve"));
    expect(await screen.findByText(/Approved by Reviewer/i)).toBeInTheDocument();
  });

  it("renders 14-section SOP editor, immutability notice, and RAG console for Administrator", async () => {
    renderWithSession("/sops", "administrator", (url) => {
      if (url.endsWith("/api/sops/all-versions")) {
        return jsonResponse({
          scope: "all_versions",
          items: [
            {
              id: "sop-uuid-1",
              sop_code: "MW-001",
              title: "Campus Distress Coordination SOP",
              owner_department: "Wellness Operations",
              is_archived: false,
              created_at: "2026-12-01T10:00:00Z",
              updated_at: "2026-12-05T12:00:00Z",
              versions: [MOCK_SOP_VERSION],
            },
          ],
        });
      }
      if (url.endsWith("/api/sops/MW-001/versions")) {
        return jsonResponse({
          sop_id: "sop-uuid-1",
          sop_code: "MW-001",
          title: "Campus Distress Coordination SOP",
          owner_department: "Wellness Operations",
          is_archived: false,
          versions: [MOCK_SOP_VERSION],
        });
      }
      if (url.endsWith(`/api/sop-versions/${MOCK_SOP_VERSION.id}`)) {
        return jsonResponse(MOCK_SOP_VERSION);
      }
      if (url.endsWith("/api/rag/status")) {
        return jsonResponse({
          index_available: true,
          active_index_version: "idx-001",
          active_chunk_count: 14,
          published_version_count: 1,
          embedding_model: "all-MiniLM-L6-v2",
          embedding_dimension: 384,
          similarity_metric: "cosine",
          similarity_threshold: 0.25,
          storage_backend: "local_disk",
          last_job: null,
        });
      }
      if (url.includes("/api/rag/jobs")) {
        return jsonResponse([]);
      }
      if (url.endsWith("/api/rag/errors")) {
        return jsonResponse({ failed_jobs: [], failed_versions: [] });
      }
      return jsonResponse({});
    });

    expect(
      await screen.findByText(/14-Section Structured SOP Editor/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/1\. Document Control/i)).toBeInTheDocument();
    expect(screen.getByText(/14\. Approval and Authorization/i)).toBeInTheDocument();
    expect(screen.getByText(/immutable/i)).toBeInTheDocument();
    expect(
      screen.getByText(/RAG Published-Only FAISS Index Administration/i)
    ).toBeInTheDocument();
  });

  it("renders filtered audit events for Auditor", async () => {
    const user = userEvent.setup();
    renderWithSession("/audit", "auditor", (url) => {
      if (url.includes("action=sop.publish")) {
        return jsonResponse([
          {
            id: "aud-1",
            actor_id: "user-administrator",
            actor_role: "administrator",
            action: "sop.publish",
            entity_type: "sop_version",
            entity_id: "ver-uuid-1",
            summary: "Published MW-001 v1.0",
            created_at: "2026-12-05T12:00:00Z",
          },
        ]);
      }
      return jsonResponse([
        {
          id: "aud-2",
          actor_id: "user-reviewer",
          actor_role: "reviewer",
          action: "review.approve",
          entity_type: "incident",
          entity_id: "inc-uuid-1",
          summary: "Approved proposed response",
          created_at: "2026-12-13T10:15:00Z",
        },
      ]);
    });

    expect(await screen.findByText(/review\.approve/i)).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Filter by Action/i), "sop.publish");
    expect(await screen.findByText(/Published MW-001 v1\.0/i)).toBeInTheDocument();
  });

  it("allows Administrator to switch AI provider with validation feedback and error retention", async () => {
    const user = userEvent.setup();
    let activeProvider: "mock" | "groq" = "mock";
    let allowGroq = false;

    renderWithSession(
      "/settings",
      "administrator",
      (url, init) => {
        if (url.endsWith("/api/settings/provider-status")) {
          return jsonResponse({
            provider: activeProvider,
            model: activeProvider === "mock" ? "deterministic-v1" : "openai/gpt-oss-20b",
            is_simulated: activeProvider === "mock",
            groq_configured: allowGroq,
          });
        }
        if (url.endsWith("/api/settings/provider") && init?.method === "PUT") {
          const body = JSON.parse(String(init.body)) as { provider: "mock" | "groq" };
          if (body.provider === "groq" && !allowGroq) {
            return jsonResponse(
              {
                detail:
                  "Cannot switch to Groq: GROQ_API_KEY is not configured in the backend environment.",
              },
              400
            );
          }
          activeProvider = body.provider;
          return jsonResponse({
            provider: activeProvider,
            model: activeProvider === "mock" ? "deterministic-v1" : "openai/gpt-oss-20b",
            is_simulated: activeProvider === "mock",
            groq_configured: allowGroq,
          });
        }
        if (url.endsWith("/health")) {
          return jsonResponse({
            application_status: "ok",
            environment: "local",
            llm_provider: activeProvider,
            jurisdiction: "UNSPECIFIED",
            organization_type: "UNSPECIFIED",
            database: { status: "up", connected: true, error: null },
          });
        }
        if (url.endsWith("/api/settings")) {
          return jsonResponse([]);
        }
        return jsonResponse({});
      },
      { passThroughProviderStatus: true }
    );

    expect(
      await screen.findByText(/AI Provider Switcher/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Mock \(Offline Mode\)/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/Provider: Mock Simulation \(deterministic-v1\)/i)
    ).toBeInTheDocument();

    // Missing GROQ_API_KEY error retains Mock mode.
    await user.click(screen.getByRole("button", { name: /Groq \(Real LLM Mode\)/i }));
    expect(
      await screen.findByText(/GROQ_API_KEY is not configured/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/Provider: Mock Simulation \(deterministic-v1\)/i)
    ).toBeInTheDocument();

    // When key is configured, switching Mock -> Groq succeeds and updates header indicator.
    allowGroq = true;
    await user.click(screen.getByRole("button", { name: /Groq \(Real LLM Mode\)/i }));
    expect(
      await screen.findByText(/Active AI provider switched to Groq \(real LLM mode\)/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/Provider: groq \(openai\/gpt-oss-20b\)/i)
    ).toBeInTheDocument();

    // Switching Groq -> Mock back succeeds cleanly.
    await user.click(screen.getByRole("button", { name: /Mock \(Offline Mode\)/i }));
    expect(
      await screen.findByText(/Active AI provider switched to Mock \(deterministic offline mode\)/i)
    ).toBeInTheDocument();
  });

  it("displays preserved conflicting statements and step grounding badges to Human Reviewer", async () => {
    renderWithSession("/reviews", "reviewer", (url) => {
      if (url.endsWith("/api/reviews/queue")) {
        return jsonResponse([
          {
            incident: MOCK_INCIDENT_DETAIL,
            proposed_response: {
              ...MOCK_PROPOSED_RESPONSE,
              proposed_steps: [
                {
                  step_number: 1,
                  action: "Pause workflow and verify contradictory intake details per MW-007.",
                  responsible_role: "Incident Operator",
                  is_source_backed: true,
                  citation_sop_ids: ["MW-007"],
                  gap_note: null,
                },
                {
                  step_number: 2,
                  action: "Unbacked closure check pending clarification.",
                  responsible_role: "Human Reviewer",
                  is_source_backed: false,
                  citation_sop_ids: [],
                  gap_note: "No published SOP passage backs early closure.",
                },
              ],
              concern_assessment: {
                ...MOCK_PROPOSED_RESPONSE.concern_assessment!,
                urgency_level: "level_4_insufficient_information",
                urgency_label: "LEVEL 4 — INSUFFICIENT INFORMATION",
                contradictions: [
                  "Follow-up record conflicts with initial narrative — Statement 1 (narrative): 'acute distress' vs Statement 2 (follow-up context): 'denies any distress'.",
                ],
              },
            },
            review_history: [],
          },
        ]);
      }
      return jsonResponse({});
    });

    expect(
      await screen.findByText(/Unresolved Conflicting Statements Preserved for Reviewer Verification/i)
    ).toBeInTheDocument();
    expect(
      screen.getAllByText(/Statement 1 \(narrative\): 'acute distress'/i).length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/Grounded \(MW-007\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Gap \/ Unsourced/i)).toBeInTheDocument();
    expect(screen.getByText(/No published SOP passage backs early closure\./i)).toBeInTheDocument();
  });
});
