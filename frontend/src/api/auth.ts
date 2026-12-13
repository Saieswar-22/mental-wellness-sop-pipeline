import { apiRequest } from "./client";
import type { MeResponse, TokenResponse } from "../types/auth";

export interface HealthResponse {
  application_status: string;
  llm_provider: string;
  database: {
    status: string;
    connected: boolean;
    error?: string | null;
  };
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  return apiRequest<TokenResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function fetchMe(): Promise<MeResponse> {
  return apiRequest<MeResponse>("/api/auth/me");
}

export async function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health");
}
