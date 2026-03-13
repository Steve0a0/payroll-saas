"use client";

import { useEffect, useState, useCallback } from "react";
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
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { claimTypesApi } from "@/lib/api/claims";
import type { ClaimType } from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Plus, Pencil, Power } from "lucide-react";
import { toast } from "sonner";

export default function ClaimTypesPage() {
  const [types, setTypes] = useState<ClaimType[]>([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<ClaimType | null>(null);

  // Form state
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [taxability, setTaxability] = useState("non_taxable");
  const [maxPerClaim, setMaxPerClaim] = useState("");
  const [maxPerMonth, setMaxPerMonth] = useState("");
  const [requiresReceipt, setRequiresReceipt] = useState(true);
  const [requiresApproval, setRequiresApproval] = useState(true);

  const loadTypes = useCallback(async () => {
    try {
      setLoading(true);
      const data = await claimTypesApi.list();
      setTypes(data.results);
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTypes();
  }, [loadTypes]);

  function resetForm() {
    setCode("");
    setName("");
    setDescription("");
    setTaxability("non_taxable");
    setMaxPerClaim("");
    setMaxPerMonth("");
    setRequiresReceipt(true);
    setRequiresApproval(true);
    setEditing(null);
  }

  function openEdit(ct: ClaimType) {
    setEditing(ct);
    setCode(ct.code);
    setName(ct.name);
    setDescription(ct.description);
    setTaxability(ct.taxability);
    setMaxPerClaim(ct.max_amount_per_claim || "");
    setMaxPerMonth(ct.max_amount_per_month || "");
    setRequiresReceipt(ct.requires_receipt);
    setRequiresApproval(ct.requires_approval);
    setDialogOpen(true);
  }

  async function handleSave() {
    try {
      const payload: Record<string, unknown> = {
        code,
        name,
        description,
        taxability,
        requires_receipt: requiresReceipt,
        requires_approval: requiresApproval,
        max_amount_per_claim: maxPerClaim ? Number(maxPerClaim) : null,
        max_amount_per_month: maxPerMonth ? Number(maxPerMonth) : null,
      };
      if (editing) {
        await claimTypesApi.update(editing.id, payload as Partial<ClaimType>);
        toast.success("Claim type updated.");
      } else {
        await claimTypesApi.create(payload as Partial<ClaimType>);
        toast.success("Claim type created.");
      }
      setDialogOpen(false);
      resetForm();
      loadTypes();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  async function handleToggleActive(ct: ClaimType) {
    try {
      if (ct.is_active) {
        await claimTypesApi.deactivate(ct.id);
        toast.success(`${ct.name} deactivated.`);
      } else {
        await claimTypesApi.update(ct.id, { is_active: true });
        toast.success(`${ct.name} reactivated.`);
      }
      loadTypes();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  const taxabilityLabel: Record<string, string> = {
    taxable: "Taxable",
    non_taxable: "Non-Taxable",
    partial: "Partial",
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Claim Types</h1>
          <p className="text-muted-foreground">
            Define reimbursable expense categories for your company.
          </p>
        </div>
        <Dialog
          open={dialogOpen}
          onOpenChange={(open) => {
            setDialogOpen(open);
            if (!open) resetForm();
          }}
        >
          <DialogTrigger asChild>
            <Button size="sm">
              <Plus className="mr-1 h-4 w-4" /> New Claim Type
            </Button>
          </DialogTrigger>
          <DialogContent className="max-w-lg">
            <DialogHeader>
              <DialogTitle>
                {editing ? "Edit Claim Type" : "New Claim Type"}
              </DialogTitle>
            </DialogHeader>
            <div className="grid gap-4 py-4">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label>Code</Label>
                  <Input
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    placeholder="TRAVEL"
                    disabled={!!editing}
                  />
                </div>
                <div>
                  <Label>Name</Label>
                  <Input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Travel Reimbursement"
                  />
                </div>
              </div>
              <div>
                <Label>Description</Label>
                <Input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label>Taxability</Label>
                  <Select value={taxability} onValueChange={setTaxability}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="taxable">Taxable</SelectItem>
                      <SelectItem value="non_taxable">Non-Taxable</SelectItem>
                      <SelectItem value="partial">Partial</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label>Max per Claim</Label>
                  <Input
                    type="number"
                    value={maxPerClaim}
                    onChange={(e) => setMaxPerClaim(e.target.value)}
                    placeholder="Optional"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label>Max per Month</Label>
                  <Input
                    type="number"
                    value={maxPerMonth}
                    onChange={(e) => setMaxPerMonth(e.target.value)}
                    placeholder="Optional"
                  />
                </div>
                <div className="flex flex-col gap-2">
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={requiresReceipt}
                      onChange={(e) => setRequiresReceipt(e.target.checked)}
                    />
                    Requires Receipt
                  </label>
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={requiresApproval}
                      onChange={(e) => setRequiresApproval(e.target.checked)}
                    />
                    Requires Approval
                  </label>
                </div>
              </div>
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setDialogOpen(false)}>
                Cancel
              </Button>
              <Button onClick={handleSave}>
                {editing ? "Update" : "Create"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-sm text-muted-foreground uppercase tracking-wider">
            All Claim Types
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground py-8 text-center">
              Loading...
            </p>
          ) : types.length === 0 ? (
            <p className="text-sm text-muted-foreground py-8 text-center">
              No claim types defined yet.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead>Taxability</TableHead>
                  <TableHead>Receipt</TableHead>
                  <TableHead>Approval</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {types.map((ct) => (
                  <TableRow key={ct.id}>
                    <TableCell className="font-mono text-xs">
                      {ct.code}
                    </TableCell>
                    <TableCell>{ct.name}</TableCell>
                    <TableCell>
                      <Badge variant="outline">
                        {taxabilityLabel[ct.taxability] || ct.taxability}
                      </Badge>
                    </TableCell>
                    <TableCell>{ct.requires_receipt ? "Yes" : "No"}</TableCell>
                    <TableCell>
                      {ct.requires_approval ? "Yes" : "No"}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={ct.is_active ? "default" : "secondary"}
                      >
                        {ct.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() => openEdit(ct)}
                      >
                        <Pencil className="h-4 w-4" />
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() => handleToggleActive(ct)}
                      >
                        <Power className="h-4 w-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
