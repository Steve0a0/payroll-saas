"use client";

/**
 * CSV Imports page — /dashboard/payroll/imports
 *
 * Upload attendance / variable-input CSV files, view upload history,
 * and inspect row-level errors.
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
import { payPeriodsApi, uploadBatchesApi } from "@/lib/api/payroll";
import type {
  PayPeriodListItem,
  UploadBatchListItem,
  UploadRowError,
  UploadStatus,
} from "@/lib/types";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { Upload, RefreshCw, AlertTriangle, ChevronDown, ChevronUp } from "lucide-react";
import { toast } from "sonner";

const STATUS_BADGE: Record<UploadStatus, { className: string; label: string }> = {
  received: { className: "bg-gray-100 text-gray-700", label: "Received" },
  validating: { className: "bg-blue-100 text-blue-700", label: "Validating" },
  failed: { className: "bg-red-100 text-red-700", label: "Failed" },
  partial: { className: "bg-amber-100 text-amber-800", label: "Partial" },
  imported: { className: "bg-green-100 text-green-800", label: "Imported" },
};

export default function ImportsPage() {
  const [periods, setPeriods] = useState<PayPeriodListItem[]>([]);
  const [selectedPeriod, setSelectedPeriod] = useState<string>("");
  const [batches, setBatches] = useState<UploadBatchListItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [uploading, setUploading] = useState(false);

  // Upload form
  const [uploadType, setUploadType] = useState<string>("attendance");
  const [file, setFile] = useState<File | null>(null);

  // Error detail expansion
  const [expandedBatch, setExpandedBatch] = useState<string | null>(null);
  const [batchErrors, setBatchErrors] = useState<UploadRowError[]>([]);
  const [loadingErrors, setLoadingErrors] = useState(false);

  // Load periods (all statuses for viewing history)
  useEffect(() => {
    (async () => {
      try {
        const data = await payPeriodsApi.list();
        setPeriods(data.results);
        if (data.results.length > 0) {
          setSelectedPeriod(data.results[0].id);
        }
      } catch {
        toast.error("Failed to load pay periods.");
      }
    })();
  }, []);

  // Load batches
  const loadBatches = useCallback(async () => {
    if (!selectedPeriod) return;
    setLoading(true);
    try {
      const data = await uploadBatchesApi.list({
        pay_period: selectedPeriod,
      });
      setBatches(data.results);
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedPeriod]);

  useEffect(() => {
    loadBatches();
    setExpandedBatch(null);
  }, [loadBatches]);

  // Upload handler
  const handleUpload = async () => {
    if (!selectedPeriod || !file) {
      toast.error("Select a period and CSV file.");
      return;
    }
    setUploading(true);
    try {
      const result = await uploadBatchesApi.upload(
        selectedPeriod,
        uploadType,
        file,
      );
      toast.success(
        `Upload complete: ${result.success_rows}/${result.total_rows} rows imported.`,
      );
      setUploadDialogOpen(false);
      setFile(null);
      loadBatches();
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setUploading(false);
    }
  };

  // Toggle error details
  const toggleErrors = async (batchId: string) => {
    if (expandedBatch === batchId) {
      setExpandedBatch(null);
      return;
    }
    setExpandedBatch(batchId);
    setLoadingErrors(true);
    try {
      const errors = await uploadBatchesApi.errors(batchId);
      setBatchErrors(errors);
    } catch (err) {
      toast.error(parseApiError(err));
    } finally {
      setLoadingErrors(false);
    }
  };

  const currentPeriod = periods.find((p) => p.id === selectedPeriod);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">CSV Imports</h1>
          <p className="text-sm text-muted-foreground">
            Upload attendance or variable-input CSV files. View upload history and errors.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={loadBatches}
            disabled={loading}
          >
            <RefreshCw className="h-4 w-4 mr-1" />
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => setUploadDialogOpen(true)}
            disabled={!currentPeriod?.is_editable}
          >
            <Upload className="h-4 w-4 mr-1" />
            Upload CSV
          </Button>
        </div>
      </div>

      {/* Period selector */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Select Pay Period</CardTitle>
          <CardDescription>
            Filter upload history by pay period.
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
                  {String(p.month).padStart(2, "0")} [{p.status}]
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      {/* Batch history table */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Upload History</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-muted-foreground text-sm py-4">Loading…</p>
          ) : batches.length === 0 ? (
            <p className="text-muted-foreground text-sm py-4">
              No uploads for this period.
            </p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Type</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Total</TableHead>
                  <TableHead className="text-right">Success</TableHead>
                  <TableHead className="text-right">Failed</TableHead>
                  <TableHead>Uploaded At</TableHead>
                  <TableHead className="w-10" />
                </TableRow>
              </TableHeader>
              <TableBody>
                {batches.map((b) => {
                  const badge = STATUS_BADGE[b.status] ?? {
                    className: "bg-gray-100 text-gray-800",
                    label: b.status,
                  };
                  const isExpanded = expandedBatch === b.id;
                  return (
                    <>
                      <TableRow key={b.id}>
                        <TableCell className="capitalize font-medium">
                          {b.upload_type.replace("_", " ")}
                        </TableCell>
                        <TableCell>
                          <Badge variant="outline" className={badge.className}>
                            {badge.label}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-right">
                          {b.total_rows}
                        </TableCell>
                        <TableCell className="text-right">
                          {b.success_rows}
                        </TableCell>
                        <TableCell className="text-right">
                          {b.failed_rows > 0 ? (
                            <span className="text-red-600 font-medium">
                              {b.failed_rows}
                            </span>
                          ) : (
                            b.failed_rows
                          )}
                        </TableCell>
                        <TableCell className="text-sm">
                          {new Date(b.created_at).toLocaleString()}
                        </TableCell>
                        <TableCell>
                          {b.failed_rows > 0 && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-7 w-7"
                              onClick={() => toggleErrors(b.id)}
                            >
                              {isExpanded ? (
                                <ChevronUp className="h-4 w-4" />
                              ) : (
                                <ChevronDown className="h-4 w-4" />
                              )}
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                      {isExpanded && (
                        <TableRow key={`${b.id}-errors`}>
                          <TableCell colSpan={7} className="bg-red-50 p-4">
                            {loadingErrors ? (
                              <p className="text-sm text-muted-foreground">
                                Loading errors…
                              </p>
                            ) : batchErrors.length === 0 ? (
                              <p className="text-sm text-muted-foreground">
                                No error details available.
                              </p>
                            ) : (
                              <div className="space-y-2">
                                <div className="flex items-center gap-2 text-sm font-medium text-red-700">
                                  <AlertTriangle className="h-4 w-4" />
                                  {batchErrors.length} row error(s)
                                </div>
                                <Table>
                                  <TableHeader>
                                    <TableRow>
                                      <TableHead>Row</TableHead>
                                      <TableHead>Employee</TableHead>
                                      <TableHead>Errors</TableHead>
                                    </TableRow>
                                  </TableHeader>
                                  <TableBody>
                                    {batchErrors.map((e) => (
                                      <TableRow key={e.id}>
                                        <TableCell>{e.row_number}</TableCell>
                                        <TableCell>
                                          {e.employee_code || "—"}
                                        </TableCell>
                                        <TableCell className="text-sm text-red-600">
                                          {Array.isArray(e.errors)
                                            ? e.errors.join("; ")
                                            : JSON.stringify(e.errors)}
                                        </TableCell>
                                      </TableRow>
                                    ))}
                                  </TableBody>
                                </Table>
                              </div>
                            )}
                          </TableCell>
                        </TableRow>
                      )}
                    </>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {/* Upload dialog */}
      <Dialog open={uploadDialogOpen} onOpenChange={setUploadDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Upload CSV</DialogTitle>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <Label>Upload Type</Label>
              <Select value={uploadType} onValueChange={setUploadType}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="attendance">Attendance</SelectItem>
                  <SelectItem value="variable_input">Variable Input</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="grid gap-2">
              <Label htmlFor="csv-file">CSV File</Label>
              <Input
                id="csv-file"
                type="file"
                accept=".csv"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              <p className="text-xs text-muted-foreground">
                Max 10 MB. Required columns for attendance:
                employee_id, paid_days, lop_days, overtime_hours.
                For variable inputs: employee_id, component_code, amount.
              </p>
            </div>
          </div>
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setUploadDialogOpen(false)}
            >
              Cancel
            </Button>
            <Button onClick={handleUpload} disabled={uploading || !file}>
              {uploading ? "Uploading…" : "Upload"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
