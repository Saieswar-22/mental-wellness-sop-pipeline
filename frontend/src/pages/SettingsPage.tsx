import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { fetchHealth } from "../api/auth";
import {
  getProviderStatus,
  listSystemSettings,
  upsertSystemSetting,
} from "../api/settings";
import { AlertBanner } from "../components/ui/AlertBanner";
import { Card } from "../components/ui/Card";
import { EmptyState, LoadingState } from "../components/ui/EmptyState";
import { ProviderBadge } from "../components/ui/ProviderBadge";
import { formatDateTime, getErrorMessage } from "../utils/format";
import { settingUpdateSchema, type SettingUpdateFormValues } from "../validation/admin";

export function SettingsPage() {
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
