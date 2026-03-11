"use client";

/**
 * Dashboard layout — persistent shell for all /dashboard/* routes.
 *
 * By placing ProtectedRoute + AppShell here, they stay mounted across
 * page navigations, eliminating sidebar re-renders and auth re-checks.
 */

import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AppShell } from "@/components/AppShell";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  );
}
