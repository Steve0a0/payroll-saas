"use client";

/**
 * Attendance Inputs page — /dashboard/payroll/attendance
 *
 * Shows attendance records per pay period with inline editing,
 * manual creation, and period/employee filtering.
 */

import { useEffect, useState, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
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
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { payPeriodsApi, attendanceInputsApi } from "@/lib/api/payroll";
import type { PayPeriodListItem, AttendanceInputListItem } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Plus, Trash2, RefreshCw } from "lucide-react";
import { toast } from "sonner";

const SOURCE_BADGE: Record<string, { className: string; label: string }> = {
  manual: { className: "bg-blue-100 text-blue-800", label: "Manual" },
  csv_upload: { className: "bg-purple-100 text-purple-800", label: "CSV" },
  api_sync: { className: "bg-teal-100 text-teal-800", label: "API" },
};

export default function AttendancePage() {
  const [periods, setPeriods] = useState<PayPeriodListItem[]>([]);
  const [selectedPeriod, setSelectedPeriod] = useState<string>("");
  const [records, setRecords] = useState<AttendanceInputListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);

  // Form state
  const [formEmployee, setFormEmployee] = useState("");
  const [formPaidDays, setFormPaidDays] = useState("0");
  const [formLopDays, setFormLopDays] = useState("0");
  const [formOvertime, setFormOvertime] = useState("0");
  const [formShift, setFormShift] = useState("0");
  const [saving, setSaving] = useState(false);

  // Load open periods
  useEffect(() => {
    (async () => {
      try {
        const data = await payPeriodsApi.list({ status: "open" });
        setPeriods(data.results);
        if (data.results.length > 0) {
          setSelectedPeriod(data.results[0].id);
        }
      } catch {
        toast.error("Failed to load pay periods.");
      }
    })();
  }, []);

  // Load attendance records when period changes
  const loadRecords = useCallback(async () => {
    if (!selectedPeriod) return;
    setLoading(true);
    try {
      const data = await attendanceInputsApi.list({
        pay_period: selectedPeriod,
      });
      setRecords(data.results);
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedPeriod]);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  const handleCreate = async () => {
    if (!selectedPeriod || !formEmployee.trim()) {
      toast.error("Employee ID is required.");
      return;
    }
    setSaving(true);
    try {
      await attendanceInputsApi.create({
        pay_period: selectedPeriod,
        employee: formEmployee.trim(),
        paid_days: formPaidDays,
        lop_days: formLopDays,
        overtime_hours: formOvertime,
        shift_allowance_amount: formShift,
      });
      toast.success("Attendance record created.");
      setDialogOpen(false);
      resetForm();
      loadRecords();
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this attendance record?")) return;
    try {
      await attendanceInputsApi.delete(id);
      toast.success("Deleted.");
      loadRecords();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  };

  const resetForm = () => {
    setFormEmployee("");
    setFormPaidDays("0");
    setFormLopDays("0");
    setFormOvertime("0");
    setFormShift("0");
  };

  const currentPeriod = periods.find((p) => p.id === selectedPeriod);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Attendance Inputs</h1>
          <p className="text-sm text-muted-foreground">
            Manage per-employee attendance data for a pay period.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadRecords}
            disabled={loading}
          >
            <RefreshCw className="h-4 w-4 mr-1" />
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => setDialogOpen(true)}
            disabled={!currentPeriod?.is_editable}
          >
            <Plus className="h-4 w-4 mr-1" />
            Add Record
          </Button>
        </div>
      </div>

      {/* Period selector */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Select Pay Period</CardTitle>
          <CardDescription>
            Only OPEN periods are shown. Switch period to view its attendance data.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Select value={selectedPeriod} onValueChange={setSelectedPeriod}>
            <SelectTrigger className="w-[400px]">
              <SelectValue placeholder="Choose a period…" />
            </SelectTrigger>
            <SelectContent>
              {periods.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.calendar_code} — {p.financial_year_label} M
                  {String(p.month).padStart(2, "0")} ({p.period_start} to{" "}
                  {p.period_end})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      {/* Records table */}
      <Card>
        <CardContent className="pt-6">
          {loading ? (
            <p className="text-muted-foreground text-sm py-4">Loading…</p>
          ) : records.length === 0 ? (
            <p className="text-muted-foreground text-sm py-4">
              No attendance records for this period.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Employee</TableHead>
                  <TableHead className="text-right">Paid Days</TableHead>
                  <TableHead className="text-right">LOP Days</TableHead>
                  <TableHead className="text-right">OT Hours</TableHead>
                  <TableHead className="text-right">Shift Allow.</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead className="w-10" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {records.map((r) => {
                  const badge = SOURCE_BADGE[r.source] ?? {
                    className: "bg-gray-100 text-gray-800",
                    label: r.source,
                  };
                  return (
                    <TableRow key={r.id}>
                      <TableCell className="font-medium">
                        {r.employee_code}
                      </TableCell>
                      <TableCell className="text-right">
                        {r.paid_days}
                      </TableCell>
                      <TableCell className="text-right">
                        {r.lop_days}
                      </TableCell>
                      <TableCell className="text-right">
                        {r.overtime_hours}
                      </TableCell>
                      <TableCell className="text-right">
                        {r.shift_allowance_amount}
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant="outline"
                          className={badge.className}
                        >
                          {badge.label}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        {currentPeriod?.is_editable && (
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-destructive"
                            onClick={() => handleDelete(r.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Create dialog */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Add Attendance Record</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label htmlFor="att-emp">Employee UUID</Label>
              <Input
                id="att-emp"
                value={formEmployee}
                onChange={(e) => setFormEmployee(e.target.value)}
                placeholder="Employee UUID"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="grid gap-2">
                <Label>Paid Days</Label>
                <Input
                  type="number"
                  step="0.5"
                  min="0"
                  value={formPaidDays}
                  onChange={(e) => setFormPaidDays(e.target.value)}
                />
              </div>
              <div className="grid gap-2">
                <Label>LOP Days</Label>
                <Input
                  type="number"
                  step="0.5"
                  min="0"
                  value={formLopDays}
                  onChange={(e) => setFormLopDays(e.target.value)}
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="grid gap-2">
                <Label>Overtime Hours</Label>
                <Input
                  type="number"
                  step="0.25"
                  min="0"
                  value={formOvertime}
                  onChange={(e) => setFormOvertime(e.target.value)}
                />
              </div>
              <div className="grid gap-2">
                <Label>Shift Allowance</Label>
                <Input
                  type="number"
                  step="0.01"
                  min="0"
                  value={formShift}
                  onChange={(e) => setFormShift(e.target.value)}
                />
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>
              Cancel
            </Button>
            <Button onClick={handleCreate} disabled={saving}>
              {saving ? "Saving…" : "Create"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
