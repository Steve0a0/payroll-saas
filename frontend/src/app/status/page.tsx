"use client";

import { useCallback, useEffect, useReducer } from "react";
import { env } from "@/lib/config/env";
import { api, ApiError } from "@/lib/api/client";
import type { HealthReadyResponse, SystemVersionResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { RefreshCw } from "lucide-react";

type CheckStatus = "loading" | "ok" | "error" | "degraded";

interface ServiceCheck {
  name: string;
  status: CheckStatus;
  detail?: string;
  responseTime?: number;
}

interface State {
  checks: ServiceCheck[];
  version: SystemVersionResponse | null;
  lastChecked: string;
}

type Action =
  | { type: "START_CHECKS" }
  | { type: "FINISH_CHECKS"; checks: ServiceCheck[]; version: SystemVersionResponse | null };

const initialChecks: ServiceCheck[] = [
  { name: "Backend API", status: "loading" },
  { name: "Database", status: "loading" },
  { name: "Redis", status: "loading" },
  { name: "Celery Workers", status: "loading" },
];

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "START_CHECKS":
      return { ...state, checks: initialChecks.map((c) => ({ ...c, status: "loading" as const })) };
    case "FINISH_CHECKS":
      return {
        checks: action.checks,
        version: action.version ?? state.version,
        lastChecked: new Date().toLocaleTimeString(),
      };
  }
}

function StatusDot({ status }: { status: CheckStatus }) {
  const colors: Record<CheckStatus, string> = {
    loading: "bg-muted-foreground animate-pulse",
    ok: "bg-green-500",
    degraded: "bg-yellow-500",
    error: "bg-destructive",
  };
  return <span className={`inline-block h-3 w-3 rounded-full ${colors[status]}`} />;
}

function statusBadgeVariant(
  status: CheckStatus,
): "default" | "secondary" | "destructive" | "outline" {
  switch (status) {
    case "ok":
      return "default";
    case "degraded":
      return "secondary";
    case "error":
      return "destructive";
    default:
      return "outline";
  }
}

async function fetchStatus(): Promise<{ checks: ServiceCheck[]; version: SystemVersionResponse | null }> {
  const updated: ServiceCheck[] = [];
  let version: SystemVersionResponse | null = null;

  // --- Backend API reachability ---
  try {
    version = await api.get<SystemVersionResponse>("/api/v1/system/version/");
    updated.push({ name: "Backend API", status: "ok", detail: `v${version.version}` });
  } catch (err) {
    const msg = err instanceof ApiError ? `HTTP ${err.status}` : "Unreachable";
    updated.push({ name: "Backend API", status: "error", detail: msg });
  }

  // --- Health/ready (DB + Redis + Celery) ---
  try {
    const health = await api.get<HealthReadyResponse>("/health/ready/");

    const db = health.checks.database;
    updated.push({
      name: "Database",
      status: db.status === "ok" ? "ok" : "error",
      detail: db.detail ?? (db.response_time_ms !== undefined ? `${db.response_time_ms}ms` : undefined),
      responseTime: db.response_time_ms,
    });

    const redis = health.checks.redis;
    updated.push({
      name: "Redis",
      status: redis.status === "ok" ? "ok" : "error",
      detail: redis.detail ?? (redis.response_time_ms !== undefined ? `${redis.response_time_ms}ms` : undefined),
      responseTime: redis.response_time_ms,
    });

    const celery = health.checks.celery;
    if (celery) {
      updated.push({
        name: "Celery Workers",
        status: celery.status === "ok" ? "ok" : celery.status === "degraded" ? "degraded" : "error",
        detail: celery.detail ?? (celery.status === "ok" ? "Connected" : undefined),
      });
    } else {
      updated.push({ name: "Celery Workers", status: "degraded", detail: "Not reported" });
    }
  } catch (err) {
    console.error("[Status] Health check error:", err);
    if (!updated.find((c) => c.name === "Database")) {
      updated.push({ name: "Database", status: "error", detail: "Health check failed" });
    }
    if (!updated.find((c) => c.name === "Redis")) {
      updated.push({ name: "Redis", status: "error", detail: "Health check failed" });
    }
    if (!updated.find((c) => c.name === "Celery Workers")) {
      updated.push({ name: "Celery Workers", status: "error", detail: "Health check failed" });
    }
  }

  return { checks: updated, version };
}

export default function SystemStatusPage() {
  const [state, dispatch] = useReducer(reducer, {
    checks: initialChecks,
    version: null,
    lastChecked: "",
  });

  const runChecks = useCallback(async () => {
    dispatch({ type: "START_CHECKS" });
    const result = await fetchStatus();
    dispatch({ type: "FINISH_CHECKS", checks: result.checks, version: result.version });
  }, []);

  useEffect(() => {
    runChecks();
  }, [runChecks]);

  const overallStatus = state.checks.every((c) => c.status === "ok")
    ? "All systems operational"
    : state.checks.some((c) => c.status === "error")
      ? "System issues detected"
      : state.checks.some((c) => c.status === "loading")
        ? "Checking..."
        : "Partial degradation";

  const overallOk = state.checks.every((c) => c.status === "ok");

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-16">
      <div className="w-full max-w-lg space-y-6">
        {/* Header */}
        <div className="text-center">
          <h1 className="text-3xl font-bold tracking-tight">
            System Status
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {env.appName} &middot;{" "}
            <Badge variant="secondary" className="font-mono text-xs">
              {env.appEnv}
            </Badge>
          </p>
        </div>

        {/* Overall status */}
        <Card>
          <CardContent className="text-center">
            <p className="text-lg font-semibold">
              {overallOk ? "✓ " : ""}{overallStatus}
            </p>
          </CardContent>
        </Card>

        {/* Service checks */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Services</CardTitle>
            <CardDescription>Real-time health of core infrastructure</CardDescription>
          </CardHeader>
          <CardContent className="space-y-0">
            {state.checks.map((check, i) => (
              <div key={check.name}>
                {i > 0 && <Separator className="my-3" />}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <StatusDot status={check.status} />
                    <span className="text-sm font-medium">
                      {check.name}
                    </span>
                  </div>
                  {check.status === "loading" ? (
                    <Badge variant="outline" className="text-xs">
                      Checking...
                    </Badge>
                  ) : check.detail ? (
                    <Badge variant={statusBadgeVariant(check.status)} className="text-xs">
                      {check.detail}
                    </Badge>
                  ) : null}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Footer info */}
        <div className="flex flex-col items-center gap-2 text-xs text-muted-foreground">
          {state.version && (
            <p>
              API: v{state.version.version} &middot; {state.version.env}
            </p>
          )}
          {state.lastChecked && <p>Last checked: {state.lastChecked}</p>}
          <Button variant="outline" size="sm" onClick={runChecks} className="mt-1">
            <RefreshCw className="h-3 w-3" />
            Re-check
          </Button>
        </div>
      </div>
    </div>
  );
}
