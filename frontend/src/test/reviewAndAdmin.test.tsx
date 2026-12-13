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
      await screen.findByText(/MW-001 — Campus Distress Coordination SOP/i)
    ).toBeInTheDocument();

    // Missing rationale triggers Zod validation error
    await user.click(screen.getByRole("button", { name: /Approve Proposal/i }));
    expect(
      await screen.findByText(/Mandatory review rationale must be at least 5 characters/i)
    ).toBeInTheDocument();

    // Valid rationale opens confirmation modal
    await user.type(
      screen.getByLabelText(/Mandatory Review Rationale/i),
      "Steps align cleanly with MW-001 Section 7."
    );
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
});
