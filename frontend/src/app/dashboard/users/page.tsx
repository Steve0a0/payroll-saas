"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth/context";
import { api, ApiError } from "@/lib/api/client";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { InviteUrlBanner } from "@/components/InviteUrlBanner";
import {
  Loader2,
  Plus,
  Search,
  UserX,
  UserCheck,
  Shield,
  Users,
  UserPlus,
  CheckCircle2,
  XCircle,
  ChevronDown,
  ListFilter,
} from "lucide-react";
import type { CompanyUser, PaginatedResponse, Role } from "@/lib/types";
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
/*  Status pill                                                       */
/* ------------------------------------------------------------------ */
function StatusPill({ status }: { status: string }) {
  const config: Record<string, { dot: string; bg: string; text: string }> = {
    active: { dot: "bg-emerald-500", bg: "bg-emerald-50", text: "text-emerald-700" },
    invited: { dot: "bg-amber-500", bg: "bg-amber-50", text: "text-amber-700" },
    disabled: { dot: "bg-red-500", bg: "bg-red-50", text: "text-red-700" },
    locked: { dot: "bg-red-500", bg: "bg-red-50", text: "text-red-700" },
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
/*  User Avatar                                                       */
/* ------------------------------------------------------------------ */
function UserAvatar({ name, email }: { name?: string; email: string }) {
  const display = name || email;
  const initials = display
    .split(/[\s@]/)
    .filter(Boolean)
    .map((w) => w[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
  return (
    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary text-xs font-bold">
      {initials}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main content                                                      */
/* ------------------------------------------------------------------ */
function UsersContent() {
  const { user } = useAuth();
  const [users, setUsers] = useState<CompanyUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  // Invite dialog
  const [showInvite, setShowInvite] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("viewer");
  const [inviteLoading, setInviteLoading] = useState(false);
  const [inviteAcceptUrl, setInviteAcceptUrl] = useState("");

  // Role change dialog
  const [showRoleChange, setShowRoleChange] = useState(false);
  const [roleChangeUser, setRoleChangeUser] = useState<CompanyUser | null>(null);
  const [newRole, setNewRole] = useState("");
  const [roleChangeLoading, setRoleChangeLoading] = useState(false);

  // Roles
  const [roles, setRoles] = useState<Role[]>([]);

  const isAdmin = user?.role_code === "company_admin";

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;

      const data = await api.get<PaginatedResponse<CompanyUser>>(
        "/api/v1/company/users/",
        { params }
      );
      setUsers(data.results);
    } catch {
      toast.error("Failed to load users");
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter]);

  const fetchRoles = useCallback(async () => {
    try {
      const data = await api.get<Role[]>("/api/v1/roles/", {
        params: { scope: "company" },
      });
      setRoles(data);
    } catch {
      // non-critical
    }
  }, []);

  useEffect(() => {
    fetchUsers();
    fetchRoles();
  }, [fetchUsers, fetchRoles]);

  const handleInvite = async () => {
    setInviteLoading(true);
    setInviteAcceptUrl("");
    try {
      const res = await api.post("/api/v1/company/users/invite/", {
        body: { email: inviteEmail, role_code: inviteRole },
      });
      const data = res as Record<string, unknown>;
      const acceptUrl = data?.accept_url as string | undefined;
      if (acceptUrl) setInviteAcceptUrl(acceptUrl);
      toast.success(`Invitation sent to ${inviteEmail}`);
      setInviteEmail("");
      fetchUsers();
    } catch (err) {
      if (err instanceof ApiError) {
        const msg = parseApiError(err.body, "Failed to send invitation.");
        toast.error(msg);
      } else {
        toast.error("Failed to send invitation.");
      }
    } finally {
      setInviteLoading(false);
    }
  };

  const handleDisable = async (userId: string) => {
    if (!confirm("Are you sure you want to disable this user?")) return;
    try {
      await api.post(`/api/v1/company/users/${userId}/disable/`);
      toast.success("User disabled");
      fetchUsers();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to disable user.");
      toast.error(msg);
    }
  };

  const handleReenable = async (userId: string) => {
    try {
      await api.post(`/api/v1/company/users/${userId}/reenable/`);
      toast.success("User re-enabled");
      fetchUsers();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to re-enable user.");
      toast.error(msg);
    }
  };

  const handleRoleChange = async () => {
    if (!roleChangeUser || !newRole) return;
    setRoleChangeLoading(true);
    try {
      await api.post(`/api/v1/company/users/${roleChangeUser.id}/role/`, {
        body: { role_code: newRole },
      });
      toast.success("Role updated successfully");
      setShowRoleChange(false);
      setRoleChangeUser(null);
      fetchUsers();
    } catch (err) {
      const msg = parseApiError((err as any)?.body, "Failed to change role.");
      toast.error(msg);
    } finally {
      setRoleChangeLoading(false);
    }
  };

  // Counts
  const activeCount = users.filter((u) => u.status === "active").length;
  const disabledCount = users.filter((u) => u.status === "disabled").length;

  return (
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Team Members</h1>
            <p className="text-sm text-muted-foreground">
              Manage users in your company
            </p>
          </div>
          {isAdmin && (
            <Button onClick={() => setShowInvite(true)} className="gap-2">
              <Plus className="h-4 w-4" />
              Invite User
            </Button>
          )}
        </div>

        {/* Stat Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={<Users className="h-5 w-5" />}
            label="Total Members"
            value={users.length}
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
            icon={<XCircle className="h-5 w-5" />}
            label="Disabled"
            value={disabledCount}
            iconBg="bg-red-100"
            iconColor="text-red-600"
          />
          <StatCard
            icon={<Shield className="h-5 w-5" />}
            label="Roles Defined"
            value={roles.length}
            iconBg="bg-blue-100"
            iconColor="text-blue-600"
          />
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search by name or email..."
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
                { value: "active", label: "Active" },
                { value: "invited", label: "Invited" },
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

        {/* Users Table */}
        <Card className="py-0 overflow-hidden">
          <CardContent className="p-0 gap-0">
            {loading ? (
              <div className="flex justify-center py-16">
                <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
              </div>
            ) : users.length === 0 ? (
              <div className="flex flex-col items-center gap-3 py-16 text-center">
                <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted">
                  <Users className="h-6 w-6 text-muted-foreground" />
                </div>
                <div>
                  <p className="font-medium text-foreground">No team members found</p>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Invite your first team member to get started.
                  </p>
                </div>
                {isAdmin && (
                  <Button variant="outline" size="sm" onClick={() => setShowInvite(true)} className="mt-2 gap-2">
                    <UserPlus className="h-4 w-4" />
                    Invite User
                  </Button>
                )}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b bg-muted/30">
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        User
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Role
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Status
                      </th>
                      <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                        Joined
                      </th>
                      {isAdmin && (
                        <th className="px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                          Actions
                        </th>
                      )}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {users.map((u) => {
                      const isMe = u.id === user?.id;
                      return (
                        <tr key={u.id} className={`transition-colors hover:bg-muted/30 ${isMe ? "bg-primary/5" : ""}`}>
                          <td className="px-5 py-4">
                            <div className="flex items-center gap-3">
                              <UserAvatar name={u.full_name} email={u.email} />
                              <div>
                                <p className="font-medium text-foreground">
                                  {u.full_name}
                                  {isMe && (
                                    <span className="ml-2 inline-flex items-center rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-semibold text-primary">
                                      You
                                    </span>
                                  )}
                                </p>
                                <p className="text-xs text-muted-foreground">{u.email}</p>
                              </div>
                            </div>
                          </td>
                          <td className="px-5 py-4">
                            <span className="text-sm text-foreground">{u.role_name ?? "—"}</span>
                          </td>
                          <td className="px-5 py-4">
                            <StatusPill status={u.status} />
                          </td>
                          <td className="px-5 py-4 text-sm text-muted-foreground">
                            {new Date(u.date_joined).toLocaleDateString()}
                          </td>
                          {isAdmin && (
                            <td className="px-5 py-4 text-right">
                              {isMe ? (
                                <span className="text-xs text-muted-foreground">—</span>
                              ) : (
                                <div className="flex items-center justify-end gap-1">
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => {
                                      setRoleChangeUser(u);
                                      setNewRole(u.role_code ?? "viewer");
                                      setShowRoleChange(true);
                                    }}
                                    title="Change role"
                                    className="h-8 w-8 p-0 text-muted-foreground hover:text-primary"
                                  >
                                    <Shield className="h-4 w-4" />
                                  </Button>
                                  {u.status === "active" && (
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => handleDisable(u.id)}
                                      title="Disable user"
                                      className="h-8 w-8 p-0 text-muted-foreground hover:text-red-600"
                                    >
                                      <UserX className="h-4 w-4" />
                                    </Button>
                                  )}
                                  {u.status === "disabled" && (
                                    <Button
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => handleReenable(u.id)}
                                      title="Re-enable user"
                                      className="h-8 w-8 p-0 text-muted-foreground hover:text-emerald-600"
                                    >
                                      <UserCheck className="h-4 w-4" />
                                    </Button>
                                  )}
                                </div>
                              )}
                            </td>
                          )}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Invite Dialog */}
        <Dialog open={showInvite} onOpenChange={setShowInvite}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Invite Team Member</DialogTitle>
              <DialogDescription>
                Send an invitation email to add a new user to your company.
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4 py-4">
              {inviteAcceptUrl && (
                <InviteUrlBanner url={inviteAcceptUrl} onDismiss={() => setInviteAcceptUrl("")} />
              )}

              <div className="space-y-2">
                <Label htmlFor="invite-email">Email address</Label>
                <Input
                  id="invite-email"
                  type="email"
                  placeholder="user@company.com"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="invite-role">Role</Label>
                <Select value={inviteRole} onValueChange={setInviteRole}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select role" />
                  </SelectTrigger>
                  <SelectContent>
                    {roles.map((r) => (
                      <SelectItem key={r.code} value={r.code}>
                        {r.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <DialogFooter>
              <Button variant="outline" onClick={() => setShowInvite(false)}>
                Cancel
              </Button>
              <Button
                onClick={handleInvite}
                disabled={!inviteEmail || inviteLoading}
              >
                {inviteLoading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Send Invitation
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* Role Change Dialog */}
        <Dialog open={showRoleChange} onOpenChange={setShowRoleChange}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Change Role</DialogTitle>
              <DialogDescription>
                Change the role for {roleChangeUser?.full_name ?? roleChangeUser?.email}
              </DialogDescription>
            </DialogHeader>

            <div className="space-y-4 py-4">
              <div className="space-y-2">
                <Label htmlFor="new-role">New Role</Label>
                <Select value={newRole} onValueChange={setNewRole}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select role" />
                  </SelectTrigger>
                  <SelectContent>
                    {roles.map((r) => (
                      <SelectItem key={r.code} value={r.code}>
                        {r.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <DialogFooter>
              <Button variant="outline" onClick={() => setShowRoleChange(false)}>
                Cancel
              </Button>
              <Button
                onClick={handleRoleChange}
                disabled={roleChangeLoading}
              >
                {roleChangeLoading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Save
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
  );
}

export default function UsersPage() {
  return <UsersContent />;
}
