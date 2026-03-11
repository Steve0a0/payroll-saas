"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api/client";

import { CreateCompanyDialog } from "@/components/CreateCompanyDialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Card,
  CardContent,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { InviteUrlBanner } from "@/components/InviteUrlBanner";
import {
  Loader2,
  Plus,
  Search,
  Pause,
  Play,
  Ban,
  Mail,
  Building2,
  Globe,
  CheckCircle2,
  Clock,
  XCircle,
  MoreHorizontal,
  ChevronDown,
  ListFilter,
} from "lucide-react";
import type { Company, PaginatedResponse } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { toast } from "sonner";

/* ------------------------------------------------------------------ */
/*  Stat Card                                                         */
/* ------------------------------------------------------------------ */
function StatCard({
  icon,
  label,
  value,
  iconBg,
  iconColor,
}: {
  icon: React.ReactNode;
  label: string;
  value: string | number;
  iconBg: string;
  iconColor: string;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4 p-5">
        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${iconBg}`}>
          <span className={iconColor}>{icon}</span>
        </div>
        <div>
          <p className="text-2xl font-bold text-foreground">{value}</p>
          <p className="text-xs text-muted-foreground">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

/* ------------------------------------------------------------------ */
/*  Status dot + label                                                */
/* ------------------------------------------------------------------ */
function StatusPill({ status }: { status: string }) {
  const config: Record<string, { dot: string; bg: string; text: string }> = {
    active: { dot: "bg-emerald-500", bg: "bg-emerald-50", text: "text-emerald-700" },
    draft: { dot: "bg-amber-500", bg: "bg-amber-50", text: "text-amber-700" },
    suspended: { dot: "bg-orange-500", bg: "bg-orange-50", text: "text-orange-700" },
    disabled: { dot: "bg-red-500", bg: "bg-red-50", text: "text-red-700" },
  };
  const c = config[status] ?? { dot: "bg-gray-400", bg: "bg-gray-50", text: "text-gray-600" };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${c.bg} ${c.text}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${c.dot}`} />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/*  Company avatar                                                    */
/* ------------------------------------------------------------------ */
function CompanyAvatar({ name }: { name: string }) {
  const initials = name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
  return (
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary text-xs font-bold">
      {initials}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main content                                                      */
/* ------------------------------------------------------------------ */
function CompaniesContent() {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  // Create dialog
  const [showCreate, setShowCreate] = useState(false);

  // Invite admin dialog
  const [showInviteAdmin, setShowInviteAdmin] = useState(false);
  const [inviteCompany, setInviteCompany] = useState<Company | null>(null);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteLoading, setInviteLoading] = useState(false);
  const [lastInviteUrl, setLastInviteUrl] = useState("");

  const fetchCompanies = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;

      const data = await api.get<PaginatedResponse<Company>>(
        "/api/v1/platform-admin/companies/",
        { params }
      );
      setCompanies(data.results);
    } catch {
      toast.error("Failed to load companies");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter]);

  useEffect(() => {
    fetchCompanies();
  }, [fetchCompanies]);

  const handleSuspend = async (id: string) => {
    if (!confirm("Suspend this company?")) return;
    try {
      await api.post(`/api/v1/platform-admin/companies/${id}/suspend/`);
      toast.success("Company suspended");
      fetchCompanies();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to suspend company.");
      toast.error(msg);
    }
  };

  const handleReactivate = async (id: string) => {
    try {
      await api.post(`/api/v1/platform-admin/companies/${id}/reactivate/`);
      toast.success("Company reactivated");
      fetchCompanies();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to reactivate company.");
      toast.error(msg);
    }
  };

  const handleDisable = async (id: string) => {
    if (!confirm("Permanently disable this company? This cannot be undone.")) return;
    try {
      await api.post(`/api/v1/platform-admin/companies/${id}/disable/`);
      toast.success("Company disabled");
      fetchCompanies();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to disable company.");
      toast.error(msg);
    }
  };

  const handleInviteAdmin = async () => {
    if (!inviteCompany) return;
    setInviteLoading(true);
    try {
      const res = await api.post(
        `/api/v1/platform-admin/companies/${inviteCompany.id}/invite-admin/`,
        { body: { email: inviteEmail } }
      );
      const data = res as Record<string, unknown>;
      const acceptUrl = data?.accept_url as string | undefined;
      setShowInviteAdmin(false);
      setInviteEmail("");
      setInviteCompany(null);
      if (acceptUrl) setLastInviteUrl(acceptUrl);
      toast.success("Admin invitation sent");
    } catch (err) {
      if (err instanceof ApiError) {
        const msg = parseApiError(err.body, "Failed to send invitation.");
        toast.error(msg);
      }
    } finally {
      setInviteLoading(false);
    }
  };

  // Counts for stat cards
  const activeCount = companies.filter((c) => c.status === "active").length;
  const draftCount = companies.filter((c) => c.status === "draft").length;
  const suspendedCount = companies.filter((c) => c.status === "suspended").length;

  return (
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Companies</h1>
            <p className="text-sm text-muted-foreground">
              Manage tenant companies on the platform
            </p>
          </div>
          <Button onClick={() => setShowCreate(true)} className="gap-2">
            <Plus className="h-4 w-4" />
            Create Company
          </Button>
        </div>

        {/* Invite URL Banner (dev) */}
        {lastInviteUrl && (
          <InviteUrlBanner url={lastInviteUrl} label="Admin Invite URL" onDismiss={() => setLastInviteUrl("")} />
        )}

        {/* Stat Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={<Building2 className="h-5 w-5" />}
            label="Total Companies"
            value={companies.length}
            iconBg="bg-violet-100"
            iconColor="text-violet-600"
          />
          <StatCard
            icon={<CheckCircle2 className="h-5 w-5" />}
            label="Active"
            value={activeCount}
            iconBg="bg-emerald-100"
            iconColor="text-emerald-600"
          />
          <StatCard
            icon={<Clock className="h-5 w-5" />}
            label="Draft"
            value={draftCount}
            iconBg="bg-amber-100"
            iconColor="text-amber-600"
          />
          <StatCard
            icon={<Pause className="h-5 w-5" />}
            label="Suspended"
            value={suspendedCount}
            iconBg="bg-orange-100"
            iconColor="text-orange-600"
          />
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search companies..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="h-9 pl-8 text-sm"
            />
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm" className="h-9 gap-1.5 text-sm font-normal">
                <ListFilter className="h-3.5 w-3.5" />
                {statusFilter ? statusFilter.charAt(0).toUpperCase() + statusFilter.slice(1) : "All statuses"}
                <ChevronDown className="h-3.5 w-3.5 opacity-50" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-40">
              {[
                { value: "", label: "All statuses" },
                { value: "draft", label: "Draft" },
                { value: "active", label: "Active" },
                { value: "suspended", label: "Suspended" },
                { value: "disabled", label: "Disabled" },
              ].map((opt) => (
                <DropdownMenuItem
                  key={opt.value}
                  onClick={() => setStatusFilter(opt.value)}
                  className={statusFilter === opt.value ? "bg-accent" : ""}
                >
                  {opt.label}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>

        {/* Companies Table */}
        <Card className="py-0 overflow-hidden">
          <CardContent className="p-0 gap-0">
            {loading ? (
              <div className="flex justify-center py-16">
                <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
              </div>
            ) : companies.length === 0 ? (
              <div className="flex flex-col items-center gap-3 py-16 text-center">
                <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted">
                  <Building2 className="h-6 w-6 text-muted-foreground" />
                </div>
                <div>
                  <p className="font-medium text-foreground">No companies found</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Create your first company to get started.
                  </p>
                </div>
                <Button variant="outline" size="sm" onClick={() => setShowCreate(true)} className="mt-2 gap-2">
                  <Plus className="h-4 w-4" />
                  Create Company
                </Button>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b bg-muted/30">
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Company
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Subdomain
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Status
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Created
                      </th>
                      <th className="px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {companies.map((c) => (
                      <tr key={c.id} className="transition-colors hover:bg-muted/30">
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            <CompanyAvatar name={c.name} />
                            <div>
                              <p className="font-medium text-foreground">{c.name}</p>
                              <p className="text-xs text-muted-foreground">
                                {c.primary_contact_email || "No contact"}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-1.5 text-muted-foreground">
                            <Globe className="h-3.5 w-3.5" />
                            <span className="text-sm">{c.subdomain ?? "—"}</span>
                          </div>
                        </td>
                        <td className="px-5 py-4">
                          <StatusPill status={c.status} />
                        </td>
                        <td className="px-5 py-4 text-sm text-muted-foreground">
                          {new Date(c.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-5 py-4 text-right">
                          <div className="flex items-center justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setInviteCompany(c);
                                setShowInviteAdmin(true);
                              }}
                              title="Invite admin"
                              className="h-8 w-8 p-0 text-muted-foreground hover:text-primary"
                            >
                              <Mail className="h-4 w-4" />
                            </Button>
                            {c.status === "active" && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleSuspend(c.id)}
                                title="Suspend"
                                className="h-8 w-8 p-0 text-muted-foreground hover:text-orange-600"
                              >
                                <Pause className="h-4 w-4" />
                              </Button>
                            )}
                            {c.status === "suspended" && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleReactivate(c.id)}
                                title="Reactivate"
                                className="h-8 w-8 p-0 text-muted-foreground hover:text-emerald-600"
                              >
                                <Play className="h-4 w-4" />
                              </Button>
                            )}
                            {(c.status === "active" || c.status === "suspended") && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleDisable(c.id)}
                                title="Disable"
                                className="h-8 w-8 p-0 text-muted-foreground hover:text-red-600"
                              >
                                <Ban className="h-4 w-4" />
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Create Company Dialog */}
        <CreateCompanyDialog
          open={showCreate}
          onOpenChange={setShowCreate}
          onCreated={fetchCompanies}
        />

        {/* Invite Admin Dialog */}
        <Dialog open={showInviteAdmin} onOpenChange={setShowInviteAdmin}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Invite Company Admin</DialogTitle>
              <DialogDescription>
                Send an admin invitation for {inviteCompany?.name}
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label>Admin Email</Label>
                <Input
                  type="email"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="admin@company.com"
                />
              </div>
            </div>

            <DialogFooter>
              <Button variant="outline" onClick={() => setShowInviteAdmin(false)}>
                Cancel
              </Button>
              <Button
                onClick={handleInviteAdmin}
                disabled={!inviteEmail || inviteLoading}
              >
                {inviteLoading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Send Invitation
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
  );
}

export default function PlatformCompaniesPage() {
  return <CompaniesContent />;
}
