import fs from "node:fs";
import { expect, test } from "@playwright/test";
import {
  BACKEND_URL,
  USERS,
  apiLoginDirect,
  attachSecurityConsoleWatcher,
  loginViaUI,
  logoutViaUI,
} from "./helpers";

test.describe("Phase 8 — Controlled SOP Lifecycle, RAG Indexing, PDF Export, and Immutability", () => {
  test("F. Administrator creates 14-section SOP, excludes draft from operators, publishes, verifies RAG & PDF, and enforces published immutability", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    await loginViaUI(page, USERS.admin.email);
    await page.getByRole("link", { name: /^SOP Management$/i }).click();
    await expect(
      page.getByRole("heading", { name: /SOP Management & RAG Indexing/i })
    ).toBeVisible();

    // 1. Create controlled SOP MW-001
    await page.getByRole("button", { name: /^New SOP$/i }).click();
    await page.locator("#sop-create-code").fill("MW-001");
    await page.locator("#sop-create-title").fill("Campus Distress Coordination Protocol");
    await page.locator("#sop-create-dept").fill("Wellness Operations");
    await page.getByRole("button", { name: /^Create Controlled SOP$/i }).click();

    await expect(page.getByText(/Controlled SOP MW-001 created in Draft/i)).toBeVisible();

    // 2. Edit all 14 sections with clear searchable procedural wording
    const sectionNotes: string[] = [
      "Controlled document MW-001 v1.0 for synthetic procedural coordination.",
      "Establish structured non-clinical operational coordination steps for reported distress.",
      "Applies to authorized duty staff, incident operators, and human reviewers.",
      "Duty Coordinator: assigned operational supervisor; Synthetic Alias: de-identified demo ID.",
      "Incident Operator registers intake; Reviewer approves or rejects proposed response plans.",
      "Requires verified intake fields and active institutional support contact roster.",
      "Step 1: Contact the duty supervisor within 15 minutes for procedural distress coordination. Step 2: Document support requested and coordinate warm referral outreach.",
      "Escalate immediately to duty supervisor coordination desk when immediate safety concern is reported.",
      "Log all intake updates, retrieved SOP versions, and human review rationale in the audit trail.",
      "Pause workflow in needs_information when time, location, safety flag, or support requested is missing.",
      "Refer to Institutional Duty Guide Section 4.1 for non-clinical escalation coordination.",
      "Related guidance: Welfare Check Coordination Procedure and Staff Escalation Roster.",
      "v1.0 Initial draft created for synthetic campus wellness response pipeline.",
      "Requires Administrator review, approval, and publication before workflow retrieval.",
    ];

    for (let i = 1; i <= 14; i += 1) {
      await page.locator(`#sop-sec-${i}`).fill(sectionNotes[i - 1]);
    }
    await page.getByRole("button", { name: /Save All 14 Sections/i }).click();
    await expect(page.getByText(/14-section SOP draft content saved/i)).toBeVisible();

    // 3. Add authoritative reference
    await page.getByLabel("Reference Title").fill("Institutional Duty Guide");
    await page.getByLabel("Reference Publisher").fill("Wellness Operations Governance");
    await page.getByLabel("Exact Page or Clause").fill("Section 4.1, Page 12");
    await page.getByRole("button", { name: /^Add Reference$/i }).click();
    await expect(page.getByText(/SOP citation reference added/i)).toBeVisible();

    // 4. Security check: draft SOP must NOT appear in /api/sops for Incident Operator
    const operatorToken = await apiLoginDirect(page, USERS.operator.email);
    const opPublishedResp = await page.request.get(`${BACKEND_URL}/api/sops`, {
      headers: { Authorization: `Bearer ${operatorToken}` },
    });
    expect(opPublishedResp.status()).toBe(200);
    const opPublishedJson = (await opPublishedResp.json()) as {
      items: Array<{ sop_code: string }>;
    };
    expect(opPublishedJson.items.some((s) => s.sop_code === "MW-001")).toBe(false);

    // Also direct lookup of draft version ID is forbidden (403) for Incident Operator
    const adminToken = await apiLoginDirect(page, USERS.admin.email);
    const adminHistoryResp = await page.request.get(
      `${BACKEND_URL}/api/sops/MW-001/versions`,
      { headers: { Authorization: `Bearer ${adminToken}` } }
    );
    const adminHistory = (await adminHistoryResp.json()) as {
      versions: Array<{ id: string; version_number: string; status: string }>;
    };
    const v1Id = adminHistory.versions[0].id;
    const opDraftDirect = await page.request.get(
      `${BACKEND_URL}/api/sop-versions/${v1Id}`,
      { headers: { Authorization: `Bearer ${operatorToken}` } }
    );
    expect(opDraftDirect.status()).toBe(403);

    // 5. Lifecycle transitions: Draft -> Review -> Approved -> Published
    await page.locator("#sop-lifecycle-comment").fill("Ready for administrative review");
    await page.getByRole("button", { name: /^Submit for Review$/i }).click();
    await expect(page.getByText(/transitioned to 'In Review'/i)).toBeVisible();

    await page.locator("#sop-lifecycle-comment").fill("Approved after verification");
    await page.getByRole("button", { name: /^Approve Version$/i }).click();
    await expect(page.getByText(/transitioned to 'Approved'/i)).toBeVisible();

    await page.locator("#sop-lifecycle-comment").fill("Publish v1.0 for active RAG");
    await page.getByRole("button", { name: /^Publish Version$/i }).click();
    await expect(page.getByText(/transitioned to 'Published'/i)).toBeVisible();

    // 6. Verify RAG index status and integrity check
    await expect(page.getByText(/Published Versions/i)).toBeVisible();
    await page.getByRole("button", { name: /^Verify Integrity$/i }).click();
    await expect(page.getByText(/Integrity Check: Healthy/i)).toBeVisible();

    // Verify published version IS now returned to Operator on /api/sops
    const opPublishedAfter = await page.request.get(`${BACKEND_URL}/api/sops`, {
      headers: { Authorization: `Bearer ${operatorToken}` },
    });
    const opPublishedAfterJson = (await opPublishedAfter.json()) as {
      items: Array<{ sop_code: string }>;
    };
    expect(opPublishedAfterJson.items.some((s) => s.sop_code === "MW-001")).toBe(true);

    // 7. Export PDF and verify non-empty PDF signature
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: /^Export PDF$/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain("MW-001");
    expect(download.suggestedFilename()).toMatch(/\.pdf$/i);
    const savedPath = await download.path();
    expect(savedPath).toBeTruthy();
    const headerBytes = fs.readFileSync(savedPath!).subarray(0, 5).toString("utf8");
    expect(headerBytes).toBe("%PDF-");

    // 8. Verify published immutability in UI and backend, and branch v2.0 Draft
    await expect(page.getByText(/is published and immutable/i)).toBeVisible();
    await expect(page.locator("#sop-sec-7")).toBeDisabled();

    const mutatePublishedResp = await page.request.put(
      `${BACKEND_URL}/api/sop-versions/${v1Id}/sections`,
      {
        headers: { Authorization: `Bearer ${adminToken}` },
        data: [{ section_number: 1, title: "Document Control", content: "Illegal edit" }],
      }
    );
    expect(mutatePublishedResp.status()).toBe(409);

    await page.getByRole("button", { name: /Branch New Draft Version/i }).click();
    await page.locator("#sop-branch-version").fill("2.0");
    await page.locator("#sop-branch-summary").fill("Draft revision for future cycle");
    await page.getByRole("button", { name: /^Create New Draft Version$/i }).click();
    await expect(page.getByText(/Created new Draft v2\.0/i)).toBeVisible();

    // Selecting v1.0 still keeps v1.0 immutable
    await page.locator("#sop-version-select").selectOption(v1Id);
    await expect(page.getByText(/is published and immutable/i)).toBeVisible();
    await expect(page.locator("#sop-sec-7")).toBeDisabled();

    await logoutViaUI(page);
    expect(leaks).toEqual([]);
  });
});
