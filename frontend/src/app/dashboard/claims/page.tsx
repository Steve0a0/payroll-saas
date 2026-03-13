"use client";

import { useEffect, useState, useCallback } from "react";
import { useAuth } from "@/lib/auth/context";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { claimsApi, claimTypesApi } from "@/lib/api/claims";
import { payPeriodsApi } from "@/lib/api/payroll";
import type {
  ClaimListItem,
  ClaimDetail,
  ClaimType,
  ClaimAttachment,
  ClaimStatusType,
  PayPeriodListItem,
} from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import {
  Plus,
  Send,
  XCircle,
  CheckCircle,
  Ban,
  Eye,
  Paperclip,
  Upload,
  Trash2,
  Download,
  RefreshCw,
} from "lucide-react";
import { toast } from "sonner";

/* ------------------------------------------------------------------ helpers */

const STATUS_COLORS: Record<ClaimStatusType, string> = {
  draft: "bg-gray-100 text-gray-700",
  submitted: "bg-blue-100 text-blue-700",
  under_review: "bg-yellow-100 text-yellow-700",
  approved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
  paid: "bg-emerald-100 text-emerald-700",
  cancelled: "bg-gray-200 text-gray-500",
};

function StatusBadge({ status }: { status: ClaimStatusType }) {
  const cls = STATUS_COLORS[status] || "";
  return (
    <Badge className={cls} variant="outline">
      {status.replace("_", " ").toUpperCase()}
    </Badge>
  );
}

const APPROVER_ROLES = new Set([
  "company_admin",
  "hr",
  "payroll_admin",
  "finance",
]);

/* ------------------------------------------------------------------ page */

