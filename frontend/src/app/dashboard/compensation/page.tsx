"use client";

/**
 * Compensation landing page — redirects to Components sub-page.
 * Navigation is now handled via sidebar sub-menu.
 */

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function CompensationPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/compensation/components");
  }, [router]);
  return null;
}
