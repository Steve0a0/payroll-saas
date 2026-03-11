"use client";

/**
 * Pay Periods page — /dashboard/payroll/periods
 *
 * Shows pay periods filtered by calendar and FY year with status badges
 * and lock / unlock / close action buttons.
 */

import { useEffect, useState, useCallback, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { payPeriodsApi, payrollCalendarsApi } from "@/lib/api/payroll";
import type { PayrollCalendar, PayPeriodListItem, PayPeriodStatus } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Lock, Unlock, CheckCircle2 } from "lucide-react";
import { toast } from "sonner";

const STATUS_BADGE: Record<PayPeriodStatus, { className: string; label: string }> = {
  open: { className: "bg-green-100 text-green-800 border-green-200", label: "Open" },
  locked: { className: "bg-amber-100 text-amber-800 border-amber-200", label: "Locked" },
  closed: { className: "bg-gray-100 text-gray-600 border-gray-200", label: "Closed" },
};

const MONTH_NAMES = [
  "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

function PeriodsContent() {
  const searchParams = useSearchParams();
  const preselectedCalendar = searchParams.get("calendar") ?? "";

  const [calendars, setCalendars] = useState<PayrollCalendar[]>([]);
  const [selectedCalendar, setSelectedCalendar] = useState(preselectedCalendar);
  const [fyYears, setFyYears] = useState<number[]>([]);
  const [selectedFy, setSelectedFy] = useState<string>("");
  const [periods, setPeriods] = useState<PayPeriodListItem[]>([]);
  const [loading, setLoading] = useState(true);

  // Load calendars on mount
  useEffect(() => {
    (async () => {
      try {
        const data = await payrollCalendarsApi.list();
        setCalendars(data.results);
        // Auto-select first calendar if none preselected
        if (!preselectedCalendar && data.results.length > 0) {
          setSelectedCalendar(data.results[0].id);
        }
      } catch {
        toast.error("Failed to load calendars.");
      }
    })();
  }, [preselectedCalendar]);

  // Load FY years when calendar changes
  useEffect(() => {
    if (!selectedCalendar) return;
    (async () => {
      try {
        const { years } = await payrollCalendarsApi.generatedFyYears(selectedCalendar);
        setFyYears(years);
        if (years.length > 0) {
          setSelectedFy(String(years[years.length - 1])); // latest FY
        } else {
          setSelectedFy("");
          setPeriods([]);
        }
      } catch {
        toast.error("Failed to load FY years.");
      }
    })();
  }, [selectedCalendar]);

  // Load periods
  const loadPeriods = useCallback(async () => {
    if (!selectedCalendar || !selectedFy) {
      setPeriods([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const params: Record<string, string> = {
        calendar: selectedCalendar,
        fy_start_year: selectedFy,
      };
      const data = await payPeriodsApi.list(params);
      setPeriods(data.results);
    } catch {
      toast.error("Failed to load periods.");
    } finally {
      setLoading(false);
    }
  }, [selectedCalendar, selectedFy]);

  useEffect(() => {
    loadPeriods();
  }, [loadPeriods]);

  // Actions
  async function handleLock(id: string) {
    try {
      await payPeriodsApi.lock(id);
      toast.success("Period locked.");
      loadPeriods();
    } catch (err) {
      toast.error(parseApiError((err as { body?: unknown })?.body, "Failed to lock period."));
    }
  }

  async function handleUnlock(id: string) {
    try {
      await payPeriodsApi.unlock(id);
      toast.success("Period unlocked.");
      loadPeriods();
    } catch (err) {
      toast.error(parseApiError((err as { body?: unknown })?.body, "Failed to unlock period."));
    }
  }

  async function handleClose(id: string) {
    if (!confirm("Close this period? This action is permanent.")) return;
    try {
      await payPeriodsApi.close(id);
      toast.success("Period closed.");
      loadPeriods();
    } catch (err) {
      toast.error(parseApiError((err as { body?: unknown })?.body, "Failed to close period."));
    }
  }

  const selectedCalObj = calendars.find((c) => c.id === selectedCalendar);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Pay Periods</h1>

      {/* Filters */}
      <div className="flex gap-4 items-end">
        <div className="space-y-1.5 w-64">
          <label className="text-sm font-medium">Calendar</label>
          <Select value={selectedCalendar} onValueChange={setSelectedCalendar}>
            <SelectTrigger>
              <SelectValue placeholder="Select calendar" />
            </SelectTrigger>
            <SelectContent>
              {calendars.map((c) => (
                <SelectItem key={c.id} value={c.id}>
                  {c.name} ({c.code})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {fyYears.length > 0 && (
          <div className="space-y-1.5 w-48">
            <label className="text-sm font-medium">Financial Year</label>
            <Select value={selectedFy} onValueChange={setSelectedFy}>
              <SelectTrigger>
                <SelectValue placeholder="Select FY" />
              </SelectTrigger>
              <SelectContent>
                {fyYears.map((y) => (
                  <SelectItem key={y} value={String(y)}>
                    FY {y}–{y + 1}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}
      </div>

      {/* Periods table */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {selectedCalObj
              ? `${selectedCalObj.name} — FY ${selectedFy}–${Number(selectedFy) + 1}`
              : "Periods"}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              Loading…
            </p>
          ) : periods.length === 0 ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              No periods found. Generate periods from the Calendars page.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Month</TableHead>
                  <TableHead>Start</TableHead>
                  <TableHead>End</TableHead>
                  <TableHead className="text-center">Days</TableHead>
                  <TableHead className="text-center">Status</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {periods.map((p) => {
                  const badge = STATUS_BADGE[p.status];
                  return (
                    <TableRow key={p.id}>
                      <TableCell className="font-medium">
                        {MONTH_NAMES[p.month]} {p.period_start.slice(0, 4)}
                      </TableCell>
                      <TableCell>{p.period_start}</TableCell>
                      <TableCell>{p.period_end}</TableCell>
                      <TableCell className="text-center">
                        {p.calendar_days}
                      </TableCell>
                      <TableCell className="text-center">
                        <Badge
                          variant="outline"
                          className={badge.className}
                        >
                          {badge.label}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right">
                        <div className="flex justify-end gap-1">
                          {p.status === "open" && (
                            <Button
                              variant="ghost"
                              size="sm"
                              title="Lock period"
                              onClick={() => handleLock(p.id)}
                            >
                              <Lock className="mr-1 h-3.5 w-3.5" />
                              Lock
                            </Button>
                          )}
                          {p.status === "locked" && (
                            <>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="Unlock period"
                                onClick={() => handleUnlock(p.id)}
                              >
                                <Unlock className="mr-1 h-3.5 w-3.5" />
                                Unlock
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="Close period"
                                onClick={() => handleClose(p.id)}
                                className="text-red-600 hover:text-red-700"
                              >
                                <CheckCircle2 className="mr-1 h-3.5 w-3.5" />
                                Close
                              </Button>
                            </>
                          )}
                          {p.status === "closed" && (
                            <span className="text-xs text-muted-foreground pr-2">
                              Finalized
                            </span>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function PayPeriodsPage() {
  return (
    <Suspense
      fallback={
        <p className="text-sm text-muted-foreground py-12 text-center">
          Loading…
        </p>
      }
    >
      <PeriodsContent />
    </Suspense>
  );
}
