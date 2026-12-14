import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "../validation/zodResolver";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Cpu, RefreshCw, Save, WifiOff } from "lucide-react";
import { fetchHealth } from "../api/auth";
import {
  getProviderStatus,
  listSystemSettings,
  switchProvider,
  upsertSystemSetting,
} from "../api/settings";
import { useAuth } from "../auth/AuthContext";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { ProviderBadge } from "../components/ui/ProviderBadge";
import type { ProviderMode } from "../types/common";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { settingUpdateSchema, type SettingUpdateFormValues } from "../validation/admin";

export function SettingsPage() {
  const { refreshProviderStatus } = useAuth();
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<{
    tone: "success" | "error";
    text: string;
  } | null>(null);

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
  });

  const providerQuery = useQuery({
    queryKey: ["settings", "provider-status"],
    queryFn: getProviderStatus,
  });

  const settingsQuery = useQuery({
    queryKey: ["settings", "list"],
    queryFn: listSystemSettings,
  });

  const form = useForm<SettingUpdateFormValues>({
    resolver: zodResolver(settingUpdateSchema),
    defaultValues: { key: "", value: "", description: "" },
  });

  const switchMutation = useMutation({
    mutationFn: (targetProvider: ProviderMode) => switchProvider(targetProvider),
    onSuccess: async (updated) => {
      queryClient.setQueryData(["settings", "provider-status"], updated);
      await refreshProviderStatus(updated);
      setFeedback({
        tone: "success",
        text: `Active AI provider switched to ${updated.provider === "mock" ? "Mock (deterministic offline mode)" : "Groq (real LLM mode)"} (${updated.model}). New workflow runs will use this provider; any workflow already in progress continues on its starting provider.`,
      });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      void queryClient.invalidateQueries({ queryKey: ["health"] });
    },
    onError: (err) => {
      setFeedback({ tone: "error", text: getErrorMessage(err) });
      void queryClient.invalidateQueries({ queryKey: ["settings", "provider-status"] });
    },
  });

  const saveMutation = useMutation({
    mutationFn: (vals: SettingUpdateFormValues) =>
      upsertSystemSetting(vals.key, vals.value, vals.description || undefined),
    onSuccess: (updated) => {
      form.reset({ key: "", value: "", description: "" });
      setFeedback({
        tone: "success",
        text: `System setting '${updated.key}' saved.`,
      });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => setFeedback({ tone: "error", text: getErrorMessage(err) }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">
          System Settings & Provider Status
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Inspect live LLM provider configuration, PostgreSQL connectivity, and
          configurable operational settings (such as jurisdiction and organization type).
        </p>
      </div>

      {feedback && <AlertBanner variant={feedback.tone}>{feedback.text}</AlertBanner>}

      <div className="grid gap-6 md:grid-cols-2">
        <Card title="LLM Provider Runtime Status">
          {providerQuery.isLoading ? (
            <LoadingState label="Checking provider status..." />
          ) : providerQuery.error ? (
            <AlertBanner variant="error">{getErrorMessage(providerQuery.error)}</AlertBanner>
          ) : providerQuery.data ? (
            <div className="space-y-3 text-sm">
              <ProviderBadge
                provider={providerQuery.data.provider}
                model={providerQuery.data.model}
                isSimulated={providerQuery.data.is_simulated}
              />
              <dl className="grid gap-2 text-xs">
                <div className="flex justify-between border-b border-slate-100 py-1.5">
                  <dt className="text-slate-500">Active Provider</dt>
                  <dd className="font-semibold text-slate-900">
                    {providerQuery.data.provider}
                  </dd>
                </div>
                <div className="flex justify-between border-b border-slate-100 py-1.5">
                  <dt className="text-slate-500">Model</dt>
                  <dd className="font-semibold text-slate-900">
                    {providerQuery.data.model}
                  </dd>
                </div>
                <div className="flex justify-between py-1.5">
                  <dt className="text-slate-500">Groq API Key Configured</dt>
                  <dd className="font-semibold text-slate-900">
                    {providerQuery.data.groq_configured ? "Yes" : "No (Mock Mode Active)"}
                  </dd>
                </div>
              </dl>

              <div className="border-t border-slate-200 pt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  AI Provider Switcher
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Switch active runtime provider without restarting FastAPI. Selection is
                  persisted across restarts without storing API secrets in the database or
                  frontend.
                </p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  <button
                    type="button"
                    disabled={
                      switchMutation.isPending || providerQuery.data.provider === "mock"
                    }
                    onClick={() => switchMutation.mutate("mock")}
                    className={`flex items-start justify-between rounded-lg border p-3 text-left transition-colors ${
                      providerQuery.data.provider === "mock"
                        ? "border-amber-400 bg-amber-50/70"
                        : "border-slate-200 bg-white hover:border-slate-400"
                    } disabled:cursor-not-allowed disabled:opacity-80`}
                  >
                    <div>
                      <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                        <WifiOff className="h-3.5 w-3.5 text-amber-600" />
                        <span>Mock (Offline Mode)</span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-600">
                        Deterministic simulated responses without credentials or internet.
                      </p>
                    </div>
                    {providerQuery.data.provider === "mock" && (
                      <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                        <CheckCircle2 className="h-3 w-3" />
                        Active
                      </span>
                    )}
                  </button>

                  <button
                    type="button"
                    disabled={
                      switchMutation.isPending || providerQuery.data.provider === "groq"
                    }
                    onClick={() => switchMutation.mutate("groq")}
                    className={`flex items-start justify-between rounded-lg border p-3 text-left transition-colors ${
                      providerQuery.data.provider === "groq"
                        ? "border-teal-500 bg-teal-50/70"
                        : "border-slate-200 bg-white hover:border-slate-400"
                    } disabled:cursor-not-allowed disabled:opacity-80`}
                  >
                    <div>
                      <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                        <Cpu className="h-3.5 w-3.5 text-teal-600" />
                        <span>Groq (Real LLM Mode)</span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-600">
                        Validates server-side GROQ_API_KEY before activating live LLM calls.
                      </p>
                    </div>
                    {providerQuery.data.provider === "groq" && (
                      <span className="inline-flex items-center gap-1 rounded bg-teal-100 px-1.5 py-0.5 text-[10px] font-semibold text-teal-900">
                        <CheckCircle2 className="h-3 w-3" />
                        Active
                      </span>
                    )}
                  </button>
                </div>

                {switchMutation.isPending && (
                  <p className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-sky-700">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    <span>Validating provider configuration and applying switch...</span>
                  </p>
                )}
              </div>

              {!providerQuery.data.groq_configured && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                  <p className="font-semibold text-slate-900">Enabling Groq LLM Provider</p>
                  <p className="mt-1">
                    Set <code className="font-mono">GROQ_API_KEY</code> (and optionally{" "}
                    <code className="font-mono">GROQ_MODEL</code>) in the untracked{" "}
                    <code className="font-mono">backend/.env</code> file, then switch to Groq
                    above. Send only synthetic or governance-approved data to external
                    providers.
                  </p>
                </div>
              )}
            </div>
          ) : null}
        </Card>

        <Card title="Application & Database Health">
          {healthQuery.isLoading ? (
            <LoadingState label="Checking health endpoint..." />
          ) : healthQuery.error ? (
            <AlertBanner variant="error">{getErrorMessage(healthQuery.error)}</AlertBanner>
          ) : healthQuery.data ? (
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between border-b border-slate-100 py-1.5">
                <dt className="text-slate-500">Application Status</dt>
                <dd className="font-semibold text-emerald-700">
                  {healthQuery.data.application_status}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-100 py-1.5">
                <dt className="text-slate-500">Database Connectivity</dt>
                <dd className="font-semibold text-slate-900">
                  {healthQuery.data.database.status} (
                  {healthQuery.data.database.connected ? "Connected" : "Disconnected"})
                </dd>
              </div>
              {healthQuery.data.database.error && (
                <p className="text-rose-600">{healthQuery.data.database.error}</p>
              )}
            </dl>
          ) : null}
        </Card>
      </div>

      <Card title="Upsert Configurable System Setting">
        <form
          onSubmit={form.handleSubmit((vals) => saveMutation.mutate(vals))}
          className="grid gap-4 sm:grid-cols-3"
        >
          <div>
            <label className="block text-xs font-medium text-slate-700">Key *</label>
            <input
              type="text"
              {...form.register("key")}
              placeholder="jurisdiction"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {form.formState.errors.key && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.key.message}
              </p>
            )}
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Value *</label>
            <input
              type="text"
              {...form.register("value")}
              placeholder="campus_pilot"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            {form.formState.errors.value && (
              <p className="mt-1 text-xs text-rose-600">
                {form.formState.errors.value.message}
              </p>
            )}
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              Description (Optional)
            </label>
            <input
              type="text"
              {...form.register("description")}
              placeholder="Configured operational jurisdiction scope"
              className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-3">
            <button
              type="submit"
              disabled={saveMutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              <Save className="h-4 w-4" />
              <span>Save Setting</span>
            </button>
          </div>
        </form>
      </Card>

      <Card title="Persisted System Settings">
        {settingsQuery.isLoading ? (
          <LoadingState label="Loading settings..." />
        ) : settingsQuery.error ? (
          <AlertBanner variant="error">{getErrorMessage(settingsQuery.error)}</AlertBanner>
        ) : (settingsQuery.data?.length ?? 0) === 0 ? (
          <EmptyState
            title="No Custom Settings Stored"
            description="Add configurable parameters such as jurisdiction or organization_type above."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead>
                <tr className="text-left font-semibold uppercase text-slate-500">
                  <th className="py-2 pr-4">Key</th>
                  <th className="py-2 pr-4">Value</th>
                  <th className="py-2 pr-4">Description</th>
                  <th className="py-2">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(settingsQuery.data ?? []).map((item) => (
                  <tr key={item.key}>
                    <td className="py-2 pr-4 font-mono font-semibold text-slate-900">
                      {item.key}
                    </td>
                    <td className="py-2 pr-4 text-slate-800">{item.value}</td>
                    <td className="py-2 pr-4 text-slate-600">
                      {item.description || "—"}
                    </td>
                    <td className="py-2 text-slate-500">
                      {formatDateTime(item.updated_at)}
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
