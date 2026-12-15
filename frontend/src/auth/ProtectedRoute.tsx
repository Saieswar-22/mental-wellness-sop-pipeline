import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./AuthContext";
import { hasAnyPermission } from "./rbac";
import type { RoleName } from "../types/common";

interface ProtectedRouteProps {
  children: React.ReactNode;
  requiredPermissions?: string[];
  allowedRoles?: RoleName[];
}

export function ProtectedRoute({
  children,
  requiredPermissions,
  allowedRoles,
}: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, user, permissions } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="rounded-lg border border-slate-200 bg-white px-6 py-4 text-sm text-slate-600 shadow-sm">
          Verifying session and role permissions...
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (user.must_change_password && location.pathname !== "/change-password") {
    return <Navigate to="/change-password" replace />;
  }

  const roleAllowed = !allowedRoles || allowedRoles.includes(user.role);
  const permAllowed =
    !requiredPermissions ||
    requiredPermissions.length === 0 ||
    hasAnyPermission(permissions, requiredPermissions);

  if (!roleAllowed || !permAllowed) {
    return (
      <div className="mx-auto mt-12 max-w-xl rounded-xl border border-rose-200 bg-white p-6 shadow-sm">
        <div className="flex items-start gap-3">
          <div className="rounded-lg bg-rose-50 p-2 text-rose-700">
            <ShieldAlert className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Access Restricted by Role Permissions
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Your current role (<span className="font-medium">{user.role}</span>) does not
              have authorization to access this screen. Server-side RBAC enforces these
              boundaries across all API endpoints.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
