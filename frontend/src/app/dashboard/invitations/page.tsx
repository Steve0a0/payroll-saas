"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth/context";
import { api } from "@/lib/api/client";

import { Button } from "@/components/ui/button";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { InviteUrlBanner } from "@/components/InviteUrlBanner";
import {
  Loader2,
  RefreshCw,
  XCircle,
  Mail,
  Send,
  ChevronDown,
  ListFilter,
} from "lucide-react";
import type { Invitation, PaginatedResponse } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { toast } from "sonner";

/* ------------------------------------------------------------------ */
/*  Status badge                                                      */
/* ------------------------------------------------------------------ */
function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pending:   "bg-amber-50 text-amber-700 ring-amber-200",
    accepted:  "bg-emerald-50 text-emerald-700 ring-emerald-200",
    expired:   "bg-zinc-50 text-zinc-500 ring-zinc-200",
    cancelled: "bg-zinc-50 text-zinc-500 ring-zinc-200",
    revoked:   "bg-red-50 text-red-600 ring-red-200",
  };
  const s = styles[status] ?? styles.expired;
  return (
    <span className={`inline-block rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${s}`}>
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/*  Counter tab button                                                */
/* ------------------------------------------------------------------ */
function CounterTab({
  label,
  count,
  active,
  onClick,
}: {
  label: string;
  count: number;
  active: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`relative px-3 py-2 text-sm font-medium transition-colors whitespace-nowrap ${
        active
          ? "text-foreground after:absolute after:inset-x-0 after:bottom-0 after:h-0.5 after:bg-primary after:rounded-full"
          : "text-muted-foreground hover:text-foreground"
      }`}
    >
      {label}
      <span
        className={`ml-1.5 inline-flex min-w-[18px] items-center justify-center rounded-full px-1 py-px text-[11px] font-semibold leading-none ${
          active ? "bg-primary/10 text-primary" : "bg-muted text-muted-foreground"
        }`}
      >
        {count}
      </span>
    </button>
  );
}

