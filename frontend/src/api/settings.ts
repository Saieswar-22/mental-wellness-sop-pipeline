import { apiRequest } from "./client";
import type { ProviderStatus, SystemSetting } from "../types/auth";
import type { ProviderMode } from "../types/common";

export async function getProviderStatus(): Promise<ProviderStatus> {
  return apiRequest<ProviderStatus>("/api/settings/provider-status");
}

export async function switchProvider(provider: ProviderMode): Promise<ProviderStatus> {
  return apiRequest<ProviderStatus>("/api/settings/provider", {
    method: "PUT",
    body: JSON.stringify({ provider }),
  });
}

export async function listSystemSettings(): Promise<SystemSetting[]> {
  return apiRequest<SystemSetting[]>("/api/settings");
}

export async function upsertSystemSetting(
  key: string,
  value: string,
  description?: string
): Promise<SystemSetting> {
  return apiRequest<SystemSetting>(`/api/settings/${encodeURIComponent(key)}`, {
    method: "PUT",
    body: JSON.stringify({ value, description }),
  });
}
