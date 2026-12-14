import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchMe, login as apiLogin } from "../api/auth";
import { getStoredToken, registerUnauthorizedHandler, setStoredToken } from "../api/client";
import { getProviderStatus } from "../api/settings";
import type { ProviderStatus, UserProfile } from "../types/auth";

interface AuthContextValue {
  user: UserProfile | null;
  permissions: string[];
  providerStatus: ProviderStatus | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshSession: () => Promise<void>;
  refreshProviderStatus: (nextStatus?: ProviderStatus) => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [providerStatus, setProviderStatus] = useState<ProviderStatus | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(Boolean(getStoredToken()));

  const clearSession = useCallback(() => {
    setStoredToken(null);
    setUser(null);
    setPermissions([]);
    setProviderStatus(null);
    setIsLoading(false);
  }, []);

  const refreshSession = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      clearSession();
      return;
    }
    setIsLoading(true);
    try {
      const me = await fetchMe();
      setUser(me.user);
      setPermissions(me.permissions);
      try {
        const status = await getProviderStatus();
        setProviderStatus(status);
      } catch {
        setProviderStatus(null);
      }
    } catch {
      clearSession();
    } finally {
      setIsLoading(false);
    }
  }, [clearSession]);

  useEffect(() => {
    registerUnauthorizedHandler(clearSession);
    return () => registerUnauthorizedHandler(null);
  }, [clearSession]);

  useEffect(() => {
    if (getStoredToken()) {
      void refreshSession();
    }
  }, [refreshSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const tokenRes = await apiLogin(email, password);
      setStoredToken(tokenRes.access_token);
      await refreshSession();
    },
    [refreshSession]
  );

  const refreshProviderStatus = useCallback(
    async (nextStatus?: ProviderStatus) => {
      if (nextStatus) {
        setProviderStatus(nextStatus);
        return;
      }
      if (!getStoredToken()) {
        setProviderStatus(null);
        return;
      }
      try {
        const status = await getProviderStatus();
        setProviderStatus(status);
      } catch {
        setProviderStatus(null);
      }
    },
    []
  );

  const hasPermission = useCallback(
    (permission: string) => permissions.includes(permission),
    [permissions]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        permissions,
        providerStatus,
        isLoading,
        isAuthenticated: Boolean(user),
        login,
        logout: clearSession,
        refreshSession,
        refreshProviderStatus,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
