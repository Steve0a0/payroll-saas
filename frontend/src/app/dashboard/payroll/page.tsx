"use client";

/**
 * Payroll landing page — redirects to Calendars sub-page.
 */

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function PayrollPage() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard/payroll/calendars");
  }, [router]);
  return null;
}
