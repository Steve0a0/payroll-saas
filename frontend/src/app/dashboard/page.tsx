"use client";

import { useAuth } from "@/lib/auth/context";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

import {
  Users,
  Building2,
  Shield,
  Settings,
  UserPlus,
  ChevronRight,
} from "lucide-react";
import Link from "next/link";

/* ------------------------------------------------------------------ */
/*  Stat Card with colored top border                                 */
/* ------------------------------------------------------------------ */

function StatCard({
  label,
  value,
  subtitle,
  borderColor,
}: {
  label: string;
  value: string | number;
  subtitle: string;
  borderColor: string;
}) {
  return (
    <Card className="relative overflow-hidden">
      <div className={`absolute inset-x-0 top-0 h-1 ${borderColor}`} />
      <CardContent className="pt-5 pb-4">
        <p className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          {label}
        </p>
        <p className="mt-1 text-3xl font-bold text-foreground">{value}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>
      </CardContent>
    </Card>
  );
}

/* ------------------------------------------------------------------ */
/*  Quick Action row                                                  */
/* ------------------------------------------------------------------ */

function QuickAction({
  icon,
  label,
  href,
  color,
}: {
  icon: React.ReactNode;
  label: string;
  href: string;
  color: string;
}) {
  return (
    <Link
      href={href}
      className="flex items-center gap-4 rounded-lg px-4 py-3 transition-colors hover:bg-muted/50"
    >
      <div
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${color}`}
      >
        {icon}
      </div>
      <span className="flex-1 text-sm font-medium text-foreground">{label}</span>
      <ChevronRight className="h-4 w-4 text-muted-foreground" />
    </Link>
  );
}

/* ------------------------------------------------------------------ */
/*  Getting Started checklist                                         */
/* ------------------------------------------------------------------ */

function ChecklistItem({ label, status }: { label: string; status: string }) {
  return (
    <div className="flex items-center justify-between py-2">
      <div className="flex items-center gap-3">
        <div className="h-2 w-2 rounded-full bg-muted-foreground/30" />
        <span className="text-sm text-foreground">{label}</span>
      </div>
      <span className="text-xs font-medium text-muted-foreground">{status}</span>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Dashboard Content                                                 */
/* ------------------------------------------------------------------ */

function DashboardContent() {
  const { user } = useAuth();
  const firstName = user?.full_name?.split(" ")[0] || user?.email || "";
  const isPlatformAdmin = user?.role_code === "platform_super_admin";

  return (
      <div className="space-y-6">
        {/* Header */}
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            Welcome back, {firstName}
          </h1>
          <p className="text-muted-foreground">
            Here&apos;s an overview of your {isPlatformAdmin ? "platform" : "payroll workspace"}.
          </p>
        </div>

        {/* Stat Cards */}
        {!isPlatformAdmin && user?.user_scope === "company" && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Employees"
              value={0}
              subtitle="Active employees"
              borderColor="bg-blue-500"
            />
            <StatCard
              label="Team Members"
              value={0}
              subtitle="Active users"
              borderColor="bg-emerald-500"
            />
            <StatCard
              label="Invitations"
              value={0}
              subtitle="Pending invites"
              borderColor="bg-amber-500"
            />
            <StatCard
              label="Company Status"
              value="Active"
              subtitle="Current status"
              borderColor="bg-violet-500"
            />
          </div>
        )}

        {isPlatformAdmin && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Companies"
              value={0}
              subtitle="Tenant companies"
              borderColor="bg-blue-500"
            />
            <StatCard
              label="Total Users"
              value={0}
              subtitle="Across all tenants"
              borderColor="bg-emerald-500"
            />
            <StatCard
              label="Pending Invites"
              value={0}
              subtitle="Awaiting acceptance"
              borderColor="bg-amber-500"
            />
            <StatCard
              label="System"
              value="Healthy"
              subtitle="All services running"
              borderColor="bg-violet-500"
            />
          </div>
        )}

        {/* Quick Actions + Getting Started */}
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Quick Actions */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold tracking-wider text-muted-foreground uppercase">
                Quick Actions
              </CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-border">
              {!isPlatformAdmin && user?.user_scope === "company" && (
                <>
                  <QuickAction
                    icon={<UserPlus className="h-5 w-5 text-violet-600" />}
                    label="Invite Team Member"
                    href="/dashboard/invitations"
                    color="bg-violet-100"
                  />
                  <QuickAction
                    icon={<Users className="h-5 w-5 text-blue-600" />}
                    label="Manage Users"
                    href="/dashboard/users"
                    color="bg-blue-100"
                  />
                  <QuickAction
                    icon={<Settings className="h-5 w-5 text-emerald-600" />}
                    label="Company Settings"
                    href="/dashboard/settings"
                    color="bg-emerald-100"
                  />
                </>
              )}
              {isPlatformAdmin && (
                <>
                  <QuickAction
                    icon={<Building2 className="h-5 w-5 text-violet-600" />}
                    label="Manage Companies"
                    href="/dashboard/platform/companies"
                    color="bg-violet-100"
                  />
                  <QuickAction
                    icon={<Shield className="h-5 w-5 text-blue-600" />}
                    label="System Status"
                    href="/status"
                    color="bg-blue-100"
                  />
                </>
              )}
            </CardContent>
          </Card>

          {/* Getting Started */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-semibold tracking-wider text-muted-foreground uppercase">
                Getting Started
              </CardTitle>
            </CardHeader>
            <CardContent>
              {!isPlatformAdmin ? (
                <div className="divide-y divide-border">
                  <ChecklistItem label="Set up your company profile" status="Pending" />
                  <ChecklistItem label="Invite team members" status="Pending" />
                  <ChecklistItem label="Configure roles & permissions" status="Pending" />
                  <ChecklistItem label="Review company settings" status="Pending" />
                </div>
              ) : (
                <div className="divide-y divide-border">
                  <ChecklistItem label="Create your first company" status="Pending" />
                  <ChecklistItem label="Invite a company administrator" status="Pending" />
                  <ChecklistItem label="Verify system health" status="Pending" />
                  <ChecklistItem label="Review platform settings" status="Pending" />
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Welcome Banner */}
        <div className="overflow-hidden rounded-xl bg-gradient-to-r from-violet-600 to-purple-500 p-6 text-white">
          <h3 className="text-lg font-bold">
            PayrollSaaS — Your Complete Payroll Solution
          </h3>
          <p className="mt-1 max-w-2xl text-sm text-white/80">
            Manage employees, process payroll, handle statutory compliance, and
            claims — all in one place. Navigate the sidebar to explore all features.
          </p>
        </div>
      </div>
  );
}

export default function DashboardPage() {
  return <DashboardContent />;
}
