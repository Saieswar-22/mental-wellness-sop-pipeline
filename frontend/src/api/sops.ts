import { apiDownloadBlob, apiRequest } from "./client";
import type {
  SOPCreatePayload,
  SOPReferenceCreatePayload,
  SOPReferenceItem,
  SOPSectionData,
  SOPSummary,
  SOPVersionCreatePayload,
  SOPVersionDetail,
} from "../types/sop";

export interface PublishedSOPListResponse {
  items: SOPVersionDetail[];
  scope: string;
}

export interface AllSOPListResponse {
  items: SOPSummary[];
  scope: string;
}

export interface SOPVersionHistoryResponse {
  sop_id: string;
  sop_code: string;
  title: string;
  owner_department: string;
  is_archived: boolean;
  versions: SOPVersionDetail[];
}

export async function listPublishedSops(): Promise<PublishedSOPListResponse> {
  return apiRequest<PublishedSOPListResponse>("/api/sops");
}

export async function listAllSopVersions(): Promise<AllSOPListResponse> {
  return apiRequest<AllSOPListResponse>("/api/sops/all-versions");
}

export async function getSopVersionHistory(
  sopRef: string
): Promise<SOPVersionHistoryResponse> {
  return apiRequest<SOPVersionHistoryResponse>(
    `/api/sops/${encodeURIComponent(sopRef)}/versions`
  );
}

export async function getSopDetail(sopRef: string): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}`);
}

export async function getSopVersionDetail(versionId: string): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(
    `/api/sop-versions/${encodeURIComponent(versionId)}`
  );
}

export async function createSop(payload: SOPCreatePayload): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>("/api/sops", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function editSopOrBranchDraft(
  sopRef: string,
  payload: SOPVersionCreatePayload
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function createSopVersion(
  sopRef: string,
  payload: SOPVersionCreatePayload
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(
    `/api/sops/${encodeURIComponent(sopRef)}/versions`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function updateSopVersionSections(
  versionId: string,
  sections: SOPSectionData[]
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(
    `/api/sop-versions/${encodeURIComponent(versionId)}/sections`,
    {
      method: "PUT",
      body: JSON.stringify(sections),
    }
  );
}

export async function addSopReference(
  versionId: string,
  payload: SOPReferenceCreatePayload
): Promise<SOPReferenceItem> {
  return apiRequest<SOPReferenceItem>(
    `/api/sop-references/${encodeURIComponent(versionId)}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function deleteSopReference(refId: string): Promise<{ status: string }> {
  return apiRequest<{ status: string }>(
    `/api/sop-references/${encodeURIComponent(refId)}`,
    {
      method: "DELETE",
    }
  );
}

export async function submitSopForReview(
  sopRef: string,
  comment: string
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}/review`, {
    method: "POST",
    body: JSON.stringify({ target_status: "review", comment }),
  });
}

export async function approveSop(
  sopRef: string,
  targetStatus: "approved" | "draft",
  comment: string
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}/approve`, {
    method: "POST",
    body: JSON.stringify({ target_status: targetStatus, comment }),
  });
}

export async function publishSop(
  sopRef: string,
  comment: string
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}/publish`, {
    method: "POST",
    body: JSON.stringify({ target_status: "published", comment }),
  });
}

export async function archiveSop(
  sopRef: string,
  comment: string
): Promise<SOPVersionDetail> {
  return apiRequest<SOPVersionDetail>(`/api/sops/${encodeURIComponent(sopRef)}/archive`, {
    method: "POST",
    body: JSON.stringify({ target_status: "archived", comment }),
  });
}

export async function exportSopPdf(sopRef: string, versionId?: string): Promise<Blob> {
  const query = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
  return apiDownloadBlob(`/api/sops/${encodeURIComponent(sopRef)}/export-pdf${query}`);
}
