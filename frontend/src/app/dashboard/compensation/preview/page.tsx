"use client";

/**
 * Salary Preview (calculator) — /dashboard/compensation/preview
 * Select a structure + enter CTC → see the full monthly/annual breakdown.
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
  TableFooter,
} from "@/components/ui/table";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { salaryStructuresApi, salaryPreviewApi } from "@/lib/api/compensation";
import type { SalaryBreakdown, SalaryStructureListItem } from "@/lib/types";
import { Calculator } from "lucide-react";
import { toast } from "sonner";

const TYPE_BADGE: Record<string, string> = {
  earning: "bg-green-100 text-green-800",
  deduction: "bg-red-100 text-red-800",
  employer_contribution: "bg-blue-100 text-blue-800",
};

export default function SalaryPreviewPage() {
  const [structures, setStructures] = useState<SalaryStructureListItem[]>([]);
  const [selectedStructure, setSelectedStructure] = useState("");
  const [annualCtc, setAnnualCtc] = useState("");
  const [breakdown, setBreakdown] = useState<SalaryBreakdown | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    salaryStructuresApi.list({ is_active: "true" })
      .then((d) => setStructures(d.results))
      .catch(() => {});
  }, []);

  async function handlePreview() {
    if (!selectedStructure || !annualCtc) return;
    setLoading(true);
    setBreakdown(null);
    try {
      const data = await salaryPreviewApi.preview(selectedStructure, annualCtc);
      setBreakdown(data);
    } catch (err) {
      const msg = (err as { body?: { detail?: string } })?.body?.detail || "Failed to compute preview";
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  }

  const fmt = (v: string) => Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2 });

  return (
        <div className="space-y-6">
          <div>
            <h1 className="text-2xl font-bold">Salary Preview</h1>
            <p className="text-sm text-muted-foreground">
              Calculate monthly / annual breakdown before assigning
            </p>
          </div>

          {/* Input */}
          <Card>
            <CardContent className="pt-4">
              <div className="flex flex-wrap gap-4 items-end">
                <div className="min-w-[240px] space-y-1.5">
                  <Label>Salary Structure</Label>
                  <Select value={selectedStructure} onValueChange={setSelectedStructure}>
                    <SelectTrigger>
                      <SelectValue placeholder="Select structure" />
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
                <div className="min-w-[200px] space-y-1.5">
                  <Label>Annual CTC</Label>
                  <Input
                    type="number"
                    placeholder="e.g. 1200000"
                    value={annualCtc}
                    onChange={(e) => setAnnualCtc(e.target.value)}
                  />
                </div>
                <Button onClick={handlePreview} disabled={loading || !selectedStructure || !annualCtc}>
                  <Calculator className="mr-2 h-4 w-4" />
                  {loading ? "Computing..." : "Preview"}
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* Results */}
          {breakdown && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                <Card>
                  <CardContent className="pt-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase">Annual CTC</p>
                    <p className="text-2xl font-bold">{fmt(breakdown.annual_ctc)}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase">Monthly Gross</p>
                    <p className="text-2xl font-bold">{fmt(breakdown.totals.monthly_earnings)}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase">Monthly Deductions</p>
                    <p className="text-2xl font-bold text-red-600">{fmt(breakdown.totals.monthly_deductions)}</p>
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="pt-4">
                    <p className="text-xs font-semibold text-muted-foreground uppercase">Monthly Net</p>
                    <p className="text-2xl font-bold text-green-700">{fmt(breakdown.totals.monthly_net)}</p>
                  </CardContent>
                </Card>
              </div>

              <Card>
                <CardHeader>
                  <CardTitle>Component Breakdown</CardTitle>
                </CardHeader>
                <CardContent className="p-0">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Component</TableHead>
                        <TableHead>Type</TableHead>
                        <TableHead>Calculation</TableHead>
                        <TableHead className="text-right">Monthly</TableHead>
                        <TableHead className="text-right">Annual</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {breakdown.components.map((c) => (
                        <TableRow key={c.component_id}>
                          <TableCell>
                            <span className="font-medium">{c.component_name}</span>
                            <span className="ml-2 text-xs text-muted-foreground font-mono">
                              {c.component_code}
                            </span>
                          </TableCell>
                          <TableCell>
                            <Badge variant="secondary" className={TYPE_BADGE[c.component_type] || ""}>
                              {c.component_type.replace("_", " ")}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-sm">
                            {c.calc_type === "flat"
                              ? `Flat ${fmt(c.calc_value)}`
                              : c.calc_type === "pct_ctc"
                                ? `${c.calc_value}% of CTC`
                                : c.calc_type === "pct_basic"
                                  ? `${c.calc_value}% of Basic`
                                  : c.calc_type}
                          </TableCell>
                          <TableCell className="text-right font-mono">{fmt(c.monthly_amount)}</TableCell>
                          <TableCell className="text-right font-mono">{fmt(c.annual_amount)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                    <TableFooter>
                      <TableRow className="bg-green-50">
                        <TableCell colSpan={3} className="font-semibold">Total Earnings</TableCell>
                        <TableCell className="text-right font-mono font-semibold">{fmt(breakdown.totals.monthly_earnings)}</TableCell>
                        <TableCell className="text-right font-mono font-semibold">{fmt(breakdown.totals.annual_earnings)}</TableCell>
                      </TableRow>
                      <TableRow className="bg-red-50">
                        <TableCell colSpan={3} className="font-semibold">Total Deductions</TableCell>
                        <TableCell className="text-right font-mono font-semibold">{fmt(breakdown.totals.monthly_deductions)}</TableCell>
                        <TableCell className="text-right font-mono font-semibold">{fmt(breakdown.totals.annual_deductions)}</TableCell>
                      </TableRow>
                      <TableRow className="bg-blue-50">
                        <TableCell colSpan={3} className="font-semibold">Employer Contributions</TableCell>
                        <TableCell className="text-right font-mono font-semibold">—</TableCell>
                        <TableCell className="text-right font-mono font-semibold">{fmt(breakdown.totals.annual_employer_contributions)}</TableCell>
                      </TableRow>
                    </TableFooter>
                  </Table>
                </CardContent>
              </Card>
            </>
          )}
        </div>
  );
}