export default function ClaimsPage() {
  const { user } = useAuth();
  const isApprover =
    (user?.role_code && APPROVER_ROLES.has(user.role_code)) || false;

  const [claims, setClaims] = useState<ClaimListItem[]>([]);
  const [claimTypes, setClaimTypes] = useState<ClaimType[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("all");

  // Dialogs
  const [createOpen, setCreateOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [approveOpen, setApproveOpen] = useState(false);
  const [rejectOpen, setRejectOpen] = useState(false);

  // Selected claim detail
  const [selected, setSelected] = useState<ClaimDetail | null>(null);
  const [attachments, setAttachments] = useState<ClaimAttachment[]>([]);

  // Create form
  const [formType, setFormType] = useState("");
  const [formDate, setFormDate] = useState("");
  const [formTitle, setFormTitle] = useState("");
  const [formDesc, setFormDesc] = useState("");
  const [formAmount, setFormAmount] = useState("");

  // Approve form
  const [approvedAmount, setApprovedAmount] = useState("");
  const [approveNotes, setApproveNotes] = useState("");
  const [approvePayPeriod, setApprovePayPeriod] = useState<string>("");
  const [payPeriods, setPayPeriods] = useState<PayPeriodListItem[]>([]);

  // Reject form
  const [rejectReason, setRejectReason] = useState("");

  const loadClaims = useCallback(async () => {
    try {
      setLoading(true);
      const params: Record<string, string> = {};
      if (statusFilter !== "all") params.status = statusFilter;
      const data = await claimsApi.list(params);
      setClaims(data.results);
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  const loadClaimTypes = useCallback(async () => {
    try {
      const data = await claimTypesApi.list();
      setClaimTypes(data.results.filter((ct) => ct.is_active));
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    loadClaims();
    loadClaimTypes();
  }, [loadClaims, loadClaimTypes]);

  async function openDetail(id: string) {
    try {
      const [detail, atts] = await Promise.all([
        claimsApi.get(id),
        claimsApi.listAttachments(id),
      ]);
      setSelected(detail);
      setAttachments(atts);
      setDetailOpen(true);
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  // ----- Create -----
  function resetCreateForm() {
    setFormType("");
    setFormDate("");
    setFormTitle("");
    setFormDesc("");
    setFormAmount("");
  }

  async function handleCreate() {
    try {
      await claimsApi.create({
        claim_type: formType,
        claim_date: formDate,
        title: formTitle,
        description: formDesc,
        claimed_amount: formAmount,
      });
      toast.success("Draft claim created.");
      setCreateOpen(false);
      resetCreateForm();
      loadClaims();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  // ----- Actions -----
  async function handleSubmit(id: string) {
    try {
      await claimsApi.submit(id);
      toast.success("Claim submitted for approval.");
      loadClaims();
      setDetailOpen(false);
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  async function handleCancel(id: string) {
    try {
      await claimsApi.cancel(id);
      toast.success("Claim cancelled.");
      loadClaims();
      setDetailOpen(false);
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  async function openApprove(claim: ClaimDetail) {
    setSelected(claim);
    setApprovedAmount(claim.claimed_amount);
    setApproveNotes("");
    setApprovePayPeriod("");
    try {
      const pp = await payPeriodsApi.list({ status: "open" });
      setPayPeriods(pp.results);
    } catch {
      /* ignore */
    }
    setApproveOpen(true);
  }

  async function handleApprove() {
    if (!selected) return;
    try {
      await claimsApi.approve(selected.id, {
        approved_amount: approvedAmount,
        notes: approveNotes,
        pay_period: approvePayPeriod || null,
      });
      toast.success("Claim approved.");
      setApproveOpen(false);
      setDetailOpen(false);
      loadClaims();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  function openReject(claim: ClaimDetail) {
    setSelected(claim);
    setRejectReason("");
    setRejectOpen(true);
  }

  async function handleReject() {
    if (!selected) return;
    try {
      await claimsApi.reject(selected.id, rejectReason);
      toast.success("Claim rejected.");
      setRejectOpen(false);
      setDetailOpen(false);
      loadClaims();
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  // ----- Attachments -----
  async function handleUploadAttachment(claimId: string) {
    const input = document.createElement("input");
    input.type = "file";
    input.accept =
      ".pdf,.png,.jpg,.jpeg,.gif,.webp,.doc,.docx,.xls,.xlsx,.csv,.txt";
    input.onchange = async () => {
      const file = input.files?.[0];
      if (!file) return;
      try {
        await claimsApi.uploadAttachment(claimId, file);
        toast.success("Attachment uploaded.");
        // Refresh attachments
        const atts = await claimsApi.listAttachments(claimId);
        setAttachments(atts);
      } catch (err) {
        toast.error(parseApiError(err));
      }
    };
    input.click();
  }

  async function handleDeleteAttachment(claimId: string, attId: string) {
    try {
      await claimsApi.deleteAttachment(claimId, attId);
      toast.success("Attachment deleted.");
      const atts = await claimsApi.listAttachments(claimId);
      setAttachments(atts);
    } catch (err) {
      toast.error(parseApiError(err));
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {isApprover ? "Claims Management" : "My Claims"}
          </h1>
          <p className="text-muted-foreground">
            {isApprover
              ? "Review and manage expense reimbursement claims."
              : "Submit and track your expense claims."}
          </p>
        </div>
        <div className="flex gap-2">
          <Select value={statusFilter} onValueChange={setStatusFilter}>
            <SelectTrigger className="w-[140px]">
              <SelectValue placeholder="All Statuses" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All Statuses</SelectItem>
              <SelectItem value="draft">Draft</SelectItem>
              <SelectItem value="submitted">Submitted</SelectItem>
              <SelectItem value="approved">Approved</SelectItem>
              <SelectItem value="rejected">Rejected</SelectItem>
              <SelectItem value="paid">Paid</SelectItem>
              <SelectItem value="cancelled">Cancelled</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline" size="icon" onClick={loadClaims}>
            <RefreshCw className="h-4 w-4" />
          </Button>
          {/* Create dialog */}
          <Dialog
            open={createOpen}
            onOpenChange={(open) => {
              setCreateOpen(open);
              if (!open) resetCreateForm();
            }}
          >
            <DialogTrigger asChild>
              <Button size="sm">
                <Plus className="mr-1 h-4 w-4" /> New Claim
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-lg">
              <DialogHeader>
                <DialogTitle>Create Draft Claim</DialogTitle>
              </DialogHeader>
              <div className="grid gap-4 py-4">
                <div>
                  <Label>Claim Type</Label>
                  <Select value={formType} onValueChange={setFormType}>
                    <SelectTrigger>
                      <SelectValue placeholder="Select type..." />
                    </SelectTrigger>
                    <SelectContent>
                      {claimTypes.map((ct) => (
                        <SelectItem key={ct.id} value={ct.id}>
                          {ct.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label>Expense Date</Label>
                    <Input
                      type="date"
                      value={formDate}
                      onChange={(e) => setFormDate(e.target.value)}
                    />
                  </div>
                  <div>
                    <Label>Amount</Label>
                    <Input
                      type="number"
                      value={formAmount}
                      onChange={(e) => setFormAmount(e.target.value)}
                      placeholder="0.00"
                    />
                  </div>
                </div>
                <div>
                  <Label>Title</Label>
                  <Input
                    value={formTitle}
                    onChange={(e) => setFormTitle(e.target.value)}
                    placeholder="Brief expense title"
                  />
                </div>
                <div>
                  <Label>Description</Label>
                  <Textarea
                    value={formDesc}
                    onChange={(e) => setFormDesc(e.target.value)}
                    placeholder="Details about the expense..."
                    rows={3}
                  />
                </div>
              </div>
              <DialogFooter>
                <Button
                  variant="outline"
                  onClick={() => setCreateOpen(false)}
                >
                  Cancel
                </Button>
                <Button onClick={handleCreate}>Create Draft</Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </div>

      {/* Claims table */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm text-muted-foreground uppercase tracking-wider">
            {isApprover ? "All Company Claims" : "Your Claims"}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-sm text-muted-foreground py-8 text-center">
              Loading...
            </p>
          ) : claims.length === 0 ? (
            <p className="text-sm text-muted-foreground py-8 text-center">
              No claims found.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Type</TableHead>
                  {isApprover && <TableHead>Employee</TableHead>}
                  <TableHead>Date</TableHead>
                  <TableHead className="text-right">Amount</TableHead>
                  <TableHead className="text-right">Approved</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>
                    <Paperclip className="h-4 w-4" />
                  </TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {claims.map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="font-medium max-w-[200px] truncate">
                      {c.title}
                    </TableCell>
                    <TableCell className="text-xs">{c.claim_type_name}</TableCell>
                    {isApprover && (
                      <TableCell className="text-xs">
                        {c.employee_name}
                      </TableCell>
                    )}
                    <TableCell className="text-xs">{c.claim_date}</TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {Number(c.claimed_amount).toLocaleString()}
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs">
                      {c.approved_amount
                        ? Number(c.approved_amount).toLocaleString()
                        : "—"}
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={c.status} />
                    </TableCell>
                    <TableCell className="text-xs text-center">
                      {c.attachment_count}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() => openDetail(c.id)}
                      >
                        <Eye className="h-4 w-4" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Detail Dialog */}
      <Dialog open={detailOpen} onOpenChange={setDetailOpen}>
        <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              {selected?.title || "Claim Detail"}
            </DialogTitle>
          </DialogHeader>
          {selected && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">Status:</span>{" "}
                  <StatusBadge status={selected.status} />
                </div>
                <div>
                  <span className="text-muted-foreground">Type:</span>{" "}
                  {selected.claim_type_name}
                </div>
                <div>
                  <span className="text-muted-foreground">Expense Date:</span>{" "}
                  {selected.claim_date}
                </div>
                <div>
                  <span className="text-muted-foreground">Claimed:</span>{" "}
                  <span className="font-mono">
                    {selected.currency}{" "}
                    {Number(selected.claimed_amount).toLocaleString()}
                  </span>
                </div>
                {selected.approved_amount && (
                  <div>
                    <span className="text-muted-foreground">Approved:</span>{" "}
                    <span className="font-mono">
                      {selected.currency}{" "}
                      {Number(selected.approved_amount).toLocaleString()}
                    </span>
                  </div>
                )}
                {selected.employee_name && (
                  <div>
                    <span className="text-muted-foreground">Employee:</span>{" "}
                    {selected.employee_name}
                  </div>
                )}
              </div>

              {selected.description && (
                <div className="text-sm">
                  <span className="text-muted-foreground">Description:</span>
                  <p className="mt-1">{selected.description}</p>
                </div>
              )}

              {selected.approval_notes && (
                <div className="text-sm">
                  <span className="text-muted-foreground">
                    Approval Notes:
                  </span>
                  <p className="mt-1">{selected.approval_notes}</p>
                </div>
              )}

              {selected.rejection_reason && (
                <div className="text-sm text-red-600">
                  <span className="font-medium">Rejection Reason:</span>
                  <p className="mt-1">{selected.rejection_reason}</p>
                </div>
              )}

              {/* Attachments */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <h4 className="text-sm font-medium">Attachments</h4>
                  {selected.status === "draft" && (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleUploadAttachment(selected.id)}
                    >
                      <Upload className="mr-1 h-3 w-3" /> Upload
                    </Button>
                  )}
                </div>
                {attachments.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No attachments
                  </p>
                ) : (
                  <div className="space-y-1">
                    {attachments.map((att) => (
                      <div
                        key={att.id}
                        className="flex items-center gap-2 text-xs border rounded px-2 py-1"
                      >
                        <Paperclip className="h-3 w-3 text-muted-foreground" />
                        <span className="flex-1 truncate">
                          {att.original_filename}
                        </span>
                        <span className="text-muted-foreground">
                          {(att.file_size / 1024).toFixed(0)} KB
                        </span>
                        <a
                          href={claimsApi.downloadAttachmentUrl(
                            selected.id,
                            att.id,
                          )}
                          target="_blank"
                          rel="noreferrer"
                        >
                          <Download className="h-3 w-3" />
                        </a>
                        {selected.status === "draft" && (
                          <button
                            onClick={() =>
                              handleDeleteAttachment(selected.id, att.id)
                            }
                          >
                            <Trash2 className="h-3 w-3 text-red-500" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Action Log (read-only) */}
              {selected.action_logs && selected.action_logs.length > 0 && (
                <div>
                  <h4 className="text-sm font-medium mb-2">Action History</h4>
                  <div className="space-y-1 text-xs">
                    {selected.action_logs.map((log) => (
                      <div
                        key={log.id}
                        className="flex gap-2 border-l-2 border-muted pl-2"
                      >
                        <span className="text-muted-foreground">
                          {new Date(log.created_at).toLocaleString()}
                        </span>
                        <Badge variant="outline" className="text-[10px]">
                          {log.action}
                        </Badge>
                        {log.actor_email && (
                          <span className="text-muted-foreground">
                            by {log.actor_email}
                          </span>
                        )}
                        {log.notes && <span>{log.notes}</span>}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Action buttons */}
              <div className="flex gap-2 justify-end pt-2 border-t">
                {selected.status === "draft" && (
                  <>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => handleCancel(selected.id)}
                    >
                      <XCircle className="mr-1 h-3 w-3" /> Cancel
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => handleSubmit(selected.id)}
                    >
                      <Send className="mr-1 h-3 w-3" /> Submit
                    </Button>
                  </>
                )}
                {selected.status === "submitted" && !isApprover && (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleCancel(selected.id)}
                  >
                    <XCircle className="mr-1 h-3 w-3" /> Cancel
                  </Button>
                )}
                {(selected.status === "submitted" ||
                  selected.status === "under_review") &&
                  isApprover && (
                    <>
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={() => openReject(selected)}
                      >
                        <Ban className="mr-1 h-3 w-3" /> Reject
                      </Button>
                      <Button
                        size="sm"
                        onClick={() => openApprove(selected)}
                      >
                        <CheckCircle className="mr-1 h-3 w-3" /> Approve
                      </Button>
                    </>
                  )}
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Approve Dialog */}
      <Dialog open={approveOpen} onOpenChange={setApproveOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Approve Claim</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div>
              <Label>Approved Amount</Label>
              <Input
                type="number"
                value={approvedAmount}
                onChange={(e) => setApprovedAmount(e.target.value)}
              />
              <p className="text-xs text-muted-foreground mt-1">
                Claimed: {selected?.currency}{" "}
                {selected
                  ? Number(selected.claimed_amount).toLocaleString()
                  : ""}
              </p>
            </div>
            <div>
              <Label>Pay Period (optional)</Label>
              <Select
                value={approvePayPeriod}
                onValueChange={setApprovePayPeriod}
              >
                <SelectTrigger>
                  <SelectValue placeholder="Select period..." />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">No period</SelectItem>
                  {payPeriods.map((pp) => (
                    <SelectItem key={pp.id} value={pp.id}>
                      {pp.period_start} – {pp.period_end}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label>Notes</Label>
              <Textarea
                value={approveNotes}
                onChange={(e) => setApproveNotes(e.target.value)}
                rows={2}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setApproveOpen(false)}
            >
              Cancel
            </Button>
            <Button onClick={handleApprove}>Approve</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Reject Dialog */}
      <Dialog open={rejectOpen} onOpenChange={setRejectOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reject Claim</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div>
              <Label>Reason</Label>
              <Textarea
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Please provide a reason for rejection..."
                rows={3}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setRejectOpen(false)}
            >
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleReject}>
              Reject
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
