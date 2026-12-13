import { apiRequest } from "./client";
import type { IncidentDetail } from "../types/incident";
import type {
  HumanReviewCreatePayload,
  HumanReviewRecord,
  ReviewQueueItem,
} from "../types/review";

export interface ReviewDecisionResult {
  review: HumanReviewRecord;
  incident: IncidentDetail;
}

export async function listReviewQueue(): Promise<ReviewQueueItem[]> {
  return apiRequest<ReviewQueueItem[]>("/api/reviews/queue");
}

export async function getReviewDetail(incidentRef: string): Promise<ReviewQueueItem> {
  return apiRequest<ReviewQueueItem>(`/api/reviews/${encodeURIComponent(incidentRef)}`);
}

export async function getReviewHistory(incidentRef: string): Promise<HumanReviewRecord[]> {
  return apiRequest<HumanReviewRecord[]>(
    `/api/reviews/${encodeURIComponent(incidentRef)}/history`
  );
}

export async function submitReviewDecision(
  incidentRef: string,
  payload: HumanReviewCreatePayload
): Promise<ReviewDecisionResult> {
  return apiRequest<ReviewDecisionResult>(
    `/api/reviews/${encodeURIComponent(incidentRef)}/decide`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}
