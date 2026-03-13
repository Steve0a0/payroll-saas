import { Loader2 } from "lucide-react";

/**
 * Reusable loading spinner for dashboard route segments.
 * Shown instantly by Next.js while the page JS chunk loads,
 * making sidebar navigation feel snappy.
 */
export function DashboardSpinner() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="text-center">
        <Loader2 className="mx-auto h-6 w-6 animate-spin text-muted-foreground" />
        <p className="mt-3 text-sm text-muted-foreground">Loading…</p>
      </div>
    </div>
  );
}
