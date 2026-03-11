"use client";

/**
 * Salary Components management page — /dashboard/compensation/components
 */

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Card,
  CardContent,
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
import { salaryComponentsApi } from "@/lib/api/compensation";
import type { SalaryComponent } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Plus } from "lucide-react";
import { toast } from "sonner";

const TYPE_BADGE: Record<string, string> = {
  earning: "bg-green-100 text-green-800",
  deduction: "bg-red-100 text-red-800",
  employer_contribution: "bg-blue-100 text-blue-800",
};

export default function SalaryComponentsPage() {
  const [components, setComponents] = useState<SalaryComponent[]>([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: "",
    code: "",
    component_type: "earning",
    category: "other",
    taxability: "taxable",
    is_statutory: false,
    is_proratable: true,
    is_pf_wage: false,
    is_esic_wage: false,
    is_pt_wage: false,
    is_gross_component: true,
    description: "",
  });

  useEffect(() => {
    loadComponents();
  }, []);

  async function loadComponents() {
    setLoading(true);
    try {
      const data = await salaryComponentsApi.list();
      setComponents(data.results);
    } catch (err) {
      console.error(err);
      toast.error("Failed to load salary components");
    } finally {
      setLoading(false);
    }
  }

  async function handleCreate() {
    setSaving(true);
    try {
      await salaryComponentsApi.create(form as Record<string, unknown>);
      toast.success("Component created successfully");
      setDialogOpen(false);
      setForm({ name: "", code: "", component_type: "earning", category: "other", taxability: "taxable", is_statutory: false, is_proratable: true, is_pf_wage: false, is_esic_wage: false, is_pt_wage: false, is_gross_component: true, description: "" });
      await loadComponents();
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to create component");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold">Salary Components</h1>
              <p className="text-sm text-muted-foreground">
                Building blocks for salary structures (Basic, HRA, PF, etc.)
              </p>
            </div>
            <Button onClick={() => setDialogOpen(true)}>
              <Plus className="mr-2 h-4 w-4" />
              New Component
            </Button>
          </div>

          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Create Salary Component</DialogTitle>
                </DialogHeader>
                <div className="space-y-4 mt-2">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <Label>Name</Label>
                      <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Code</Label>
                      <Input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="e.g. BASIC" />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <Label>Type</Label>
                      <Select value={form.component_type} onValueChange={(v) => setForm({ ...form, component_type: v })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="earning">Earning</SelectItem>
                          <SelectItem value="deduction">Deduction</SelectItem>
                          <SelectItem value="employer_contribution">Employer Contribution</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label>Category</Label>
                      <Select value={form.category} onValueChange={(v) => setForm({ ...form, category: v })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="basic">Basic</SelectItem>
                          <SelectItem value="hra">HRA</SelectItem>
                          <SelectItem value="da">DA</SelectItem>
                          <SelectItem value="conveyance">Conveyance</SelectItem>
                          <SelectItem value="medical">Medical</SelectItem>
                          <SelectItem value="special">Special</SelectItem>
                          <SelectItem value="lta">LTA</SelectItem>
                          <SelectItem value="bonus">Bonus</SelectItem>
                          <SelectItem value="pf">PF</SelectItem>
                          <SelectItem value="esic">ESIC</SelectItem>
                          <SelectItem value="pt">Professional Tax</SelectItem>
                          <SelectItem value="tds">TDS</SelectItem>
                          <SelectItem value="other">Other</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-1.5">
                      <Label>Taxability</Label>
                      <Select value={form.taxability} onValueChange={(v) => setForm({ ...form, taxability: v })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="taxable">Fully Taxable</SelectItem>
                          <SelectItem value="exempt">Fully Exempt</SelectItem>
                          <SelectItem value="partial">Partially Taxable</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label>Description</Label>
                      <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
                    </div>
                  </div>

                  {/* Payroll semantic flags */}
                  <div className="space-y-3 rounded-md border p-3">
                    <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">Payroll Flags</p>
                    <div className="grid grid-cols-2 gap-3">
                      {[
                        { key: "is_statutory", label: "Statutory (govt-mandated)" },
                        { key: "is_proratable", label: "Proratable (LOP / mid-month)" },
                        { key: "is_pf_wage", label: "PF Wage" },
                        { key: "is_esic_wage", label: "ESIC Wage" },
                        { key: "is_pt_wage", label: "PT Wage" },
                        { key: "is_gross_component", label: "Part of Gross" },
                      ].map((flag) => (
                        <label key={flag.key} className="flex items-center gap-2 text-sm cursor-pointer">
                          <input
                            type="checkbox"
                            checked={(form as Record<string, boolean>)[flag.key]}
                            onChange={(e) => setForm({ ...form, [flag.key]: e.target.checked })}
                            className="rounded"
                          />
                          {flag.label}
                        </label>
                      ))}
                    </div>
                  </div>

                  <div className="flex justify-end">
                    <Button onClick={handleCreate} disabled={saving}>
                      {saving ? "Creating..." : "Create"}
                    </Button>
                  </div>
                </div>
              </DialogContent>
          </Dialog>

          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Code</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Category</TableHead>
                    <TableHead>Taxable</TableHead>
                    <TableHead>Statutory</TableHead>
                    <TableHead>PF Wage</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {loading ? (
                    <TableRow>
                      <TableCell colSpan={8} className="text-center py-10 text-muted-foreground">
                        Loading...
                      </TableCell>
                    </TableRow>
                  ) : components.length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={8} className="text-center py-10 text-muted-foreground">
                        No salary components yet. Seed them via the management command or create one above.
                      </TableCell>
                    </TableRow>
                  ) : (
                    components.map((c) => (
                      <TableRow key={c.id}>
                        <TableCell className="font-medium">{c.name}</TableCell>
                        <TableCell className="font-mono text-sm">{c.code}</TableCell>
                        <TableCell>
                          <Badge variant="secondary" className={TYPE_BADGE[c.component_type] || ""}>
                            {c.component_type.replace("_", " ")}
                          </Badge>
                        </TableCell>
                        <TableCell className="capitalize">{c.category}</TableCell>
                        <TableCell className="capitalize">{c.taxability}</TableCell>
                        <TableCell>{c.is_statutory ? "Yes" : "No"}</TableCell>
                        <TableCell>{c.is_pf_wage ? "Yes" : "—"}</TableCell>
                        <TableCell>
                          <Badge variant="secondary" className={c.is_active ? "bg-green-100 text-green-800" : "bg-gray-100"}>
                            {c.is_active ? "Active" : "Inactive"}
                          </Badge>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
  );
}
