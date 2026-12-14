import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "../validation/zodResolver";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { createUser, listUsers, updateUser } from "../api/users";
import { ROLE_LABELS } from "../auth/rbac";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { LoadingState } from "../components/ui/EmptyState";
import { StatusBadge } from "../components/ui/StatusBadge";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { userCreateSchema, type UserCreateFormValues } from "../validation/admin";
import type { RoleName } from "../types/common";

const ALL_ROLES: RoleName[] = [
  "administrator",
  "incident_operator",
  "reviewer",
  "auditor",
];

export function UsersManagementPage() {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  const usersQuery = useQuery({
    queryKey: ["users"],
    queryFn: () => listUsers(100, 0),
  });

  const form = useForm<UserCreateFormValues>({
    resolver: zodResolver(userCreateSchema),
    defaultValues: {
      email: "",
      full_name: "",
      password: "",
      role: "incident_operator",
    },
  });

  const createMutation = useMutation({
    mutationFn: (vals: UserCreateFormValues) => createUser(vals),
    onSuccess: (created) => {
      form.reset({ email: "", full_name: "", password: "", role: "incident_operator" });
      setFeedback({
        tone: "success",
        text: `User ${created.email} created with role '${ROLE_LABELS[created.role]}'.`,
      });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  const updateMutation = useMutation({
    mutationFn: ({
      userId,
      role,
      is_active,
    }: {
      userId: string;
      role?: RoleName;
      is_active?: boolean;
    }) => updateUser(userId, { role, is_active }),
    onSuccess: () => {
      setFeedback({ tone: "success", text: "User role/status updated." });
      void queryClient.invalidateQueries({ queryKey: ["users"] });
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">User & Role Administration</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage system accounts and strict RBAC role assignments across Administrator,
          Incident Operator, Reviewer, and Auditor.
        </p>
      </div>

      {feedback && <AlertBanner variant={feedback.tone}>{feedback.text}</AlertBanner>}

      <Card title="Create User Account">
        <form
          onSubmit={form.handleSubmit((vals) => createMutation.mutate(vals))}
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div>
            <label className="block text-xs font-medium text-slate-700">Email *</label>
            <input
              type="email"
              {...form.register("email")}
              placeholder="reviewer2@example.org"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {form.formState.errors.email && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.email.message}
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Full Name *
            </label>
            <input
              type="text"
              {...form.register("full_name")}
              placeholder="Demo Reviewer"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {form.formState.errors.full_name && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.full_name.message}
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Temporary Password *
            </label>
            <input
              type="password"
              {...form.register("password")}
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {form.formState.errors.password && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.password.message}
              </p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Role *</label>
            <select
              {...form.register("role")}
              className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {ALL_ROLES.map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABELS[r]}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2 lg:col-span-4">
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              <UserPlus className="h-4 w-4" />
              <span>Create User</span>
            </button>
          </div>
        </form>
      </Card>

      <Card title="Registered System Users">
        {usersQuery.isLoading ? (
          <LoadingState label="Loading system users..." />
        ) : usersQuery.error ? (
          <AlertBanner variant="error">{getErrorMessage(usersQuery.error)}</AlertBanner>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="text-left text-xs uppercase text-slate-500">
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Created</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(usersQuery.data ?? []).map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      {u.full_name}
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-600">{u.email}</td>
                    <td className="py-2.5 pr-4">
                      <select
                        aria-label={`Role for ${u.email}`}
                        value={u.role}
                        onChange={(e) =>
                          updateMutation.mutate({
                            userId: u.id,
                            role: e.target.value as RoleName,
                          })
                        }
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                      >
                        {ALL_ROLES.map((r) => (
                          <option key={r} value={r}>
                            {ROLE_LABELS[r]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="py-2.5 pr-4">
                      <StatusBadge
                        label={u.is_active ? "Active" : "Inactive"}
                        tone={u.is_active ? "emerald" : "rose"}
                      />
                    </td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500">
                      {formatDateTime(u.created_at)}
                    </td>
                    <td className="py-2.5">
                      <button
                        type="button"
                        onClick={() =>
                          updateMutation.mutate({
                            userId: u.id,
                            is_active: !u.is_active,
                          })
                        }
                        className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
