import { apiRequest } from "./client";
import type {
  ActivityTimelineEntry,
  IncidentCreatePayload,
  IncidentDetail,
  IncidentSummary,
  IncidentUpdatePayload,
  IncidentWorkflowsResponse,
  PipelineRunResult,
  SubmitIncidentResult,
} from "../types/incident";

export interface IncidentListResponse {
  items: IncidentSummary[];
  total: number;
}

export interface SubmitIncidentOptions {
  pause_on_needs_info?: boolean;
  scenario_hint?: string | null;
}

export async function listIncidents(params?: {
  status_filter?: string;
  limit?: number;
  offset?: number;
}): Promise<IncidentListResponse> {
  const query = new URLSearchParams();
  if (params?.status_filter) query.set("status_filter", params.status_filter);
  if (params?.limit !== undefined) query.set("limit", String(params.limit));
  if (params?.offset !== undefined) query.set("offset", String(params.offset));
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return apiRequest<IncidentListResponse>(`/api/incidents${suffix}`);
}

export async function createIncident(payload: IncidentCreatePayload): Promise<IncidentDetail> {
  return apiRequest<IncidentDetail>("/api/incidents", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getIncident(incidentRef: string): Promise<IncidentDetail> {
  return apiRequest<IncidentDetail>(`/api/incidents/${encodeURIComponent(incidentRef)}`);
}

export async function updateIncident(
  incidentRef: string,
  payload: IncidentUpdatePayload
): Promise<IncidentDetail> {
  return apiRequest<IncidentDetail>(`/api/incidents/${encodeURIComponent(incidentRef)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function submitIncident(
  incidentRef: string,
  options?: SubmitIncidentOptions
): Promise<SubmitIncidentResult> {
  return apiRequest<SubmitIncidentResult>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/submit`,
    {
      method: "POST",
      body: JSON.stringify(options ?? { pause_on_needs_info: true }),
    }
  );
}

export async function runIncidentWorkflow(
  incidentRef: string,
  options?: SubmitIncidentOptions
): Promise<SubmitIncidentResult> {
  return apiRequest<SubmitIncidentResult>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/run-workflow`,
    {
      method: "POST",
      body: JSON.stringify(options ?? { pause_on_needs_info: true }),
    }
  );
}

export async function getIncidentWorkflows(
  incidentRef: string
): Promise<IncidentWorkflowsResponse> {
  return apiRequest<IncidentWorkflowsResponse>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/workflows`
  );
}

export async function getIncidentTimeline(
  incidentRef: string
): Promise<ActivityTimelineEntry[]> {
  return apiRequest<ActivityTimelineEntry[]>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/timeline`
  );
}

export async function finalizeIncident(incidentRef: string): Promise<IncidentDetail> {
  return apiRequest<IncidentDetail>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/finalize`,
    { method: "POST" }
  );
}

export async function closeIncident(incidentRef: string): Promise<IncidentDetail> {
  return apiRequest<IncidentDetail>(
    `/api/incidents/${encodeURIComponent(incidentRef)}/close`,
    { method: "POST" }
  );
}

export async function runSyntheticAgentPipeline(
  payload: IncidentCreatePayload
): Promise<PipelineRunResult> {
  return apiRequest<PipelineRunResult>("/api/agents/run-synthetic", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getWorkflowByTraceId(traceId: string): Promise<Record<string, unknown>> {
  return apiRequest<Record<string, unknown>>(
    `/api/agents/workflows/${encodeURIComponent(traceId)}`
  );
}
