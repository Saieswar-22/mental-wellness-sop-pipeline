import { apiRequest } from "./client";
import type { UserProfile } from "../types/auth";
import type { RoleName } from "../types/common";

export interface UserCreatePayload {
  email: string;
  full_name: string;
  password: string;
  role: RoleName;
}

export interface UserUpdatePayload {
  role?: RoleName;
  is_active?: boolean;
}

export async function listUsers(limit = 100, offset = 0): Promise<UserProfile[]> {
  return apiRequest<UserProfile[]>(`/api/users?limit=${limit}&offset=${offset}`);
}

export async function createUser(payload: UserCreatePayload): Promise<UserProfile> {
  return apiRequest<UserProfile>("/api/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateUser(
  userId: string,
  payload: UserUpdatePayload
): Promise<UserProfile> {
  return apiRequest<UserProfile>(`/api/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
