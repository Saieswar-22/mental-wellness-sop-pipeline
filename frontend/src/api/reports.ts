import { apiRequest } from "./client";
import type { ReportsSummary } from "../types/audit";

export async function getReportsSummary(): Promise<ReportsSummary> {
  return apiRequest<ReportsSummary>("/api/reports/summary");
}
