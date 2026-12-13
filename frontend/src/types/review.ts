import type { ReviewDecision } from "./common";
import type { IncidentDetail, ProposedResponseDetail } from "./incident";

export interface HumanReviewCreatePayload {
  decision: ReviewDecision;
  rationale: string;
  review_notes?: string | null;
}

export interface HumanReviewRecord {
  id: string;
  incident_id: string;
  proposed_response_id: string;
  reviewer_id: string;
  reviewer_email?: string | null;
  decision: ReviewDecision;
  rationale: string;
  review_notes?: string | null;
  decided_at: string;
}

export interface ReviewQueueItem {
  incident: IncidentDetail;
  proposed_response: ProposedResponseDetail;
  review_history: HumanReviewRecord[];
}
