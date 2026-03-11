"use client";

/**
 * Auth context — provides current user state and auth actions
 * to the entire app via React context.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useReducer,
  type ReactNode,
} from "react";
import { api, ApiError } from "@/lib/api/client";
import { tokenStore } from "@/lib/auth/tokens";
import type { AuthUser, LoginResponse } from "@/lib/types";

// ------------------------------------------------------------------ State

interface AuthState {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
}

type AuthAction =
  | { type: "SET_USER"; user: AuthUser }
  | { type: "CLEAR" }
  | { type: "SET_LOADING"; loading: boolean };

function authReducer(state: AuthState, action: AuthAction): AuthState {
  switch (action.type) {
    case "SET_USER":
      return { user: action.user, isLoading: false, isAuthenticated: true };
    case "CLEAR":
      return { user: null, isLoading: false, isAuthenticated: false };
    case "SET_LOADING":
      return { ...state, isLoading: action.loading };
  }
}

// ------------------------------------------------------------------ Context

interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

// ------------------------------------------------------------------ Provider

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(authReducer, {
    user: null,
    isLoading: true,
    isAuthenticated: false,
  });

  // Bootstrap: check stored tokens on mount and fetch user profile
  const refreshUser = useCallback(async () => {
    if (!tokenStore.hasTokens()) {
      dispatch({ type: "CLEAR" });
      return;
    }
    try {
      const user = await api.get<AuthUser>("/api/v1/auth/me/");
      dispatch({ type: "SET_USER", user });
    } catch {
      tokenStore.clear();
      dispatch({ type: "CLEAR" });
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    dispatch({ type: "SET_LOADING", loading: true });
    try {
      const data = await api.post<LoginResponse>("/api/v1/auth/login/", {
        body: { email, password },
        skipAuth: true,
      });
      tokenStore.setTokens(data.access, data.refresh);
      dispatch({ type: "SET_USER", user: data.user });
    } catch (err) {
      dispatch({ type: "SET_LOADING", loading: false });
      throw err;
    }
  }, []);

  const logout = useCallback(async () => {
    const refresh = tokenStore.getRefresh();
    try {
      if (refresh) {
        await api.post("/api/v1/auth/logout/", { body: { refresh } });
      }
    } catch {
      // Ignore errors during logout
    } finally {
      tokenStore.clear();
      dispatch({ type: "CLEAR" });
    }
  }, []);

  return (
    <AuthContext value={{ ...state, login, logout, refreshUser }}>
      {children}
    </AuthContext>
  );
}

// ------------------------------------------------------------------ Hook

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
