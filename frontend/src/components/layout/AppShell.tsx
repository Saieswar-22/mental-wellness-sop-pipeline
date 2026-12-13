import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookCheck,
  ClipboardCheck,
  Cpu,
  FilePlus2,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { ROLE_LABELS } from "../../auth/rbac";

interface NavItem {
  to: string;
  label: string;
  icon: React.ReactNode;
  visible: boolean;
}

export function AppShell() {
  const { user, providerStatus, logout, hasPermission } = useAuth();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navItems: NavItem[] = [
    {
      to: "/dashboard",
      label: "Dashboard",
      icon: <LayoutDashboard className="h-4 w-4" />,
      visible: true,
    },
    {
      to: "/incidents",
      label: "Incidents",
      icon: <Activity className="h-4 w-4" />,
      visible: hasPermission("incident:read"),
    },
    {
      to: "/incidents/new",
      label: "New Incident",
      icon: <FilePlus2 className="h-4 w-4" />,
      visible: hasPermission("incident:create"),
    },
    {
      to: "/agents",
      label: "Agent Executions",
      icon: <Cpu className="h-4 w-4" />,
      visible: hasPermission("incident:read"),
    },
    {
      to: "/reviews",
      label: "Human Review",
      icon: <ClipboardCheck className="h-4 w-4" />,
      visible: user?.role === "reviewer",
    },
    {
      to: "/sops",
      label: "SOP Management",
      icon: <BookCheck className="h-4 w-4" />,
      visible: user?.role === "administrator",
    },
    {
      to: "/reports",
      label: "Reports",
      icon: <BarChart3 className="h-4 w-4" />,
      visible: hasPermission("reports:read"),
    },
    {
      to: "/audit",
      label: "Audit Trail",
      icon: <ShieldCheck className="h-4 w-4" />,
      visible: hasPermission("audit:read"),
    },
    {
      to: "/users",
      label: "Users",
      icon: <Users className="h-4 w-4" />,
      visible: hasPermission("users:manage"),
    },
    {
      to: "/settings",
      label: "Settings",
      icon: <Settings className="h-4 w-4" />,
      visible: hasPermission("settings:manage"),
    },
  ].filter((item) => item.visible);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 lg:flex">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-900 text-slate-100 lg:flex">
        <div className="border-b border-slate-800 px-5 py-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-teal-400">
            SOP Response Pipeline
          </p>
          <h1 className="mt-1 text-sm font-semibold text-white">
            Mental Wellness Crisis Ops
          </h1>
          <p className="mt-1 text-[11px] text-slate-400">
            AI-assisted procedural support · Mandatory human review
          </p>
        </div>

        <nav aria-label="Primary Navigation" className="flex-1 space-y-1 p-3">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-slate-800 text-white"
                    : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
                }`
              }
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-4">
          {user && (
            <div className="mb-3">
              <p className="truncate text-xs font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-[11px] text-slate-400">{user.email}</p>
              <span className="mt-1.5 inline-block rounded bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-teal-300">
                {ROLE_LABELS[user.role]}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Mobile header */}
      <div className="flex items-center justify-between border-b border-slate-200 bg-slate-900 px-4 py-3 text-white lg:hidden">
        <div>
          <p className="text-sm font-semibold">Mental Wellness Crisis Ops</p>
          <p className="text-[11px] text-slate-400">
            {user ? `${user.full_name} (${ROLE_LABELS[user.role]})` : ""}
          </p>
        </div>
        <button
          type="button"
          aria-label="Toggle navigation menu"
          onClick={() => setMobileMenuOpen((v) => !v)}
          className="rounded-lg border border-slate-700 p-2 text-slate-200"
        >
          {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileMenuOpen && (
        <div className="border-b border-slate-200 bg-slate-900 p-3 text-slate-100 lg:hidden">
          <nav aria-label="Mobile Navigation" className="space-y-1">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                    isActive ? "bg-slate-800 text-white" : "text-slate-300"
                  }`
                }
              >
                {item.icon}
                <span>{item.label}</span>
              </NavLink>
            ))}
            <button
              type="button"
              onClick={handleLogout}
              className="mt-2 flex w-full items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200"
            >
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </button>
          </nav>
        </div>
      )}

      {/* Main workspace */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                AI-Assisted Procedural Support · Mandatory Human Review
              </span>
              <span className="text-slate-400">|</span>
              <span>Synthetic Demonstration Data Only · Non-Clinical Boundary</span>
            </div>

            {providerStatus && (
              <div
                className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                  providerStatus.is_simulated
                    ? "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
                    : "bg-teal-50 text-teal-800 ring-1 ring-teal-200"
                }`}
              >
                {providerStatus.is_simulated
                  ? `Provider: Mock Simulation (${providerStatus.model})`
                  : `Provider: ${providerStatus.provider} (${providerStatus.model})`}
              </div>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
