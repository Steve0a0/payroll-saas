import { DashboardSpinner } from "@/components/dashboard-spinner";

/**
 * Instant loading skeleton shown while a dashboard page's JS chunk loads.
 * Keeps the sidebar visible (via layout.tsx) and shows a spinner in the content area.
 */
export default function DashboardLoading() {
  return <DashboardSpinner />;
}
