"use client";

/**
 * AppShell — shared layout with white sidebar navigation for authenticated pages.
 * Inspired by India Payroll reference design.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth/context";
import { Button } from "@/components/ui/button";
import {
  Building2,
  Users,
  Mail,
  Settings,
  Activity,
  LogOut,
  LayoutDashboard,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  UserCheck,
  DollarSign,
  Cog,
  Layers,
  Calculator,
  CalendarRange,
  CalendarDays,
  ClipboardList,
  Clock,
  FileSpreadsheet,
  Upload,
  Receipt,
  FilePlus,
  ListChecks,
} from "lucide-react";
import { useState, useEffect } from "react";

/* ------------------------------------------------------------------ */
/*  Navigation structure with section groupings                       */
/* ------------------------------------------------------------------ */

interface NavItem {
  label: string;
  href: string;
  icon: React.ReactNode;
  scope?: "platform" | "company";
  /** Only show to platform_super_admin role */
  superAdminOnly?: boolean;
  /** Section group label (uppercase heading shown above first item) */
  section?: string;
  /** Expandable children (sub-navigation) */
  children?: { label: string; href: string; icon: React.ReactNode }[];
}

const NAV_ITEMS: NavItem[] = [
  {
    label: "Dashboard",
    href: "/dashboard",
    icon: <LayoutDashboard className="h-4 w-4" />,
  },
  // Employee & Compensation
  {
    label: "Employees",
    href: "/dashboard/employees",
    icon: <UserCheck className="h-4 w-4" />,
    scope: "company",
    section: "PAYROLL",
  },
  {
    label: "Compensation",
    href: "/dashboard/compensation",
    icon: <DollarSign className="h-4 w-4" />,
    scope: "company",
    children: [
      {
        label: "Components",
        href: "/dashboard/compensation/components",
        icon: <Cog className="h-3.5 w-3.5" />,
      },
      {
        label: "Structures",
        href: "/dashboard/compensation/structures",
        icon: <Layers className="h-3.5 w-3.5" />,
      },
      {
        label: "Preview",
        href: "/dashboard/compensation/preview",
        icon: <Calculator className="h-3.5 w-3.5" />,
      },
    ],
  },
  {
    label: "Payroll Calendar",
    href: "/dashboard/payroll",
    icon: <CalendarRange className="h-4 w-4" />,
    scope: "company",
    children: [
      {
        label: "Calendars",
        href: "/dashboard/payroll/calendars",
        icon: <CalendarDays className="h-3.5 w-3.5" />,
      },
      {
        label: "Pay Periods",
        href: "/dashboard/payroll/periods",
        icon: <ClipboardList className="h-3.5 w-3.5" />,
      },
      {
        label: "Attendance",
        href: "/dashboard/payroll/attendance",
        icon: <Clock className="h-3.5 w-3.5" />,
      },
      {
        label: "Variable Inputs",
        href: "/dashboard/payroll/variable-inputs",
        icon: <FileSpreadsheet className="h-3.5 w-3.5" />,
      },
      {
        label: "Imports",
        href: "/dashboard/payroll/imports",
        icon: <Upload className="h-3.5 w-3.5" />,
      },
    ],
  },
  // Claims & Reimbursements
  {
    label: "Claims",
    href: "/dashboard/claims",
    icon: <Receipt className="h-4 w-4" />,
    scope: "company",
    section: "CLAIMS",
    children: [
      {
        label: "My Claims",
        href: "/dashboard/claims",
        icon: <FilePlus className="h-3.5 w-3.5" />,
      },
      {
        label: "Claim Types",
        href: "/dashboard/claim-types",
        icon: <ListChecks className="h-3.5 w-3.5" />,
      },
    ],
  },
  // Company management items (always last)
  {
    label: "Users",
    href: "/dashboard/users",
    icon: <Users className="h-4 w-4" />,
    scope: "company",
    section: "MANAGEMENT",
  },
  {
    label: "Invitations",
    href: "/dashboard/invitations",
    icon: <Mail className="h-4 w-4" />,
    scope: "company",
  },
  {
    label: "Company Settings",
    href: "/dashboard/settings",
    icon: <Settings className="h-4 w-4" />,
    scope: "company",
  },
  // Platform Super Admin
  {
    label: "Companies",
    href: "/dashboard/platform/companies",
    icon: <Building2 className="h-4 w-4" />,
    scope: "platform",
    superAdminOnly: true,
    section: "PLATFORM",
  },
  {
    label: "System Status",
    href: "/status",
    icon: <Activity className="h-4 w-4" />,
    superAdminOnly: true,
  },
];

