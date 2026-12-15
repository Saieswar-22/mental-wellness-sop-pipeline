import type { ProviderMode, RoleName } from "./common";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: RoleName;
  is_active: boolean;
  must_change_password?: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  role: RoleName;
  must_change_password?: boolean;
}

export interface MeResponse {
  user: UserProfile;
  permissions: string[];
}

export interface ProviderStatus {
  provider: ProviderMode;
  model: string;
  is_simulated: boolean;
  groq_configured: boolean;
}

export interface SystemSetting {
  key: string;
  value: string;
  description?: string | null;
  updated_by_id?: string | null;
  updated_at: string;
}
