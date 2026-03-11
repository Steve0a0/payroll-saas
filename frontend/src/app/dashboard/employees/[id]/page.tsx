"use client";

/**
 * Employee detail/edit page — /dashboard/employees/[id]
 * Shows employee info with tabs: Profile, Employment, Statutory, Bank, Salary.
 */

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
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
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { employeesApi } from "@/lib/api/employees";
import { salaryAssignmentsApi } from "@/lib/api/compensation";
import { parseApiError } from "@/lib/utils/parse-api-error";
import type { Employee, SalaryAssignment } from "@/lib/types";
import { ArrowLeft, Save, DollarSign } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

export default function EmployeeDetailPage() {
  const params = useParams();
  const employeeId = params.id as string;

  const [employee, setEmployee] = useState<Employee | null>(null);
  const [assignments, setAssignments] = useState<SalaryAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Form state
  const [form, setForm] = useState({
    employee_id: "",
    first_name: "",
    middle_name: "",
    last_name: "",
    work_email: "",
    personal_email: "",
    phone: "",
    date_of_birth: "",
    gender: "",
    date_of_joining: "",
    employment_type: "",
    notice_period_days: 0,
    notes: "",
  });

  useEffect(() => {
    if (!employeeId || employeeId === "new") return;
    loadEmployee();
    loadAssignments();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [employeeId]);

  async function loadEmployee() {
    setLoading(true);
    try {
      const emp = await employeesApi.get(employeeId);
      setEmployee(emp);
      setForm({
        employee_id: emp.employee_id,
        first_name: emp.first_name,
        middle_name: emp.middle_name,
        last_name: emp.last_name,
        work_email: emp.work_email,
        personal_email: emp.personal_email,
        phone: emp.phone,
        date_of_birth: emp.date_of_birth || "",
        gender: emp.gender,
        date_of_joining: emp.date_of_joining || "",
        employment_type: emp.employment_type,
        notice_period_days: emp.notice_period_days,
        notes: emp.notes,
      });
    } catch {
      toast.error("Failed to load employee");
    } finally {
      setLoading(false);
    }
  }

  async function loadAssignments() {
    try {
      const data = await salaryAssignmentsApi.list(employeeId);
      setAssignments(data);
    } catch {
      // May not have any assignments
    }
  }

  async function handleSave() {
    setSaving(true);
    try {
      // Only send editable fields, convert empty strings to null for date/optional fields
      const payload: Record<string, unknown> = {
        employee_id: form.employee_id,
        first_name: form.first_name,
        middle_name: form.middle_name || "",
        last_name: form.last_name,
        work_email: form.work_email || "",
        personal_email: form.personal_email || "",
        phone: form.phone || "",
        date_of_birth: form.date_of_birth || null,
        date_of_joining: form.date_of_joining || null,
        employment_type: form.employment_type,
        notice_period_days: form.notice_period_days,
        notes: form.notes || "",
      };
      await employeesApi.update(employeeId, payload as Record<string, unknown>);
      toast.success("Employee updated successfully");
      await loadEmployee();
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to save");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  function updateForm(field: string, value: string | number) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  if (loading) {
    return (
          <div className="flex items-center justify-center py-20 text-muted-foreground">
            Loading employee...
          </div>
    );
  }

  if (!employee) {
    return (
          <div className="text-center py-20 text-muted-foreground">
            Employee not found
          </div>
    );
  }

  return (
        <div className="space-y-6">
          {/* Breadcrumb + header */}
          <div className="flex items-center gap-4">
            <Link href="/dashboard/employees">
              <Button variant="ghost" size="icon">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <div className="flex-1">
              <h1 className="text-2xl font-bold">{employee.full_name}</h1>
              <p className="text-sm text-muted-foreground">
                {employee.employee_id} · {employee.designation_name || "No designation"} · {employee.department_name || "No department"}
              </p>
            </div>
            <Badge
              variant="secondary"
              className={
                employee.status === "active"
                  ? "bg-green-100 text-green-800"
                  : "bg-gray-100 text-gray-800"
              }
            >
              {employee.status}
            </Badge>
          </div>

          <Tabs defaultValue="profile">
            <TabsList>
              <TabsTrigger value="profile">Profile</TabsTrigger>
              <TabsTrigger value="employment">Employment</TabsTrigger>
              <TabsTrigger value="statutory">Statutory</TabsTrigger>
              <TabsTrigger value="bank">Bank Details</TabsTrigger>
              <TabsTrigger value="salary">Salary</TabsTrigger>
            </TabsList>

            {/* ---- Profile Tab ---- */}
            <TabsContent value="profile">
              <Card>
                <CardHeader>
                  <CardTitle>Personal Information</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="space-y-1.5">
                      <Label>Employee ID</Label>
                      <Input
                        value={form.employee_id}
                        onChange={(e) => updateForm("employee_id", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>First Name</Label>
                      <Input
                        value={form.first_name}
                        onChange={(e) => updateForm("first_name", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Middle Name</Label>
                      <Input
                        value={form.middle_name}
                        onChange={(e) => updateForm("middle_name", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Last Name</Label>
                      <Input
                        value={form.last_name}
                        onChange={(e) => updateForm("last_name", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Work Email</Label>
                      <Input
                        type="email"
                        value={form.work_email}
                        onChange={(e) => updateForm("work_email", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Personal Email</Label>
                      <Input
                        type="email"
                        value={form.personal_email}
                        onChange={(e) => updateForm("personal_email", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Phone</Label>
                      <Input
                        value={form.phone}
                        onChange={(e) => updateForm("phone", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Date of Birth</Label>
                      <Input
                        type="date"
                        value={form.date_of_birth}
                        onChange={(e) => updateForm("date_of_birth", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Gender</Label>
                      <Input value={form.gender} readOnly className="bg-muted" />
                    </div>
                  </div>
                  <div className="mt-4 space-y-1.5">
                    <Label>Notes</Label>
                    <textarea
                      className="w-full min-h-[80px] rounded-md border px-3 py-2 text-sm"
                      value={form.notes}
                      onChange={(e) => updateForm("notes", e.target.value)}
                    />
                  </div>
                  <div className="mt-6 flex justify-end">
                    <Button onClick={handleSave} disabled={saving}>
                      <Save className="mr-2 h-4 w-4" />
                      {saving ? "Saving..." : "Save Changes"}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            {/* ---- Employment Tab ---- */}
            <TabsContent value="employment">
              <Card>
                <CardHeader>
                  <CardTitle>Employment Details</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div className="space-y-1.5">
                      <Label>Department</Label>
                      <Input value={employee.department_name || "—"} readOnly className="bg-muted" />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Designation</Label>
                      <Input value={employee.designation_name || "—"} readOnly className="bg-muted" />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Location</Label>
                      <Input value={employee.location_name || "—"} readOnly className="bg-muted" />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Employment Type</Label>
                      <Input
                        value={form.employment_type.replace("_", " ")}
                        readOnly
                        className="bg-muted capitalize"
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Date of Joining</Label>
                      <Input
                        type="date"
                        value={form.date_of_joining}
                        onChange={(e) => updateForm("date_of_joining", e.target.value)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Notice Period (days)</Label>
                      <Input
                        type="number"
                        value={form.notice_period_days}
                        onChange={(e) => updateForm("notice_period_days", parseInt(e.target.value) || 0)}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Date of Confirmation</Label>
                      <Input value={employee.date_of_confirmation || "—"} readOnly className="bg-muted" />
                    </div>
                    <div className="space-y-1.5">
                      <Label>Date of Exit</Label>
                      <Input value={employee.date_of_exit || "—"} readOnly className="bg-muted" />
                    </div>
                  </div>
                  <div className="mt-6 flex justify-end">
                    <Button onClick={handleSave} disabled={saving}>
                      <Save className="mr-2 h-4 w-4" />
                      {saving ? "Saving..." : "Save Changes"}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            {/* ---- Statutory Tab ---- */}
            <TabsContent value="statutory">
              <Card>
                <CardHeader>
                  <CardTitle>Statutory Details</CardTitle>
                </CardHeader>
                <CardContent>
                  {employee.statutory_detail ? (
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div className="space-y-1.5">
                        <Label>PAN</Label>
                        <Input value={employee.statutory_detail.pan || "—"} readOnly className="bg-muted" />
                      </div>
                      <div className="space-y-1.5">
                        <Label>Aadhaar</Label>
                        <Input value={employee.statutory_detail.aadhaar || "—"} readOnly className="bg-muted" />
                      </div>
                      <div className="space-y-1.5">
                        <Label>UAN (PF)</Label>
                        <Input value={employee.statutory_detail.uan || "—"} readOnly className="bg-muted" />
                      </div>
                      <div className="space-y-1.5">
                        <Label>PF Number</Label>
                        <Input value={employee.statutory_detail.pf_number || "—"} readOnly className="bg-muted" />
                      </div>
                      <div className="space-y-1.5">
                        <Label>ESIC Number</Label>
                        <Input value={employee.statutory_detail.esic_number || "—"} readOnly className="bg-muted" />
                      </div>
                    </div>
                  ) : (
                    <p className="text-muted-foreground">No statutory details recorded yet.</p>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            {/* ---- Bank Details Tab ---- */}
            <TabsContent value="bank">
              <Card>
                <CardHeader>
                  <CardTitle>Bank Accounts</CardTitle>
                </CardHeader>
                <CardContent>
                  {employee.bank_details && employee.bank_details.length > 0 ? (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Bank</TableHead>
                          <TableHead>Branch</TableHead>
                          <TableHead>Account #</TableHead>
                          <TableHead>IFSC</TableHead>
                          <TableHead>Type</TableHead>
                          <TableHead>Primary</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {employee.bank_details.map((b) => (
                          <TableRow key={b.id}>
                            <TableCell>{b.bank_name}</TableCell>
                            <TableCell>{b.branch_name || "—"}</TableCell>
                            <TableCell className="font-mono">{b.account_number}</TableCell>
                            <TableCell className="font-mono">{b.ifsc_code || "—"}</TableCell>
                            <TableCell className="capitalize">{b.account_type}</TableCell>
                            <TableCell>
                              {b.is_primary ? (
                                <Badge className="bg-green-100 text-green-800">Primary</Badge>
                              ) : (
                                "—"
                              )}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  ) : (
                    <p className="text-muted-foreground">No bank details recorded yet.</p>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            {/* ---- Salary Tab ---- */}
            <TabsContent value="salary">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle>Salary Assignment History</CardTitle>
                  <Link href={`/dashboard/employees/${employeeId}/assign-salary`}>
                    <Button size="sm">
                      <DollarSign className="mr-2 h-4 w-4" />
                      Assign Structure
                    </Button>
                  </Link>
                </CardHeader>
                <CardContent>
                  {assignments.length > 0 ? (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Structure</TableHead>
                          <TableHead>Annual CTC</TableHead>
                          <TableHead>Effective From</TableHead>
                          <TableHead>Effective To</TableHead>
                          <TableHead>Reason</TableHead>
                          <TableHead>Status</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {assignments.map((a) => (
                          <TableRow key={a.id}>
                            <TableCell className="font-medium">
                              {a.structure_name} ({a.structure_code})
                            </TableCell>
                            <TableCell className="font-mono">
                              {Number(a.annual_ctc).toLocaleString("en-IN")}
                            </TableCell>
                            <TableCell>{a.effective_from}</TableCell>
                            <TableCell>{a.effective_to || "Ongoing"}</TableCell>
                            <TableCell>{a.reason || "—"}</TableCell>
                            <TableCell>
                              <Badge
                                variant="secondary"
                                className={
                                  a.is_active
                                    ? "bg-green-100 text-green-800"
                                    : "bg-gray-100 text-gray-800"
                                }
                              >
                                {a.is_active ? "Active" : "Closed"}
                              </Badge>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  ) : (
                    <p className="text-muted-foreground">
                      No salary structure assigned yet.
                    </p>
                  )}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
  );
}
