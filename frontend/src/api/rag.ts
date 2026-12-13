import { apiRequest } from "./client";
import type {
  RAGErrorsResponse,
  RAGIndexStatus,
  RAGIntegrityReport,
  SOPIndexJob,
} from "../types/rag";

export async function getRagStatus(): Promise<RAGIndexStatus> {
  return apiRequest<RAGIndexStatus>("/api/rag/status");
}

export async function triggerRagIndex(sopVersionId?: string): Promise<SOPIndexJob> {
  return apiRequest<SOPIndexJob>("/api/rag/index", {
    method: "POST",
    body: JSON.stringify(sopVersionId ? { sop_version_id: sopVersionId } : {}),
  });
}

export async function rebuildRagIndex(): Promise<SOPIndexJob> {
  return apiRequest<SOPIndexJob>("/api/rag/rebuild", {
    method: "POST",
  });
}

export async function listRagJobs(limit = 30): Promise<SOPIndexJob[]> {
  return apiRequest<SOPIndexJob[]>(`/api/rag/jobs?limit=${limit}`);
}

export async function getRagErrors(): Promise<RAGErrorsResponse> {
  return apiRequest<RAGErrorsResponse>("/api/rag/errors");
}

export async function verifyRagIntegrity(): Promise<RAGIntegrityReport> {
  return apiRequest<RAGIntegrityReport>("/api/rag/verify");
}
