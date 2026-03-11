"use client";

/**
 * Assign Salary Structure — /dashboard/employees/[id]/assign-salary
 * Form to assign a salary structure to an employee with CTC, dates, and reason.
 */

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { salaryStructuresApi, salaryAssignmentsApi } from "@/lib/api/compensation";
import { employeesApi } from "@/lib/api/employees";
import { parseApiError } from "@/lib/utils/parse-api-error";
import type { SalaryStructureListItem, Employee } from "@/lib/types";
import { ArrowLeft, Save } from "lucide-react";
import { toast } from "sonner";

export default function AssignSalaryPage() {
  const params = useParams();
  const router = useRouter();
  const employeeId = params.id as string;

  const [employee, setEmployee] = useState<Employee | null>(null);
  const [structures, setStructures] = useState<SalaryStructureListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Form state
  const [structureId, setStructureId] = useState("");
  const [annualCtc, setAnnualCtc] = useState("");
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [effectiveTo, setEffectiveTo] = useState("");
  const [reason, setReason] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const [emp, structs] = await Promise.all([
          employeesApi.get(employeeId),
          salaryStructuresApi.list({ is_active: "true" }),
        ]);
        setEmployee(emp);
        setStructures(structs.results);
      } catch {
        toast.error("Failed to load data");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [employeeId]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    if (!structureId) {
      toast.error("Please select a salary structure");
      return;
    }
    if (!annualCtc || Number(annualCtc) <= 0) {
      toast.error("Please enter a valid Annual CTC");
      return;
    }
    if (!effectiveFrom) {
      toast.error("Please enter an effective date");
      return;
    }

    setSaving(true);
    try {
      await salaryAssignmentsApi.create(employeeId, {
        structure: structureId,
        annual_ctc: annualCtc,
        effective_from: effectiveFrom,
        effective_to: effectiveTo || null,
        reason,
      });
      toast.success("Salary structure assigned successfully");
      router.push(`/dashboard/employees/${employeeId}?tab=salary`);
    } catch (err) {
      toast.error(parseApiError((err as { body?: unknown })?.body, "Failed to assign salary structure"));
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link href={`/dashboard/employees/${employeeId}`}>
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-5 w-5" />
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-bold">Assign Salary Structure</h1>
          {employee && (
            <p className="text-sm text-muted-foreground">
              {employee.full_name} ({employee.employee_id})
            </p>
          )}
        </div>
      </div>

      <form onSubmit={handleSubmit}>
        <Card>
          <CardHeader>
            <CardTitle>Assignment Details</CardTitle>
            <CardDescription>
              Select a salary structure and specify CTC and effective dates.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Structure + CTC row */}
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Salary Structure *</Label>
                <Select value={structureId} onValueChange={setStructureId}>
                  <SelectTrigger>
                    <SelectValue placeholder="Select a structure" />
                  </SelectTrigger>
                  <SelectContent>
                    {structures.map((s) => (
                      <SelectItem key={s.id} value={s.id}>
                        {s.name} ({s.code})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label>Annual CTC *</Label>
                <Input
                  type="number"
                  min="0"
                  step="0.01"
                  placeholder="e.g. 1200000"
                  value={annualCtc}
                  onChange={(e) => setAnnualCtc(e.target.value)}
                />
              </div>
            </div>

            {/* Dates row */}
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="space-y-1.5">
                <Label>Effective From *</Label>
                <Input
                  type="date"
                  value={effectiveFrom}
                  onChange={(e) => setEffectiveFrom(e.target.value)}
                />
              </div>

              <div className="space-y-1.5">
                <Label>Effective To</Label>
                <Input
                  type="date"
                  value={effectiveTo}
                  onChange={(e) => setEffectiveTo(e.target.value)}
                />
                <p className="text-xs text-muted-foreground">
                  Leave blank if this is an open-ended assignment
                </p>
              </div>
            </div>

            {/* Reason */}
            <div className="space-y-1.5">
              <Label>Reason</Label>
              <Input
                placeholder="e.g. Annual appraisal, Joining salary, Promotion"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>

            {/* Actions */}
            <div className="flex justify-end gap-3 pt-4">
              <Link href={`/dashboard/employees/${employeeId}`}>
                <Button type="button" variant="outline">
                  Cancel
                </Button>
              </Link>
              <Button type="submit" disabled={saving}>
                <Save className="mr-2 h-4 w-4" />
                {saving ? "Assigning…" : "Assign Structure"}
              </Button>
            </div>
          </CardContent>
        </Card>
      </form>
    </div>
  );
}
