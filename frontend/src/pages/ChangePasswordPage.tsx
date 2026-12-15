import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { KeyRound, LogOut, ShieldCheck } from "lucide-react";
import { changePassword } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { AlertBanner } from "../components/ui/AlertBanner";
import { getErrorMessage } from "../utils/format";
import {
  changePasswordSchema,
  type ChangePasswordFormValues,
} from "../validation/auth";
import { zodResolver } from "../validation/zodResolver";

export function ChangePasswordPage() {
  const { user, isAuthenticated, logout, refreshSession } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const form = useForm<ChangePasswordFormValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" replace />;
  }

  const onSubmit = async (values: ChangePasswordFormValues) => {
    setServerError(null);
    try {
      await changePassword(values.current_password, values.new_password);
      await refreshSession();
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setServerError(getErrorMessage(err));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4 py-12">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-white p-8 shadow-xl">
        <div className="mb-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-900 text-teal-400">
              <KeyRound className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900">
                Change Initial Password
              </h1>
              <p className="text-xs text-slate-500">{user.email}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Sign out</span>
          </button>
        </div>

        <AlertBanner
          variant="warning"
          title="First-Login Password Rotation Required"
          className="mb-5"
        >
          Your account was provisioned with a temporary initial password. Set a new
          private password before accessing operational workflows.
        </AlertBanner>

        {serverError && (
          <AlertBanner variant="error" title="Password Update Failed" className="mb-4">
            {serverError}
          </AlertBanner>
        )}

        <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label
              htmlFor="current-password"
              className="block text-sm font-medium text-slate-700"
            >
              Current Temporary Password
            </label>
            <input
              id="current-password"
              type="password"
              autoComplete="current-password"
              {...form.register("current_password")}
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
            />
            {form.formState.errors.current_password && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.current_password.message}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="new-password"
              className="block text-sm font-medium text-slate-700"
            >
              New Password (minimum 12 characters)
            </label>
            <input
              id="new-password"
              type="password"
              autoComplete="new-password"
              {...form.register("new_password")}
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
            />
            {form.formState.errors.new_password && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.new_password.message}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="confirm-password"
              className="block text-sm font-medium text-slate-700"
            >
              Confirm New Password
            </label>
            <input
              id="confirm-password"
              type="password"
              autoComplete="new-password"
              {...form.register("confirm_password")}
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none focus:ring-1 focus:ring-slate-900"
            />
            {form.formState.errors.confirm_password && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.confirm_password.message}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={form.formState.isSubmitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50"
          >
            <ShieldCheck className="h-4 w-4" />
            <span>
              {form.formState.isSubmitting
                ? "Updating Password..."
                : "Update Password & Continue"}
            </span>
          </button>
        </form>
      </div>
    </div>
  );
}
