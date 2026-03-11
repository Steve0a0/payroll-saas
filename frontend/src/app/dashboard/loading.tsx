import { Loader2 } from "lucide-react";

/**
 * Instant loading skeleton shown while a dashboard page's JS chunk loads.
 * Keeps the sidebar visible (via layout.tsx) and shows a spinner in the content area.
 */
export default function DashboardLoading() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="text-center">
        <Loader2 className="mx-auto h-6 w-6 animate-spin text-muted-foreground" />
        <p className="mt-3 text-sm text-muted-foreground">Loading…</p>
      </div>
    </div>
  );
}
