import { Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { AppShell } from "./components/layout/AppShell";
import { AgentExecutionsPage } from "./pages/AgentExecutionsPage";
import { AuditTrailPage } from "./pages/AuditTrailPage";
import { ChangePasswordPage } from "./pages/ChangePasswordPage";
import { DashboardPage } from "./pages/DashboardPage";
import { HumanReviewPage } from "./pages/HumanReviewPage";
import { IncidentDetailPage } from "./pages/IncidentDetailPage";
import { IncidentNewPage } from "./pages/IncidentNewPage";
import { IncidentsPage } from "./pages/IncidentsPage";
import { LoginPage } from "./pages/LoginPage";
import { ReportsPage } from "./pages/ReportsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SopManagementPage } from "./pages/SopManagementPage";
import { UsersManagementPage } from "./pages/UsersManagementPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/change-password"
        element={
          <ProtectedRoute>
            <ChangePasswordPage />
          </ProtectedRoute>
        }
      />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />

        <Route
          path="/incidents"
          element={
            <ProtectedRoute requiredPermissions={["incident:read"]}>
              <IncidentsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/incidents/new"
          element={
            <ProtectedRoute requiredPermissions={["incident:create"]}>
              <IncidentNewPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/incidents/:incidentRef"
          element={
            <ProtectedRoute requiredPermissions={["incident:read"]}>
              <IncidentDetailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/agents"
          element={
            <ProtectedRoute requiredPermissions={["incident:read"]}>
              <AgentExecutionsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/reviews"
          element={
            <ProtectedRoute
              allowedRoles={["reviewer"]}
              requiredPermissions={["review:decide"]}
            >
              <HumanReviewPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/sops"
          element={
            <ProtectedRoute
              allowedRoles={["administrator"]}
              requiredPermissions={["sop:create"]}
            >
              <SopManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/reports"
          element={
            <ProtectedRoute requiredPermissions={["reports:read"]}>
              <ReportsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/audit"
          element={
            <ProtectedRoute requiredPermissions={["audit:read"]}>
              <AuditTrailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/users"
          element={
            <ProtectedRoute requiredPermissions={["users:manage"]}>
              <UsersManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute requiredPermissions={["settings:manage"]}>
              <SettingsPage />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default App;
