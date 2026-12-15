import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  MOCK_INCIDENT_DETAIL,
  MOCK_PROVIDER_STATUS,
  jsonResponse,
  makeMePayload,
  renderWithSession,
} from "./testUtils";

describe("Authentication and Role-Based Access Control", () => {
  it("redirects unauthenticated visitors to /login and handles 401 errors", async () => {
    const user = userEvent.setup();
    renderWithSession("/dashboard", null, (url) => {
      if (url.endsWith("/api/auth/login")) {
        return jsonResponse({ detail: "Invalid email or password" }, 401);
      }
      return jsonResponse({}, 404);
    });

    expect(await screen.findByText(/Mental Wellness Crisis Ops/i)).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Work Email/i), "bad@example.org");
    await user.type(screen.getByLabelText(/Password/i), "wrongpass");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));

    expect(await screen.findByText(/Authentication Error/i)).toBeInTheDocument();
  });

  it("handles network failures on login gracefully", async () => {
    const user = userEvent.setup();
    renderWithSession("/login", null, () => {
      throw new TypeError("Failed to fetch");
    });

    await user.type(screen.getByLabelText(/Work Email/i), "operator@example.org");
    await user.type(screen.getByLabelText(/Password/i), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));

    expect(
      await screen.findByText(/Unable to reach the backend API/i)
    ).toBeInTheDocument();
  });

  it("authenticates successfully and routes Incident Operator cleanly without calling /api/reports/summary", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/api/auth/login")) {
        return jsonResponse({
          access_token: "token-op",
          token_type: "bearer",
          expires_in_minutes: 60,
          role: "incident_operator",
        });
      }
      if (url.endsWith("/api/auth/me")) {
        return jsonResponse(makeMePayload("incident_operator"));
      }
      if (url.endsWith("/api/settings/provider-status")) {
        return jsonResponse(MOCK_PROVIDER_STATUS);
      }
      if (url.includes("/api/incidents")) {
        return jsonResponse({ items: [MOCK_INCIDENT_DETAIL], total: 1 });
      }
      if (url.endsWith("/api/sops")) {
        return jsonResponse({ items: [], scope: "published_only" });
      }
      if (url.endsWith("/api/reports/summary")) {
        throw new Error("Operator must not request reports summary");
      }
      return jsonResponse({}, 404);
    });

    renderWithSession("/login", null, fetchSpy);
    await user.type(screen.getByLabelText(/Work Email/i), "operator@example.org");
    await user.type(screen.getByLabelText(/Password/i), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));

    expect(await screen.findByText(/Operational Dashboard/i)).toBeInTheDocument();
    expect(
      screen.getAllByRole("link", { name: /^New Incident$/i }).length
    ).toBeGreaterThan(0);
    expect(screen.queryByRole("link", { name: /^Human Review$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^SOP Management$/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^Audit Trail$/i })).not.toBeInTheDocument();
  });

  it("blocks Administrator from accessing /reviews and shows admin navigation without Human Review", async () => {
    renderWithSession("/reviews", "administrator", () => jsonResponse({}));

    expect(
      await screen.findByText(/Access Restricted by Role Permissions/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^SOP Management$/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^Users$/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^Human Review$/i })).not.toBeInTheDocument();
  });

  it("blocks Incident Operator from accessing /sops directly", async () => {
    renderWithSession("/sops", "incident_operator", () => jsonResponse({}));

    await waitFor(() => {
      expect(
        screen.getByText(/Access Restricted by Role Permissions/i)
      ).toBeInTheDocument();
    });
  });

  it("grants Reviewer access to Human Review navigation and excludes SOP Management", async () => {
    renderWithSession("/dashboard", "reviewer", (url) => {
      if (url.endsWith("/api/reports/summary")) {
        return jsonResponse({
          total_users: 4,
          total_audit_events: 10,
          total_incidents: 1,
          awaiting_human_review_count: 1,
          total_human_reviews: 0,
          published_sop_versions: 1,
          incidents_by_status: { awaiting_human_review: 1 },
        });
      }
      if (url.includes("/api/incidents")) {
        return jsonResponse({ items: [MOCK_INCIDENT_DETAIL], total: 1 });
      }
      return jsonResponse({});
    });

    expect(await screen.findByRole("link", { name: /^Human Review$/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /^SOP Management$/i })).not.toBeInTheDocument();
  });

  it("enforces first-login password rotation before allowing operational access", async () => {
    const user = userEvent.setup();
    let mustRotate = true;

    renderWithSession(
      "/login",
      null,
      (url, init) => {
        if (url.endsWith("/api/auth/login")) {
          return jsonResponse({
            access_token: "token-first-login",
            token_type: "bearer",
            expires_in_minutes: 60,
            role: "administrator",
            must_change_password: true,
          });
        }
        if (url.endsWith("/api/auth/me")) {
          const me = makeMePayload("administrator");
          return jsonResponse({
            ...me,
            user: { ...me.user, must_change_password: mustRotate },
          });
        }
        if (url.endsWith("/api/settings/provider-status")) {
          return jsonResponse(MOCK_PROVIDER_STATUS);
        }
        if (url.endsWith("/api/auth/change-password") && init?.method === "POST") {
          mustRotate = false;
          const me = makeMePayload("administrator");
          return jsonResponse({ ...me.user, must_change_password: false });
        }
        if (url.endsWith("/api/reports/summary")) {
          return jsonResponse({
            total_users: 4,
            total_audit_events: 5,
            total_incidents: 0,
            awaiting_human_review_count: 0,
            total_human_reviews: 0,
            published_sop_versions: 0,
            incidents_by_status: {},
          });
        }
        if (url.includes("/api/incidents")) {
          return jsonResponse({ items: [], total: 0 });
        }
        return jsonResponse({});
      },
      { passThroughProviderStatus: true }
    );

    await user.type(screen.getByLabelText(/Work Email/i), "admin-e2e@example.org");
    await user.type(screen.getByLabelText(/Password/i), "ProdTempAdmin#91Kx2");
    await user.click(screen.getByRole("button", { name: /Sign in/i }));

    expect(
      await screen.findByText(/First-Login Password Rotation Required/i)
    ).toBeInTheDocument();

    // Validation catches too-short / mismatched password cleanly under Zod 4
    await user.type(
      screen.getByLabelText(/Current Temporary Password/i),
      "ProdTempAdmin#91Kx2"
    );
    await user.type(screen.getByLabelText(/^New Password/i), "short");
    await user.type(screen.getByLabelText(/Confirm New Password/i), "short");
    await user.click(screen.getByRole("button", { name: /Update Password & Continue/i }));
    expect(
      await screen.findByText(/New password must be at least 12 characters/i)
    ).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/^New Password/i));
    await user.clear(screen.getByLabelText(/Confirm New Password/i));
    await user.type(screen.getByLabelText(/^New Password/i), "NewStrongAdmin#2026!");
    await user.type(screen.getByLabelText(/Confirm New Password/i), "NewStrongAdmin#2026!");
    await user.click(screen.getByRole("button", { name: /Update Password & Continue/i }));

    expect(await screen.findByText(/Operational Dashboard/i)).toBeInTheDocument();
  });
});