/* ------------------------------------------------------------------ */
/*  Component                                                         */
/* ------------------------------------------------------------------ */

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);

  // Track which parent nav items are expanded (by href key)
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});

  const isSuperAdmin = user?.role_code === "platform_super_admin";

  const filteredNav = NAV_ITEMS.filter((item) => {
    // Platform super admins see only non-scoped items + platform items
    if (isSuperAdmin) {
      if (item.scope === "company") return false;
      return true;
    }
    // Regular users never see superAdminOnly items
    if (item.superAdminOnly) return false;
    if (item.scope && user?.user_scope !== item.scope) return false;
    return true;
  });

  // Auto-expand parent items when a child route is active
  useEffect(() => {
    filteredNav.forEach((item) => {
      if (item.children && pathname.startsWith(item.href)) {
        setExpanded((prev) => ({ ...prev, [item.href]: true }));
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname]);

  function toggleExpand(href: string) {
    setExpanded((prev) => ({ ...prev, [href]: !prev[href] }));
  }

  // Derive initials for avatar
  const initials = user?.full_name
    ? user.full_name
        .split(" ")
        .map((w: string) => w[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : "U";

  // Derive display name for sidebar header
  const companyName = user?.company_name || "PayrollSaaS";

  return (
    <div className="flex h-screen">
      {/* Sidebar — white with a thin indigo left accent */}
      <aside
        className={`sticky top-0 h-screen relative flex flex-col border-r border-sidebar-border bg-sidebar transition-all duration-200 ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        {/* Purple left accent strip */}
        <div className="absolute left-0 top-0 bottom-0 w-1 bg-primary rounded-r-full" />

        {/* App identity */}
        <div className="flex h-16 items-center gap-3 border-b border-sidebar-border px-4 pl-5">
          {!collapsed && (
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground text-sm font-bold">
                {companyName.slice(0, 2).toUpperCase()}
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-sidebar-foreground">
                  {companyName}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {user?.role_name ?? user?.user_scope ?? ""}
                </p>
              </div>
            </div>
          )}
          {collapsed && (
            <div className="mx-auto flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground text-sm font-bold">
              {companyName.slice(0, 2).toUpperCase()}
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto px-3 py-4">
          {filteredNav.map((item, idx) => {
            const isActive =
              item.href === "/dashboard"
                ? pathname === "/dashboard"
                : pathname.startsWith(item.href);
            const hasChildren = item.children && item.children.length > 0;
            const isExpanded = expanded[item.href];

            // Show section heading if this item starts a new section
            const showSection = item.section && !collapsed;

            return (
              <div key={item.href}>
                {showSection && (
                  <p
                    className={`mb-2 px-3 text-[11px] font-semibold tracking-wider text-muted-foreground ${
                      idx > 0 ? "mt-6" : ""
                    }`}
                  >
                    {item.section}
                  </p>
                )}

                {hasChildren ? (
                  /* Parent with sub-items — button toggle, no navigation */
                  <>
                    <button
                      onClick={() => toggleExpand(item.href)}
                      className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors mb-0.5 ${
                        isActive
                          ? "bg-sidebar-accent text-sidebar-accent-foreground"
                          : "text-sidebar-foreground hover:bg-sidebar-accent/50 hover:text-sidebar-accent-foreground"
                      } ${collapsed ? "justify-center px-2" : ""}`}
                      title={collapsed ? item.label : undefined}
                    >
                      <span className={isActive ? "text-primary" : "text-muted-foreground"}>
                        {item.icon}
                      </span>
                      {!collapsed && (
                        <>
                          <span className="flex-1 text-left">{item.label}</span>
                          <ChevronDown
                            className={`h-3.5 w-3.5 text-muted-foreground transition-transform duration-200 ${
                              isExpanded ? "rotate-0" : "-rotate-90"
                            }`}
                          />
                        </>
                      )}
                    </button>
                    {/* Sub-items */}
                    {!collapsed && isExpanded && (
                      <div className="ml-4 border-l border-sidebar-border pl-2 mb-1">
                        {item.children!.map((child) => {
                          const childActive = pathname.startsWith(child.href);
                          return (
                            <Link
                              key={child.href}
                              href={child.href}
                              className={`flex items-center gap-2.5 rounded-lg px-3 py-1.5 text-sm transition-colors mb-0.5 ${
                                childActive
                                  ? "font-medium bg-sidebar-accent text-sidebar-accent-foreground"
                                  : "text-sidebar-foreground hover:bg-sidebar-accent/50 hover:text-sidebar-accent-foreground"
                              }`}
                            >
                              <span className={childActive ? "text-primary" : "text-muted-foreground"}>
                                {child.icon}
                              </span>
                              <span>{child.label}</span>
                            </Link>
                          );
                        })}
                      </div>
                    )}
                  </>
                ) : (
                  /* Regular nav item — direct link */
                  <Link
                    href={item.href}
                    className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors mb-0.5 ${
                      isActive
                        ? "bg-sidebar-accent text-sidebar-accent-foreground"
                        : "text-sidebar-foreground hover:bg-sidebar-accent/50 hover:text-sidebar-accent-foreground"
                    } ${collapsed ? "justify-center px-2" : ""}`}
                    title={collapsed ? item.label : undefined}
                  >
                    <span className={isActive ? "text-primary" : "text-muted-foreground"}>
                      {item.icon}
                    </span>
                    {!collapsed && <span>{item.label}</span>}
                  </Link>
                )}
              </div>
            );
          })}
        </nav>

        {/* User / Logout */}
        <div className="border-t border-sidebar-border p-3 pl-5">
          {!collapsed && user && (
            <div className="mb-2 flex items-center gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary text-xs font-bold">
                {initials}
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-sidebar-foreground">
                  {user.full_name || user.email}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {user.role_name ?? user.user_scope}
                </p>
              </div>
            </div>
          )}
          <Button
            variant="ghost"
            size="sm"
            onClick={logout}
            className={`w-full text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground ${
              collapsed ? "justify-center px-2" : "justify-start gap-2"
            }`}
            title="Sign Out"
          >
            <LogOut className="h-4 w-4" />
            {!collapsed && "Sign Out"}
          </Button>
        </div>

        {/* Collapse toggle */}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="absolute -right-3 top-20 z-10 flex h-6 w-6 items-center justify-center rounded-full border border-sidebar-border bg-sidebar shadow-sm hover:bg-sidebar-accent transition-colors"
        >
          {collapsed ? (
            <ChevronRight className="h-3 w-3 text-muted-foreground" />
          ) : (
            <ChevronLeft className="h-3 w-3 text-muted-foreground" />
          )}
        </button>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto bg-background">
        <div className="p-6">{children}</div>
      </main>
    </div>
  );
}
