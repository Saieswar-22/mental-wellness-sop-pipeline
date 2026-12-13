import { expect, type Page } from "@playwright/test";

export const BACKEND_URL =
  process.env.E2E_BACKEND_URL ?? "http://127.0.0.1:18000";
export const E2E_PASSWORD =
  process.env.E2E_SYNTHETIC_PASSWORD ?? "SyntheticPass123!";

export const USERS = {
  admin: { email: "admin-e2e@example.org", role: "administrator" },
  operator: { email: "operator-e2e@example.org", role: "incident_operator" },
  reviewer: { email: "reviewer-e2e@example.org", role: "reviewer" },
  auditor: { email: "auditor-e2e@example.org", role: "auditor" },
} as const;

export function attachSecurityConsoleWatcher(page: Page): string[] {
  const leaks: string[] = [];
  const sensitivePatterns = [
    E2E_PASSWORD,
    "Bearer eyJ",
    "CHANGE_ME_LOCAL_DEV_ONLY",
    "gsk_",
  ];

  page.on("console", (msg) => {
    const text = msg.text();
    for (const pattern of sensitivePatterns) {
      if (text.includes(pattern)) {
        leaks.push(`Console (${msg.type()}) leaked sensitive string: ${pattern}`);
      }
    }
  });

  page.on("pageerror", (err) => {
    leaks.push(`Uncaught pageerror: ${err.message}`);
  });

  return leaks;
}

export async function loginViaUI(
  page: Page,
  email: string,
  password: string = E2E_PASSWORD
): Promise<void> {
  await page.goto("/login");
  await page.getByLabel(/Work Email/i).fill(email);
  await page.getByLabel(/Password/i).fill(password);
  await page.getByRole("button", { name: /Sign in/i }).click();
  await expect(
    page.getByRole("heading", { name: /Operational Dashboard/i })
  ).toBeVisible();
}

export async function logoutViaUI(page: Page): Promise<void> {
  await page.locator('button:visible:has-text("Sign out")').first().click();
  await expect(page).toHaveURL(/\/login$/);
}

export async function getAccessTokenFromBrowser(page: Page): Promise<string> {
  const token = await page.evaluate(() =>
    window.sessionStorage.getItem("mw_sop_access_token")
  );
  if (!token) {
    throw new Error("Expected mw_sop_access_token in sessionStorage");
  }
  return token;
}

export async function apiLoginDirect(
  page: Page,
  email: string,
  password: string = E2E_PASSWORD
): Promise<string> {
  const resp = await page.request.post(`${BACKEND_URL}/api/auth/login`, {
    data: { email, password },
  });
  expect(resp.status()).toBe(200);
  const body = (await resp.json()) as { access_token: string };
  return body.access_token;
}
