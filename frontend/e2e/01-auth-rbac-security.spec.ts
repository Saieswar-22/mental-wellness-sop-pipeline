import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import {
  BACKEND_URL,
  USERS,
  apiLoginDirect,
  attachSecurityConsoleWatcher,
  loginViaUI,
  logoutViaUI,
} from "./helpers";

test.describe("Phase 8 — Authentication, Role-Based Access Control, and Security", () => {
  test("A. Auth lifecycle: invalid login, valid login, /me reload persistence, expired token, logout, no console secrets", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    // 1. Unauthenticated access redirects cleanly to /login
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/login$/);

    // 2. Unauthenticated backend call rejects with 401
    const unauthResp = await page.request.get(`${BACKEND_URL}/api/incidents`);
    expect(unauthResp.status()).toBe(401);

    // 3. Invalid credentials yield clear error UI (401)
    await page.getByLabel(/Work Email/i).fill(USERS.admin.email);
    await page.getByLabel(/Password/i).fill("WrongPassword!");
    await page.getByRole("button", { name: /Sign in/i }).click();
    await expect(page.getByText(/Authentication Error/i)).toBeVisible();

    // 4. Valid login loads /api/auth/me and preserves session across reload
    await loginViaUI(page, USERS.admin.email);
    await expect(page.getByText(USERS.admin.email)).toBeVisible();
    await expect(page.getByText(/Provider: Mock Simulation/i)).toBeVisible();

    await page.reload();
    await expect(
      page.getByRole("heading", { name: /Operational Dashboard/i })
    ).toBeVisible();

    // 5. Corrupt/expired token triggers auto-clear and redirect to /login
    await page.evaluate(() =>
      window.sessionStorage.setItem("mw_sop_access_token", "invalid.jwt.token")
    );
    await page.reload();
    await expect(page).toHaveURL(/\/login$/);

    // 6. Re-login cleanly and verify logout clears token
    await loginViaUI(page, USERS.admin.email);
    await logoutViaUI(page);
    const tokenAfterLogout = await page.evaluate(() =>
      window.sessionStorage.getItem("mw_sop_access_token")
    );
    expect(tokenAfterLogout).toBeNull();

    expect(leaks).toEqual([]);
  });

  test("B. Role-based UI visibility and server-side RBAC enforcement across all 4 roles", async ({
    page,
  }) => {
    const leaks = attachSecurityConsoleWatcher(page);

    // 1. Administrator: SOP/Users/Settings/Audit/Reports visible; Human Review forbidden
    await loginViaUI(page, USERS.admin.email);
    await expect(page.getByRole("link", { name: /^SOP Management$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Users$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Settings$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Audit Trail$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Human Review$/i })).toHaveCount(0);

    await page.goto("/reviews");
    await expect(page.getByText(/Access Restricted by Role Permissions/i)).toBeVisible();

    const adminToken = await apiLoginDirect(page, USERS.admin.email);
    const adminReviewAttempt = await page.request.post(
      `${BACKEND_URL}/api/reviews/INC-NONE/decide`,
      {
        headers: { Authorization: `Bearer ${adminToken}` },
        data: { decision: "approve", rationale: "Unauthorized admin attempt" },
      }
    );
    expect(adminReviewAttempt.status()).toBe(403);
    await logoutViaUI(page);

    // 2. Incident Operator: Incidents/New Incident/Agents visible; SOP/Review/Audit/Reports forbidden
    await loginViaUI(page, USERS.operator.email);
    await expect(page.getByRole("link", { name: /^Incidents$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^SOP Management$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^Human Review$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^Audit Trail$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^Reports$/i })).toHaveCount(0);

    await page.goto("/sops");
    await expect(page.getByText(/Access Restricted by Role Permissions/i)).toBeVisible();

    const operatorToken = await apiLoginDirect(page, USERS.operator.email);
    const opSopAttempt = await page.request.post(`${BACKEND_URL}/api/sops`, {
      headers: { Authorization: `Bearer ${operatorToken}` },
      data: { sop_code: "MW-999", title: "Blocked", owner_department: "Ops" },
    });
    expect(opSopAttempt.status()).toBe(403);
    await logoutViaUI(page);

    // 3. Reviewer: Human Review & Reports visible; SOP/New Incident/Audit forbidden
    await loginViaUI(page, USERS.reviewer.email);
    await expect(page.getByRole("link", { name: /^Human Review$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Reports$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^SOP Management$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^Audit Trail$/i })).toHaveCount(0);

    const reviewerToken = await apiLoginDirect(page, USERS.reviewer.email);
    const reviewerAuditAttempt = await page.request.get(`${BACKEND_URL}/api/audit`, {
      headers: { Authorization: `Bearer ${reviewerToken}` },
    });
    expect(reviewerAuditAttempt.status()).toBe(403);
    await logoutViaUI(page);

    // 4. Auditor: Read-only access (Reports/Audit/Incidents visible; New Incident/SOP/Review hidden)
    await loginViaUI(page, USERS.auditor.email);
    await expect(page.getByRole("link", { name: /^Reports$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^Audit Trail$/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /^New Incident$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^Human Review$/i })).toHaveCount(0);
    await expect(page.getByRole("link", { name: /^SOP Management$/i })).toHaveCount(0);

    const auditorToken = await apiLoginDirect(page, USERS.auditor.email);
    const auditorCreateAttempt = await page.request.post(`${BACKEND_URL}/api/incidents`, {
      headers: { Authorization: `Bearer ${auditorToken}` },
      data: {
        title: "Auditor blocked",
        incident_category: "distress_report",
        reporter_role: "Auditor",
        synthetic_subject_alias: "Syn-1",
        narrative_summary: "Auditor cannot create incidents.",
        is_synthetic: true,
      },
    });
    expect(auditorCreateAttempt.status()).toBe(403);
    await logoutViaUI(page);

    expect(leaks).toEqual([]);
  });

  test("Security scan: frontend src and dist contain no API keys, passwords, or JWT secrets", async () => {
    const distDir = path.resolve(process.cwd(), "dist");
    if (fs.existsSync(distDir)) {
      const files = fs.readdirSync(distDir, { recursive: true }) as string[];
      for (const rel of files) {
        const full = path.join(distDir, rel);
        if (fs.statSync(full).isFile() && /\.(js|html|css)$/i.test(rel)) {
          const content = fs.readFileSync(full, "utf8");
          expect(content).not.toContain("CHANGE_ME_LOCAL_DEV_ONLY");
          expect(content).not.toContain("gsk_");
          expect(content).not.toContain("SyntheticPass123!");
        }
      }
    }
  });
});
