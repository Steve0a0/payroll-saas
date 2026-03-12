"use client";

/**
 * Variable Inputs page — /dashboard/payroll/variable-inputs
 *
 * Manage per-employee variable earnings / deductions for a pay period.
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
import { payPeriodsApi, variableInputsApi } from "@/lib/api/payroll";
import type { PayPeriodListItem, VariableInputListItem } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Plus, Trash2, RefreshCw } from "lucide-react";
import { toast } from "sonner";

const SOURCE_BADGE: Record<string, { className: string; label: string }> = {
  manual: { className: "bg-blue-100 text-blue-800", label: "Manual" },
  csv_upload: { className: "bg-purple-100 text-purple-800", label: "CSV" },
  api_sync: { className: "bg-teal-100 text-teal-800", label: "API" },
};

export default function VariableInputsPage() {
  const [periods, setPeriods] = useState<PayPeriodListItem[]>([]);
  const [selectedPeriod, setSelectedPeriod] = useState<string>("");
  const [records, setRecords] = useState<VariableInputListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);

  // Form state
  const [formEmployee, setFormEmployee] = useState("");
  const [formComponent, setFormComponent] = useState("");
  const [formAmount, setFormAmount] = useState("0");
  const [formDescription, setFormDescription] = useState("");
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

  // Load variable input records when period changes
  const loadRecords = useCallback(async () => {
    if (!selectedPeriod) return;
    setLoading(true);
    try {
      const data = await variableInputsApi.list({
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
    if (!selectedPeriod || !formEmployee.trim() || !formComponent.trim()) {
      toast.error("Employee UUID and Component UUID are required.");
      return;
    }
    setSaving(true);
    try {
      await variableInputsApi.create({
        pay_period: selectedPeriod,
        employee: formEmployee.trim(),
        component: formComponent.trim(),
        amount: formAmount,
        description: formDescription,
      });
      toast.success("Variable input created.");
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
    if (!confirm("Delete this variable input?")) return;
    try {
      await variableInputsApi.delete(id);
      toast.success("Deleted.");
      loadRecords();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  };

  const resetForm = () => {
    setFormEmployee("");
    setFormComponent("");
    setFormAmount("0");
    setFormDescription("");
  };

  const currentPeriod = periods.find((p) => p.id === selectedPeriod);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Variable Inputs</h1>
          <p className="text-sm text-muted-foreground">
            Manage variable earnings &amp; deductions per employee per period.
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
            Add Input
          </Button>
        </div>
      </div>

      {/* Period selector */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Select Pay Period</CardTitle>
          <CardDescription>
            Only OPEN periods are shown.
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
              No variable inputs for this period.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Employee</TableHead>
                  <TableHead>Component</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead>Type</TableHead>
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
                      <TableCell>{r.component_code}</TableCell>
                      <TableCell className="text-right">{r.amount}</TableCell>
                      <TableCell>
                        <Badge variant="outline" className="capitalize">
                          {r.input_type || "—"}
                        </Badge>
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
            <DialogTitle>Add Variable Input</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label htmlFor="vi-emp">Employee UUID</Label>
              <Input
                id="vi-emp"
                value={formEmployee}
                onChange={(e) => setFormEmployee(e.target.value)}
                placeholder="Employee UUID"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="vi-comp">Component UUID</Label>
              <Input
                id="vi-comp"
                value={formComponent}
                onChange={(e) => setFormComponent(e.target.value)}
                placeholder="Salary component UUID"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="grid gap-2">
                <Label>Amount</Label>
                <Input
                  type="number"
                  step="0.01"
                  min="0"
                  value={formAmount}
                  onChange={(e) => setFormAmount(e.target.value)}
                />
              </div>
              <div className="grid gap-2">
                <Label>Description</Label>
                <Input
                  value={formDescription}
                  onChange={(e) => setFormDescription(e.target.value)}
                  placeholder="Optional note"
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
