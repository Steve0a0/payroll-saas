"use client";

/**
 * New Employee form — /dashboard/employees/new
 */

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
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
import { employeesApi, departmentsApi, designationsApi, gradesApi, locationsApi } from "@/lib/api/employees";
import { parseApiError } from "@/lib/utils/parse-api-error";
import type { Department, Designation, Grade, Location } from "@/lib/types";
import { ArrowLeft, Save } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

export default function NewEmployeePage() {
  const router = useRouter();
  const [saving, setSaving] = useState(false);

  // Lookup data
  const [departments, setDepartments] = useState<Department[]>([]);
  const [designations, setDesignations] = useState<Designation[]>([]);
  const [grades, setGrades] = useState<Grade[]>([]);
  const [locations, setLocations] = useState<Location[]>([]);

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
    gender: "undisclosed",
    employment_type: "full_time",
    date_of_joining: "",
    department: "",
    designation: "",
    grade: "",
    location: "",
    status: "draft",
  });

  useEffect(() => {
    Promise.all([
      departmentsApi.list().then((r) => setDepartments(r.results)).catch(() => {}),
      designationsApi.list().then((r) => setDesignations(r.results)).catch(() => {}),
      gradesApi.list().then((r) => setGrades(r.results)).catch(() => {}),
      locationsApi.list().then((r) => setLocations(r.results)).catch(() => {}),
    ]);
  }, []);

  function updateForm(field: string, value: string) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleCreate() {
    setSaving(true);
    try {
      const payload: Record<string, unknown> = { ...form };
      // Remove empty FK fields
      if (!payload.department) delete payload.department;
      if (!payload.designation) delete payload.designation;
      if (!payload.grade) delete payload.grade;
      if (!payload.location) delete payload.location;
      if (!payload.date_of_birth) delete payload.date_of_birth;
      if (!payload.date_of_joining) delete payload.date_of_joining;

      const emp = await employeesApi.create(payload as Record<string, unknown>);
      toast.success("Employee created successfully");
      router.push(`/dashboard/employees/${emp.id}`);
    } catch (err) {
      const msg = parseApiError((err as { body?: unknown })?.body, "Failed to create employee");
      toast.error(msg);
    } finally {
      setSaving(false);
    }
  }

  return (
        <div className="space-y-6">
          <div className="flex items-center gap-4">
            <Link href="/dashboard/employees">
              <Button variant="ghost" size="icon">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
            <h1 className="text-2xl font-bold">Add New Employee</h1>
          </div>

          {/* Personal Info */}
          <Card>
            <CardHeader>
              <CardTitle>Personal Information</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="space-y-1.5">
                  <Label>Employee ID *</Label>
                  <Input
                    value={form.employee_id}
                    onChange={(e) => updateForm("employee_id", e.target.value)}
                    placeholder="e.g. EMP006"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>First Name *</Label>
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
                  <Label>Last Name *</Label>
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
                  <Select value={form.gender} onValueChange={(v) => updateForm("gender", v)}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="male">Male</SelectItem>
                      <SelectItem value="female">Female</SelectItem>
                      <SelectItem value="other">Other</SelectItem>
                      <SelectItem value="undisclosed">Prefer not to say</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Employment */}
          <Card>
            <CardHeader>
              <CardTitle>Employment Details</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="space-y-1.5">
                  <Label>Department</Label>
                  <Select value={form.department} onValueChange={(v) => updateForm("department", v)}>
                    <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                    <SelectContent>
                      {departments.map((d) => (
                        <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Designation</Label>
                  <Select value={form.designation} onValueChange={(v) => updateForm("designation", v)}>
                    <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                    <SelectContent>
                      {designations.map((d) => (
                        <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Grade</Label>
                  <Select value={form.grade} onValueChange={(v) => updateForm("grade", v)}>
                    <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                    <SelectContent>
                      {grades.map((g) => (
                        <SelectItem key={g.id} value={g.id}>{g.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Location</Label>
                  <Select value={form.location} onValueChange={(v) => updateForm("location", v)}>
                    <SelectTrigger><SelectValue placeholder="Select" /></SelectTrigger>
                    <SelectContent>
                      {locations.map((l) => (
                        <SelectItem key={l.id} value={l.id}>{l.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label>Employment Type</Label>
                  <Select value={form.employment_type} onValueChange={(v) => updateForm("employment_type", v)}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="full_time">Full Time</SelectItem>
                      <SelectItem value="part_time">Part Time</SelectItem>
                      <SelectItem value="contract">Contract</SelectItem>
                      <SelectItem value="intern">Intern</SelectItem>
                      <SelectItem value="freelance">Freelance</SelectItem>
                    </SelectContent>
                  </Select>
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
                  <Label>Initial Status</Label>
                  <Select value={form.status} onValueChange={(v) => updateForm("status", v)}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="draft">Draft</SelectItem>
                      <SelectItem value="active">Active</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </CardContent>
          </Card>

          <div className="flex justify-end gap-3">
            <Link href="/dashboard/employees">
              <Button variant="outline">Cancel</Button>
            </Link>
            <Button onClick={handleCreate} disabled={saving}>
              <Save className="mr-2 h-4 w-4" />
              {saving ? "Creating..." : "Create Employee"}
            </Button>
          </div>
        </div>
  );
}
