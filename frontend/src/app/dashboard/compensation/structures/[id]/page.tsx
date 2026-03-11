"use client";

/**
 * Salary Structure detail — /dashboard/compensation/structures/[id]
 *
 * View and edit a salary structure and its component lines.
 */

import { useState, useEffect, use } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { salaryComponentsApi, salaryStructuresApi } from "@/lib/api/compensation";
import { parseApiError } from "@/lib/utils/parse-api-error";
import type { SalaryComponent, SalaryStructure } from "@/lib/types";
import { ArrowLeft, Plus, Trash2, Save, Loader2 } from "lucide-react";
import { toast } from "sonner";

interface LineItem {
  component: string;
  calc_type: "flat" | "pct_ctc" | "pct_basic";
  value: string;
  sort_order: number;
}

const CALC_TYPE_LABELS: Record<string, string> = {
  flat: "Flat Amount",
  pct_ctc: "% of CTC",
  pct_basic: "% of Basic",
};

export default function StructureDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();

  const [structure, setStructure] = useState<SalaryStructure | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Editable fields
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [description, setDescription] = useState("");
  const [isActive, setIsActive] = useState(true);

  // Lines
  const [lines, setLines] = useState<LineItem[]>([]);

  // Available components
  const [components, setComponents] = useState<SalaryComponent[]>([]);

  useEffect(() => {
    loadStructure();
    salaryComponentsApi
      .list()
      .then((r) => setComponents(r.results.filter((c) => c.is_active)))
      .catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function loadStructure() {
    setLoading(true);
    try {
      const data = await salaryStructuresApi.get(id);
      setStructure(data);
      setName(data.name);
      setCode(data.code);
      setDescription(data.description || "");
      setIsActive(data.is_active);
      setLines(
        data.lines.map((l) => ({
          component: l.component,
          calc_type: l.calc_type,
          value: l.value,
          sort_order: l.sort_order,
        })),
      );
    } catch {
      toast.error("Failed to load salary structure");
    } finally {
      setLoading(false);
    }
  }

  function addLine() {
    setLines((prev) => [
      ...prev,
      {
        component: "",
        calc_type: "pct_ctc",
        value: "",
        sort_order: prev.length + 1,
      },
    ]);
  }

  function updateLine(index: number, field: keyof LineItem, value: string | number) {
    setLines((prev) =>
      prev.map((l, i) => (i === index ? { ...l, [field]: value } : l)),
    );
  }

  function removeLine(index: number) {
    setLines((prev) => prev.filter((_, i) => i !== index));
  }

  function getComponentName(cid: string) {
    // Try loaded components first, then fall back to structure data
    const fromList = components.find((c) => c.id === cid);
    if (fromList) return fromList.name;
    const fromStructure = structure?.lines.find((l) => l.component === cid);
    return fromStructure?.component_name ?? "";
  }

  const usedComponentIds = new Set(lines.map((l) => l.component));

  async function handleSave() {
    if (!name.trim()) {
      toast.error("Structure name is required");
      return;
    }
    if (!code.trim()) {
      toast.error("Structure code is required");
      return;
    }

    setSaving(true);
    try {
      await salaryStructuresApi.update(id, {
        name,
        code,
        description,
        is_active: isActive,
        lines: lines.map((l, i) => ({
          component: l.component,
          calc_type: l.calc_type,
          value: l.value,
          sort_order: i + 1,
        })),
      });
      toast.success("Salary structure updated");
      await loadStructure();
    } catch (err: any) {
      const msg = parseApiError(err?.body, "Failed to update structure");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!confirm("Are you sure you want to delete this structure?")) return;
    try {
      await salaryStructuresApi.delete(id);
      toast.success("Structure deleted");
      router.push("/dashboard/compensation/structures");
    } catch (err: any) {
      const msg = parseApiError(err?.body, "Failed to delete structure");
      toast.error(msg);
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!structure) {
    return (
      <div className="text-center py-20 text-muted-foreground">
        Structure not found
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Link href="/dashboard/compensation/structures">
            <Button variant="ghost" size="icon">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold">{structure.name}</h1>
            <p className="text-sm text-muted-foreground font-mono">{structure.code}</p>
          </div>
        </div>
        <Button variant="destructive" size="sm" onClick={handleDelete}>
          Delete
        </Button>
      </div>

      {/* Meta */}
      <Card>
        <CardHeader>
          <CardTitle>Structure Details</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="space-y-1.5">
              <Label>Name</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label>Code</Label>
              <Input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Description</Label>
              <Input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <div className="space-y-1.5">
              <Label>Status</Label>
              <Select
                value={isActive ? "active" : "inactive"}
                onValueChange={(v) => setIsActive(v === "active")}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="active">Active</SelectItem>
                  <SelectItem value="inactive">Inactive</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Lines */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Component Lines</CardTitle>
          <Button variant="outline" size="sm" onClick={addLine}>
            <Plus className="mr-2 h-4 w-4" />
            Add Component
          </Button>
        </CardHeader>
        <CardContent className="p-0">
          {lines.length === 0 ? (
            <div className="text-center py-10 text-muted-foreground">
              No component lines. Click &quot;Add Component&quot; to add one.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-[30px]">#</TableHead>
                    <TableHead>Component</TableHead>
                    <TableHead>Calculation Type</TableHead>
                    <TableHead>Value</TableHead>
                    <TableHead className="w-[50px]" />
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {lines.map((line, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="text-muted-foreground">
                        {idx + 1}
                      </TableCell>
                      <TableCell>
                        <Select
                          value={line.component}
                          onValueChange={(v) => updateLine(idx, "component", v)}
                        >
                          <SelectTrigger className="w-[200px]">
                            <SelectValue placeholder="Select component" />
                          </SelectTrigger>
                          <SelectContent>
                            {components
                              .filter(
                                (c) =>
                                  !usedComponentIds.has(c.id) ||
                                  c.id === line.component,
                              )
                              .map((c) => (
                                <SelectItem key={c.id} value={c.id}>
                                  {c.name} ({c.code})
                                </SelectItem>
                              ))}
                          </SelectContent>
                        </Select>
                      </TableCell>
                      <TableCell>
                        <Select
                          value={line.calc_type}
                          onValueChange={(v) => updateLine(idx, "calc_type", v)}
                        >
                          <SelectTrigger className="w-[160px]">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {Object.entries(CALC_TYPE_LABELS).map(
                              ([k, label]) => (
                                <SelectItem key={k} value={k}>
                                  {label}
                                </SelectItem>
                              ),
                            )}
                          </SelectContent>
                        </Select>
                      </TableCell>
                      <TableCell>
                        <Input
                          type="number"
                          className="w-[120px]"
                          placeholder={
                            line.calc_type === "flat" ? "Amount" : "%"
                          }
                          value={line.value}
                          onChange={(e) =>
                            updateLine(idx, "value", e.target.value)
                          }
                        />
                      </TableCell>
                      <TableCell>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => removeLine(idx)}
                          className="text-muted-foreground hover:text-destructive"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Actions */}
      <div className="flex justify-end gap-3">
        <Link href="/dashboard/compensation/structures">
          <Button variant="outline">Cancel</Button>
        </Link>
        <Button onClick={handleSave} disabled={saving}>
          <Save className="mr-2 h-4 w-4" />
          {saving ? "Saving..." : "Save Changes"}
        </Button>
      </div>
    </div>
  );
}
