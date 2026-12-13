import { apiRequest } from "./client";
import type { AuditEvent } from "../types/audit";

export async function listAuditEvents(params?: {
  limit?: number;
  offset?: number;
  action?: string;
  entity_type?: string;
}): Promise<AuditEvent[]> {
  const query = new URLSearchParams();
  if (params?.limit !== undefined) query.set("limit", String(params.limit));
  if (params?.offset !== undefined) query.set("offset", String(params.offset));
  if (params?.action) query.set("action", params.action);
  if (params?.entity_type) query.set("entity_type", params.entity_type);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<AuditEvent[]>(`/api/audit${suffix}`);
}
