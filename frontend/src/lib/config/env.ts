/**
 * Environment configuration module.
 *
 * Centralises access to environment variables so the rest of the app
 * never reads process.env directly.
 */

/** Application environment */
export type AppEnv = "local" | "staging" | "production";

export const env = {
  /** Backend API base URL (no trailing slash) */
  apiBaseUrl: (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000").replace(/\/+$/, ""),

  /** Current environment label */
  appEnv: (process.env.NEXT_PUBLIC_APP_ENV ?? "local") as AppEnv,

  /** Display name shown in UI chrome */
  appName: process.env.NEXT_PUBLIC_APP_NAME ?? "PayrollSaaS",

  /** True when running in a browser (not during SSR / build) */
  isBrowser: typeof window !== "undefined",

  /** True only in local development */
  get isLocal(): boolean {
    return this.appEnv === "local";
  },

  /** True only in production */
  get isProduction(): boolean {
    return this.appEnv === "production";
  },
} as const;
