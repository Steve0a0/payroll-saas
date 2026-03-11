"use client";

/**
 * Payroll Calendars page — /dashboard/payroll/calendars
 *
 * Lists all payroll calendars for the company with CRUD and
 * FY period generation controls.
 */

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { payrollCalendarsApi } from "@/lib/api/payroll";
import type { PayrollCalendar } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Plus, Pencil, Trash2, CalendarPlus } from "lucide-react";
import { toast } from "sonner";
import { useRouter } from "next/navigation";

type FormState = {
  name: string;
  code: string;
  description: string;
  country_code: string;
  timezone: string;
  period_type: string;
  pay_day: string;
  cutoff_day: string;
  is_active: boolean;
  is_default: boolean;
};

const EMPTY_FORM: FormState = {
  name: "",
  code: "",
  description: "",
  country_code: "IN",
  timezone: "Asia/Kolkata",
  period_type: "monthly",
  pay_day: "1",
  cutoff_day: "25",
  is_active: true,
  is_default: false,
};

export default function PayrollCalendarsPage() {
  const router = useRouter();
  const [calendars, setCalendars] = useState<PayrollCalendar[]>([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);

  // Generate periods dialog
  const [genDialogOpen, setGenDialogOpen] = useState(false);
  const [genCalId, setGenCalId] = useState<string | null>(null);
  const [availableYears, setAvailableYears] = useState<number[]>([]);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [generating, setGenerating] = useState(false);

  useEffect(() => {
    loadCalendars();
  }, []);

  async function loadCalendars() {
    setLoading(true);
    try {
      const data = await payrollCalendarsApi.list();
      setCalendars(data.results);
    } catch {
      toast.error("Failed to load calendars.");
    } finally {
      setLoading(false);
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setDialogOpen(true);
  }

  function openEdit(cal: PayrollCalendar) {
    setEditingId(cal.id);
    setForm({
      name: cal.name,
      code: cal.code,
      description: cal.description,
      country_code: cal.country_code,
      timezone: cal.timezone,
      period_type: cal.period_type,
      pay_day: String(cal.pay_day),
      cutoff_day: String(cal.cutoff_day),
      is_active: cal.is_active,
      is_default: cal.is_default,
    });
    setDialogOpen(true);
  }

  async function handleSave() {
    setSaving(true);
    try {
      const payload = {
        ...form,
        pay_day: Number(form.pay_day),
        cutoff_day: Number(form.cutoff_day),
        period_type: form.period_type as "monthly",
      };
      if (editingId) {
        await payrollCalendarsApi.update(editingId, payload);
        toast.success("Calendar updated.");
      } else {
        await payrollCalendarsApi.create(payload);
        toast.success("Calendar created.");
      }
      setDialogOpen(false);
      loadCalendars();
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to save calendar.");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(cal: PayrollCalendar) {
    if (!confirm(`Delete calendar "${cal.name}"? This will also remove all its periods.`)) return;
    try {
      await payrollCalendarsApi.delete(cal.id);
      toast.success("Calendar deleted.");
      loadCalendars();
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to delete calendar.");
      toast.error(msg);
    }
  }

  async function openGenerate(calId: string) {
    setGenCalId(calId);
    setSelectedYear(null);
    setGenDialogOpen(true);
    try {
      const { years } = await payrollCalendarsApi.availableFyYears(calId);
      setAvailableYears(years);
      if (years.length > 0) setSelectedYear(years[0]);
    } catch {
      toast.error("Failed to load available FY years.");
    }
  }

  async function handleGenerate() {
    if (!genCalId || selectedYear == null) return;
    setGenerating(true);
    try {
      const periods = await payrollCalendarsApi.generatePeriods(genCalId, selectedYear);
      toast.success(`Generated ${periods.length} periods for FY ${selectedYear}.`);
      setGenDialogOpen(false);
      loadCalendars();
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to generate periods.");
      toast.error(msg);
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Payroll Calendars</h1>
        <Button onClick={openCreate} size="sm">
          <Plus className="mr-1 h-4 w-4" /> New Calendar
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Calendars</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground py-6 text-center">Loading…</p>
          ) : calendars.length === 0 ? (
            <p className="text-sm text-muted-foreground py-6 text-center">
              No calendars yet. Create one to get started.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Name</TableHead>
                  <TableHead>Code</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Country</TableHead>
                  <TableHead className="text-center">Pay Day</TableHead>
                  <TableHead className="text-center">Cutoff</TableHead>
                  <TableHead className="text-center">Periods</TableHead>
                  <TableHead className="text-center">Default</TableHead>
                  <TableHead className="text-center">Active</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {calendars.map((cal) => (
                  <TableRow key={cal.id}>
                    <TableCell className="font-medium">{cal.name}</TableCell>
                    <TableCell className="font-mono text-xs">{cal.code}</TableCell>
                    <TableCell className="capitalize">{cal.period_type}</TableCell>
                    <TableCell>{cal.country_code}</TableCell>
                    <TableCell className="text-center">{cal.pay_day}</TableCell>
                    <TableCell className="text-center">{cal.cutoff_day}</TableCell>
                    <TableCell className="text-center">
                      <button
                        onClick={() =>
                          router.push(`/dashboard/payroll/periods?calendar=${cal.id}`)
                        }
                        className="text-blue-600 hover:underline font-medium"
                      >
                        {cal.period_count}
                      </button>
                    </TableCell>
                    <TableCell className="text-center">
                      {cal.is_default ? (
                        <Badge variant="outline" className="bg-green-50 text-green-700 border-green-200">
                          Yes
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </TableCell>
                    <TableCell className="text-center">
                      {cal.is_active ? (
                        <Badge variant="outline" className="bg-green-50 text-green-700 border-green-200">
                          Active
                        </Badge>
                      ) : (
                        <Badge variant="outline" className="bg-gray-50 text-gray-500 border-gray-200">
                          Inactive
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Generate Periods"
                          onClick={() => openGenerate(cal.id)}
                        >
                          <CalendarPlus className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Edit"
                          onClick={() => openEdit(cal)}
                        >
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Delete"
                          onClick={() => handleDelete(cal)}
                        >
                          <Trash2 className="h-4 w-4 text-red-500" />
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* ---- Create / Edit Dialog ---- */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{editingId ? "Edit Calendar" : "New Calendar"}</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label>Name</Label>
                <Input
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="Monthly Payroll"
                />
              </div>
              <div className="space-y-1.5">
                <Label>Code</Label>
                <Input
                  value={form.code}
                  onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
                  placeholder="MON_IN"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label>Description</Label>
              <Input
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label>Country Code</Label>
                <Select
                  value={form.country_code}
                  onValueChange={(v) => setForm({ ...form, country_code: v })}
                >
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="IN">IN — India</SelectItem>
                    <SelectItem value="US">US — United States</SelectItem>
                    <SelectItem value="GB">GB — United Kingdom</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>Timezone</Label>
                <Input
                  value={form.timezone}
                  onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-4">
              <div className="space-y-1.5">
                <Label>Period Type</Label>
                <Select
                  value={form.period_type}
                  onValueChange={(v) => setForm({ ...form, period_type: v })}
                >
                  <SelectTrigger><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="monthly">Monthly</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label>Pay Day (1-28)</Label>
                <Input
                  type="number"
                  min={1}
                  max={28}
                  value={form.pay_day}
                  onChange={(e) => setForm({ ...form, pay_day: e.target.value })}
                />
              </div>
              <div className="space-y-1.5">
                <Label>Cutoff Day (1-28)</Label>
                <Input
                  type="number"
                  min={1}
                  max={28}
                  value={form.cutoff_day}
                  onChange={(e) => setForm({ ...form, cutoff_day: e.target.value })}
                />
              </div>
            </div>

            <div className="flex gap-6">
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                />
                Active
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={form.is_default}
                  onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
                />
                Default calendar
              </label>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={handleSave} disabled={saving || !form.name || !form.code}>
                {saving ? "Saving…" : editingId ? "Update" : "Create"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* ---- Generate Periods Dialog ---- */}
      <Dialog open={genDialogOpen} onOpenChange={setGenDialogOpen}>
        <DialogContent className="max-w-sm">
          <DialogHeader>
            <DialogTitle>Generate FY Periods</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 pt-2">
            {availableYears.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No available FY years to generate (all generated already).
              </p>
            ) : (
              <>
                <div className="space-y-1.5">
                  <Label>Financial Year</Label>
                  <Select
                    value={selectedYear != null ? String(selectedYear) : ""}
                    onValueChange={(v) => setSelectedYear(Number(v))}
                  >
                    <SelectTrigger><SelectValue placeholder="Select FY" /></SelectTrigger>
                    <SelectContent>
                      {availableYears.map((y) => (
                        <SelectItem key={y} value={String(y)}>
                          FY {y}–{y + 1}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="flex justify-end gap-2">
                  <Button variant="outline" onClick={() => setGenDialogOpen(false)}>
                    Cancel
                  </Button>
                  <Button
                    onClick={handleGenerate}
                    disabled={generating || selectedYear == null}
                  >
                    {generating ? "Generating…" : "Generate 12 Periods"}
                  </Button>
                </div>
              </>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