/* ------------------------------------------------------------------ */
/*  Main content                                                      */
/* ------------------------------------------------------------------ */
function InvitationsContent() {
  const { user } = useAuth();
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [lastInviteUrl, setLastInviteUrl] = useState("");

  const isAdmin = user?.role_code === "company_admin";

  const fetchInvitations = useCallback(async () => {
    setLoading(true);
    try {
      // Always fetch all so we can count tabs; filter client-side
      const data = await api.get<PaginatedResponse<Invitation>>(
        "/api/v1/company/invitations/"
      );
      setInvitations(data.results);
    } catch {
      toast.error("Failed to load invitations");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchInvitations();
  }, [fetchInvitations]);

  const handleResend = async (id: string) => {
    try {
      const res = await api.post(`/api/v1/company/invitations/${id}/resend/`);
      const data = res as Record<string, unknown>;
      const acceptUrl = data?.accept_url as string | undefined;
      if (acceptUrl) setLastInviteUrl(acceptUrl);
      toast.success("Invitation resent");
      fetchInvitations();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to resend invitation.");
      toast.error(msg);
    }
  };

  const handleRevoke = async (id: string) => {
    if (!confirm("Revoke this invitation?")) return;
    try {
      await api.post(`/api/v1/company/invitations/${id}/revoke/`);
      toast.success("Invitation revoked");
      fetchInvitations();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to revoke invitation.");
      toast.error(msg);
    }
  };

  // Counts
  const counts = {
    all: invitations.length,
    pending: invitations.filter((i) => i.status === "pending").length,
    accepted: invitations.filter((i) => i.status === "accepted").length,
    expired: invitations.filter((i) => i.status === "expired").length,
    cancelled: invitations.filter((i) => i.status === "cancelled").length,
    revoked: invitations.filter((i) => i.status === "revoked").length,
  };

  // Client-side filter
  const filtered = statusFilter
    ? invitations.filter((i) => i.status === statusFilter)
    : invitations;

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  };

  const timeAgo = (iso: string) => {
    const diff = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    if (days < 7) return `${days}d ago`;
    return formatDate(iso);
  };

  return (
      <div className="space-y-4">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Invitations</h1>
          <p className="text-sm text-muted-foreground mt-0.5">
            Track and manage team invitations
          </p>
        </div>

        {/* Invite URL Banner (dev) */}
        {lastInviteUrl && (
          <InviteUrlBanner url={lastInviteUrl} label="Resent Invite URL" onDismiss={() => setLastInviteUrl("")} />
        )}

        {/* Tabs + table wrapper */}
        <div className="rounded-lg border bg-card">
          {/* Tab bar */}
          <div className="flex items-center gap-1 border-b px-4 overflow-x-auto">
            <CounterTab label="All" count={counts.all} active={statusFilter === ""} onClick={() => setStatusFilter("")} />
            <CounterTab label="Pending" count={counts.pending} active={statusFilter === "pending"} onClick={() => setStatusFilter("pending")} />
            <CounterTab label="Accepted" count={counts.accepted} active={statusFilter === "accepted"} onClick={() => setStatusFilter("accepted")} />
            <CounterTab label="Expired" count={counts.expired} active={statusFilter === "expired"} onClick={() => setStatusFilter("expired")} />
            <CounterTab label="Cancelled" count={counts.cancelled} active={statusFilter === "cancelled"} onClick={() => setStatusFilter("cancelled")} />
            <CounterTab label="Revoked" count={counts.revoked} active={statusFilter === "revoked"} onClick={() => setStatusFilter("revoked")} />
          </div>

          {/* Table */}
          {loading ? (
            <div className="flex justify-center py-16">
              <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            </div>
          ) : filtered.length === 0 ? (
            <div className="flex flex-col items-center gap-2 py-16 text-center">
              <Send className="h-8 w-8 text-muted-foreground/40" />
              <p className="text-sm text-muted-foreground">
                {statusFilter ? `No ${statusFilter} invitations` : "No invitations yet"}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b bg-muted/40">
                    <th className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">Recipient</th>
                    <th className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">Role</th>
                    <th className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">Status</th>
                    <th className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">Sent</th>
                    <th className="px-4 py-2.5 text-left text-xs font-medium text-muted-foreground">Expires</th>
                    {isAdmin && (
                      <th className="px-4 py-2.5 text-right text-xs font-medium text-muted-foreground">Actions</th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {filtered.map((inv) => (
                    <tr key={inv.id} className="transition-colors hover:bg-muted/30">
                      <td className="px-4 py-3">
                        <div>
                          <span className="font-medium text-foreground text-sm">{inv.email}</span>
                          {inv.invited_by_email && (
                            <p className="text-xs text-muted-foreground mt-0.5">
                              by {inv.invited_by_email}
                            </p>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-sm text-foreground">
                        {inv.role_name ?? "—"}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={inv.status} />
                      </td>
                      <td className="px-4 py-3 text-sm text-muted-foreground">
                        {timeAgo(inv.created_at)}
                      </td>
                      <td className="px-4 py-3 text-sm text-muted-foreground">
                        {formatDate(inv.expires_at)}
                      </td>
                      {isAdmin && (
                        <td className="px-4 py-3 text-right">
                          {inv.status === "pending" && (
                            <div className="flex items-center justify-end gap-1">
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleResend(inv.id)}
                                title="Resend"
                                className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-primary"
                              >
                                <RefreshCw className="h-3.5 w-3.5" />
                                Resend
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleRevoke(inv.id)}
                                title="Revoke"
                                className="h-7 gap-1.5 px-2 text-xs text-muted-foreground hover:text-red-600"
                              >
                                <XCircle className="h-3.5 w-3.5" />
                                Revoke
                              </Button>
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
  );
}

export default function InvitationsPage() {
  return <InvitationsContent />;
}
