import { expect, test } from "@playwright/test";
import {
  BACKEND_URL,
  USERS,
  apiLoginDirect,
  attachSecurityConsoleWatcher,
  loginViaUI,
  logoutViaUI,
} from "./helpers";

test.describe("Phase 8 — Incident Lifecycle, Missing Info Recovery, Human Review Gate, Reports & Accessibility", () => {
  test("C & E. Complete incident lifecycle: Draft -> Edit -> Submit -> 5 Agents & RAG citations -> Human Review Approve -> Finalize + Gate Security", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    // Operator creates draft via 4-step wizard
    await loginViaUI(page, USERS.operator.email);
    await page.getByRole("link", { name: /^New Incident$/i }).first().click();

    await page
      .locator("#wiz-title")
      .fill("Synthetic campus distress coordination case");
    await page.locator("#wiz-alias").fill("Synthetic-Student-Alpha");
    await page
      .locator("#wiz-narrative")
      .fill(
        "Resident contacted desk requesting procedural distress coordination and duty supervisor outreach."
      );
    await page.getByRole("button", { name: /^Next$/i }).click();

    await page.locator("#wiz-reported-at").fill("14:15 local campus time");
    await page.locator("#wiz-location").fill("Synthetic East Hall");
    await page.locator("#wiz-concern").selectOption("no");
    await page
      .locator("#wiz-support")
      .fill("Duty supervisor procedural consultation and warm referral");
    await page.getByRole("button", { name: /^Next$/i }).click();

    // Save draft on Step 3
    await page.getByRole("button", { name: /^Save Draft$/i }).click();
    await expect(page.getByText(/Draft saved cleanly as INC-/i)).toBeVisible();
    const draftBannerText = await page.getByRole("status").last().textContent();
    const match = draftBannerText?.match(/INC-[A-Z0-9-]+/);
    expect(match).toBeTruthy();
    const incidentRef = match![0];

    // Open saved draft incident detail and edit permitted draft context
    await page.goto(`/incidents/${incidentRef}`);
    await page.getByRole("button", { name: /^Edit Details$/i }).click();
    await page
      .locator("#edit-context")
      .fill("Clarified synthetic duty desk availability for afternoon shift.");
    await page.getByRole("button", { name: /^Save Changes$/i }).click();
    await expect(page.getByText(/Incident details updated/i)).toBeVisible();

    // Submit incident for 5-agent processing
    await page.getByRole("button", { name: /^Submit Incident$/i }).click();
    await expect(page.getByText(/Awaiting Human Review/i).first()).toBeVisible();
    await expect(
      page.getByRole("region", { name: /AI Concern Assessment/i })
    ).toBeVisible();
    await expect(page.getByText(/LEVEL 2 — PROMPT HUMAN FOLLOW-UP/i)).toBeVisible();

    // Inspect all 7 tabs including 5 agents and real RAG citations from MW-001 v1.0
    await page.getByRole("tab", { name: /AI Processing/i }).click();
    await expect(page.getByText(/Intake Agent/i)).toBeVisible();
    await expect(page.getByText(/Triage Agent/i)).toBeVisible();
    await expect(page.getByText(/Sop Retrieval Agent/i)).toBeVisible();
    await expect(page.getByText(/Response Planning Agent/i)).toBeVisible();
    await expect(page.getByText(/Audit Agent/i)).toBeVisible();

    await page.getByRole("tab", { name: /SOP References/i }).click();
    await expect(
      page.getByText(/MW-001 — Campus Distress Coordination Protocol/i).first()
    ).toBeVisible();
    await expect(page.getByText(/Version 1\.0/i).first()).toBeVisible();

    await page.getByRole("tab", { name: /Proposed Response/i }).click();
    await expect(
      page.getByText(/AI-Generated Proposal — Mandatory Human Review Required/i)
    ).toBeVisible();

    await page.getByRole("tab", { name: /Human Review/i }).click();
    await page.getByRole("tab", { name: /Activity Timeline/i }).click();
    await expect(page.getByText(/Created incident/i).first()).toBeVisible();

    await page.getByRole("tab", { name: /^Reports$/i }).click();
    await expect(page.getByText(/Workflow Runs/i)).toBeVisible();

    // Visit Agent Executions dedicated view
    await page.goto(`/agents?incident=${incidentRef}`);
    await expect(page.getByText(/Response Planning Agent/i)).toBeVisible();
    await expect(page.getByText(/Simulated Mock Output/i).first()).toBeVisible();

    // Security Gate checks: operator CANNOT finalize before review, CANNOT review own proposal
    const opToken = await apiLoginDirect(page, USERS.operator.email);
    const prematureFinalize = await page.request.post(
      `${BACKEND_URL}/api/incidents/${incidentRef}/finalize`,
      { headers: { Authorization: `Bearer ${opToken}` } }
    );
    expect(prematureFinalize.status()).toBe(403);

    const selfReview = await page.request.post(
      `${BACKEND_URL}/api/reviews/${incidentRef}/decide`,
      {
        headers: { Authorization: `Bearer ${opToken}` },
        data: { decision: "approve", rationale: "Self-approval must fail" },
      }
    );
    expect(selfReview.status()).toBe(403);
    await logoutViaUI(page);

    // Reviewer opens queue, validates mandatory rationale, approves with confirmation modal
    await loginViaUI(page, USERS.reviewer.email);
    await page.getByRole("link", { name: /^Human Review$/i }).click();
    await page.getByRole("button", { name: new RegExp(incidentRef) }).click();
    await expect(
      page.getByRole("region", { name: /AI Concern Assessment/i })
    ).toBeVisible();
    await expect(
      page.getByText(/MW-001 — Campus Distress Coordination Protocol/i).first()
    ).toBeVisible();

    // Mandatory rationale check
    await page.getByRole("button", { name: /Approve Proposal/i }).click();
    await expect(
      page.getByText(/Mandatory review rationale must be at least 5 characters/i)
    ).toBeVisible();

    await page
      .locator("#review-rationale")
      .fill("Procedural steps align with published MW-001 v1.0.");
    await page.getByRole("button", { name: /Approve Proposal/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.getByRole("button", { name: /^Confirm Decision$/i }).click();
    await expect(page.getByText(/Decision 'Approve' persisted/i)).toBeVisible();
    await logoutViaUI(page);

    // Operator finalizes after Reviewer approval
    await loginViaUI(page, USERS.operator.email);
    await page.goto(`/incidents/${incidentRef}`);
    await page.getByRole("button", { name: /^Finalize Incident$/i }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await page.getByRole("button", { name: /^Finalize Incident$/i }).click();
    await page.getByRole("button", { name: /^Finalize$/i }).click();
    await expect(
      page.getByText(/Incident finalized strictly following authorized human Reviewer approval/i)
    ).toBeVisible();
    await logoutViaUI(page);

    expect(leaks).toEqual([]);
  });

  test("D & E. Incomplete incident triggers needs_information & recovers after clarification; Reviewer reject & revision paths verified", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    // 1. Missing information pause + recovery via UI clarification
    await loginViaUI(page, USERS.operator.email);
    await page.getByRole("link", { name: /^New Incident$/i }).first().click();
    await page.locator("#wiz-title").fill("Incomplete synthetic distress intake");
    await page.locator("#wiz-alias").fill("Synthetic-Beta");
    await page
      .locator("#wiz-narrative")
      .fill("Caller disconnected before giving time, location, safety status, or support.");
    await page.getByRole("button", { name: /^Next$/i }).click();
    // Leave Step 2 fields empty intentionally
    await page.getByRole("button", { name: /^Next$/i }).click();
    await expect(page.getByText(/Explicit Missing Context Fields/i)).toBeVisible();
    await page.getByRole("button", { name: /^Next$/i }).click();
    await page.getByRole("button", { name: /Submit Incident for Processing/i }).click();

    await expect(page.getByText(/Needs Information/i).first()).toBeVisible();

    // Add clarification in Edit Details and re-run workflow
    await page.getByRole("button", { name: /^Edit Details$/i }).click();
    await page.locator("#edit-reported-at").fill("15:00 local time");
    await page.locator("#edit-location").fill("Synthetic West Courtyard");
    await page.locator("#edit-concern").selectOption("no");
    await page.locator("#edit-support").fill("Follow-up check-in coordination");
    await page.getByRole("button", { name: /^Save Changes$/i }).click();
    await expect(page.getByText(/Incident details updated/i)).toBeVisible();

    await page.getByRole("button", { name: /^Run AI Workflow$/i }).click();
    await expect(page.getByText(/Awaiting Human Review/i).first()).toBeVisible();
    const missingRef = (await page.locator("span.font-mono").first().textContent())?.trim()!;

    // 2. Create a second incident for Reviewer Reject verification
    const opToken = await apiLoginDirect(page, USERS.operator.email);
    const createRejectTarget = await page.request.post(`${BACKEND_URL}/api/incidents`, {
      headers: { Authorization: `Bearer ${opToken}` },
      data: {
        title: "Synthetic incident for rejection test",
        incident_category: "referral_request",
        reporter_role: "Incident Operator",
        synthetic_subject_alias: "Synthetic-Gamma",
        narrative_summary: "Complete narrative for testing reviewer rejection flow.",
        reported_at_text: "16:00 local time",
        location_context: "Synthetic Library",
        immediate_safety_concern_reported: false,
        support_requested: "Referral options",
        is_synthetic: true,
      },
    });
    expect(createRejectTarget.status()).toBe(201);
    const rejectInc = (await createRejectTarget.json()) as { reference_code: string };
    const subReject = await page.request.post(
      `${BACKEND_URL}/api/incidents/${rejectInc.reference_code}/submit`,
      { headers: { Authorization: `Bearer ${opToken}` }, data: { pause_on_needs_info: true } }
    );
    expect(subReject.status()).toBe(200);
    await logoutViaUI(page);

    // Reviewer requests revision on missingRef, rejects rejectInc
    await loginViaUI(page, USERS.reviewer.email);
    await page.getByRole("link", { name: /^Human Review$/i }).click();

    await page.getByRole("button", { name: new RegExp(missingRef) }).click();
    await page
      .locator("#review-rationale")
      .fill("Need supervisor confirmation note before final sign-off.");
    await page.getByRole("button", { name: /Request Revision/i }).click();
    await page.getByRole("button", { name: /^Confirm Decision$/i }).click();
    await expect(
      page.getByText(/Decision 'Request Revision' persisted/i)
    ).toBeVisible();

    await page
      .getByRole("button", { name: new RegExp(rejectInc.reference_code) })
      .click();
    await page
      .locator("#review-rationale")
      .fill("Out of operational SOP scope; route to standard campus referral desk.");
    await page.getByRole("button", { name: /Reject Proposal/i }).click();
    await page.getByRole("button", { name: /^Confirm Decision$/i }).click();
    await expect(page.getByText(/Decision 'Reject' persisted/i)).toBeVisible();

    // Verify rejected proposal cannot be finalized
    const finalizeRejected = await page.request.post(
      `${BACKEND_URL}/api/incidents/${rejectInc.reference_code}/finalize`,
      { headers: { Authorization: `Bearer ${opToken}` } }
    );
    expect(finalizeRejected.status()).toBe(403);

    await logoutViaUI(page);
    expect(leaks).toEqual([]);
  });

  test("G & Accessibility/Responsive: Reports, filtered Audit Trail, Keyboard navigation, Dialog Escape, Desktop/Tablet/Mobile viewports", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    // Keyboard Tab navigation on Login
    await page.goto("/login");
    await page.locator("#login-email").focus();
    await page.keyboard.type(USERS.auditor.email);
    await page.keyboard.press("Tab");
    await page.keyboard.type("SyntheticPass123!");
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("heading", { name: /Operational Dashboard/i })
    ).toBeVisible();

    // Reports & Audit Trail verification
    await page.getByRole("link", { name: /^Reports$/i }).click();
    await expect(page.getByText(/Incident Status Distribution/i)).toBeVisible();
    await expect(page.getByText(/MW-001/)).toBeVisible();

    await page.getByRole("link", { name: /^Audit Trail$/i }).click();
    await expect(page.getByText(/Immutable Audit Trail/i)).toBeVisible();
    await page.locator("#audit-action-filter").fill("sop.published");
    await expect(page.getByText(/sop\.published/i).first()).toBeVisible();

    // Responsive viewports: Desktop, Tablet, Mobile (check zero horizontal overflow)
    for (const vp of [
      { width: 1280, height: 800 },
      { width: 768, height: 1024 },
      { width: 390, height: 844 },
    ]) {
      await page.setViewportSize(vp);
      const hasOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 2
      );
      expect(hasOverflow).toBe(false);
    }

    // Mobile drawer menu toggle check
    await page.getByRole("button", { name: /Toggle navigation menu/i }).click();
    await expect(
      page.getByRole("navigation", { name: /Mobile Navigation/i })
    ).toBeVisible();

    await logoutViaUI(page);
    expect(leaks).toEqual([]);
  });
});
