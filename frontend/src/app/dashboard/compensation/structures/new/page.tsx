"use client";

/**
 * New Salary Structure — /dashboard/compensation/structures/new
 *
 * Create a salary structure by picking components and defining
 * calculation rules (flat amount, % of CTC, % of Basic).
 */

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
import type { SalaryComponent } from "@/lib/types";
import { ArrowLeft, Plus, Trash2, Save } from "lucide-react";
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

export default function NewStructurePage() {
  const router = useRouter();
  const [saving, setSaving] = useState(false);

  // Structure meta
  const [name, setName] = useState("");
  const [code, setCode] = useState("");
  const [description, setDescription] = useState("");

  // Available components
  const [components, setComponents] = useState<SalaryComponent[]>([]);

  // Lines
  const [lines, setLines] = useState<LineItem[]>([]);

  useEffect(() => {
    salaryComponentsApi
      .list()
      .then((r) => setComponents(r.results.filter((c) => c.is_active)))
      .catch(() => toast.error("Failed to load salary components"));
  }, []);

  function handleNameChange(value: string) {
    setName(value);
    // Auto-generate code from name
    setCode(
      value
        .toUpperCase()
        .replace(/[^A-Z0-9]+/g, "_")
        .replace(/^_|_$/g, ""),
    );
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

  function getComponentName(id: string) {
    return components.find((c) => c.id === id)?.name ?? "";
  }

  // Components already added
  const usedComponentIds = new Set(lines.map((l) => l.component));

  async function handleCreate() {
    if (!name.trim()) {
      toast.error("Structure name is required");
      return;
    }
    if (!code.trim()) {
      toast.error("Structure code is required");
      return;
    }
    if (lines.length === 0) {
      toast.error("Add at least one component line");
      return;
    }
    for (const line of lines) {
      if (!line.component) {
        toast.error("Each line must have a component selected");
        return;
      }
      if (!line.value) {
        toast.error(`Enter a value for ${getComponentName(line.component) || "each line"}`);
        return;
      }
    }

    setSaving(true);
    try {
      await salaryStructuresApi.create({
        name,
        code,
        description,
        is_active: true,
        lines: lines.map((l, i) => ({
          component: l.component,
          calc_type: l.calc_type,
          value: l.value,
          sort_order: i + 1,
        })),
      });
      toast.success("Salary structure created successfully");
      router.push("/dashboard/compensation/structures");
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to create structure");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link href="/dashboard/compensation/structures">
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-4 w-4" />
          </Button>
        </Link>
        <h1 className="text-2xl font-bold">New Salary Structure</h1>
      </div>

      {/* Meta */}
      <Card>
        <CardHeader>
          <CardTitle>Structure Details</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-1.5">
              <Label>Name *</Label>
              <Input
                value={name}
                onChange={(e) => handleNameChange(e.target.value)}
                placeholder="e.g. Standard CTC"
              />
            </div>
            <div className="space-y-1.5">
              <Label>Code *</Label>
              <Input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
                placeholder="e.g. STANDARD_CTC"
              />
            </div>
            <div className="space-y-1.5">
              <Label>Description</Label>
              <Input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Optional description"
              />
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
              No component lines yet. Click &quot;Add Component&quot; to start building the structure.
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
                      <TableCell className="text-muted-foreground">{idx + 1}</TableCell>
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
                              .filter((c) => !usedComponentIds.has(c.id) || c.id === line.component)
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
                            {Object.entries(CALC_TYPE_LABELS).map(([k, label]) => (
                              <SelectItem key={k} value={k}>
                                {label}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </TableCell>
                      <TableCell>
                        <Input
                          type="number"
                          className="w-[120px]"
                          placeholder={line.calc_type === "flat" ? "Amount" : "%"}
                          value={line.value}
                          onChange={(e) => updateLine(idx, "value", e.target.value)}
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
        <Button onClick={handleCreate} disabled={saving}>
          <Save className="mr-2 h-4 w-4" />
          {saving ? "Creating..." : "Create Structure"}
        </Button>
      </div>
    </div>
  );
}
