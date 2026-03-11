"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/lib/auth/context";
import { api, ApiError } from "@/lib/api/client";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Loader2, Save } from "lucide-react";
import { toast } from "sonner";
import type { Company, CompanySettings } from "@/lib/types";

function SettingsContent() {
  const { user } = useAuth();
  const isAdmin = user?.role_code === "company_admin";

  const [company, setCompany] = useState<Company | null>(null);
  const [settings, setSettings] = useState<CompanySettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Profile form
  const [profileName, setProfileName] = useState("");
  const [profileLegalName, setProfileLegalName] = useState("");
  const [profileDisplayName, setProfileDisplayName] = useState("");
  const [profileContactEmail, setProfileContactEmail] = useState("");
  const [profileContactName, setProfileContactName] = useState("");
  const [profileTimezone, setProfileTimezone] = useState("");
  const [profileCurrency, setProfileCurrency] = useState("");

  // Settings form
  const [payrollFrequency, setPayrollFrequency] = useState("");
  const [payDay, setPayDay] = useState("");
  const [overtimeMultiplier, setOvertimeMultiplier] = useState("");
  const [workHoursPerDay, setWorkHoursPerDay] = useState("");
  const [workDaysPerWeek, setWorkDaysPerWeek] = useState("");

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [companyData, settingsData] = await Promise.all([
        api.get<Company>("/api/v1/company/profile/"),
        api.get<CompanySettings>("/api/v1/company/settings/"),
      ]);
      setCompany(companyData);
      setSettings(settingsData);

      // Populate forms
      setProfileName(companyData.name);
      setProfileLegalName(companyData.legal_name);
      setProfileDisplayName(companyData.display_name);
      setProfileContactEmail(companyData.primary_contact_email);
      setProfileContactName(companyData.primary_contact_name);
      setProfileTimezone(companyData.timezone);
      setProfileCurrency(companyData.currency);

      setPayrollFrequency(settingsData.payroll_frequency);
      setPayDay(String(settingsData.pay_day));
      setOvertimeMultiplier(settingsData.overtime_multiplier);
      setWorkHoursPerDay(settingsData.work_hours_per_day);
      setWorkDaysPerWeek(String(settingsData.work_days_per_week));
    } catch {
      toast.error("Failed to load company data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSaveProfile = async () => {
    setSaving(true);
    try {
      await api.patch<Company>("/api/v1/company/profile/", {
        body: {
          name: profileName,
          legal_name: profileLegalName,
          display_name: profileDisplayName,
          primary_contact_email: profileContactEmail,
          primary_contact_name: profileContactName,
          timezone: profileTimezone,
          currency: profileCurrency,
        },
      });
      toast.success("Company profile updated");
    } catch (err) {
      if (err instanceof ApiError) {
        toast.error("Failed to update profile");
      }
    } finally {
      setSaving(false);
    }
  };

  const handleSaveSettings = async () => {
    setSaving(true);
    try {
      await api.patch<CompanySettings>("/api/v1/company/settings/", {
        body: {
          payroll_frequency: payrollFrequency,
          pay_day: parseInt(payDay),
          overtime_multiplier: overtimeMultiplier,
          work_hours_per_day: workHoursPerDay,
          work_days_per_week: parseInt(workDaysPerWeek),
        },
      });
      toast.success("Company settings updated");
    } catch {
      toast.error("Failed to update settings");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
        <div className="flex justify-center py-12">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
    );
  }

  return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Company Settings</h1>
          <p className="text-muted-foreground">
            {isAdmin ? "Manage your company profile and settings" : "View company information"}
          </p>
        </div>

        <Tabs defaultValue="profile">
          <TabsList>
            <TabsTrigger value="profile">Company Profile</TabsTrigger>
            <TabsTrigger value="payroll">Payroll Settings</TabsTrigger>
          </TabsList>

          <TabsContent value="profile">
            <Card>
              <CardHeader>
                <CardTitle>Company Profile</CardTitle>
                <CardDescription>Basic company information</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Company Name</Label>
                    <Input
                      value={profileName}
                      onChange={(e) => setProfileName(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Legal Name</Label>
                    <Input
                      value={profileLegalName}
                      onChange={(e) => setProfileLegalName(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Display Name</Label>
                    <Input
                      value={profileDisplayName}
                      onChange={(e) => setProfileDisplayName(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Contact Email</Label>
                    <Input
                      type="email"
                      value={profileContactEmail}
                      onChange={(e) => setProfileContactEmail(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Contact Name</Label>
                    <Input
                      value={profileContactName}
                      onChange={(e) => setProfileContactName(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Timezone</Label>
                    <Input
                      value={profileTimezone}
                      onChange={(e) => setProfileTimezone(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Currency</Label>
                    <Input
                      value={profileCurrency}
                      onChange={(e) => setProfileCurrency(e.target.value)}
                      disabled={!isAdmin}
                      maxLength={3}
                    />
                  </div>
                </div>

                {isAdmin && (
                  <Button onClick={handleSaveProfile} disabled={saving}>
                    {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    <Save className="mr-2 h-4 w-4" />
                    Save Profile
                  </Button>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="payroll">
            <Card>
              <CardHeader>
                <CardTitle>Payroll Settings</CardTitle>
                <CardDescription>Configure payroll processing</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Payroll Frequency</Label>
                    <Select value={payrollFrequency} onValueChange={setPayrollFrequency} disabled={!isAdmin}>
                      <SelectTrigger>
                        <SelectValue placeholder="Select frequency" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="weekly">Weekly</SelectItem>
                        <SelectItem value="biweekly">Bi-Weekly</SelectItem>
                        <SelectItem value="semimonthly">Semi-Monthly</SelectItem>
                        <SelectItem value="monthly">Monthly</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-2">
                    <Label>Pay Day (day of month)</Label>
                    <Input
                      type="number"
                      min={1}
                      max={31}
                      value={payDay}
                      onChange={(e) => setPayDay(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Overtime Multiplier</Label>
                    <Input
                      type="number"
                      step="0.01"
                      value={overtimeMultiplier}
                      onChange={(e) => setOvertimeMultiplier(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Work Hours Per Day</Label>
                    <Input
                      type="number"
                      step="0.5"
                      value={workHoursPerDay}
                      onChange={(e) => setWorkHoursPerDay(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Work Days Per Week</Label>
                    <Input
                      type="number"
                      min={1}
                      max={7}
                      value={workDaysPerWeek}
                      onChange={(e) => setWorkDaysPerWeek(e.target.value)}
                      disabled={!isAdmin}
                    />
                  </div>
                </div>

                {isAdmin && (
                  <Button onClick={handleSaveSettings} disabled={saving}>
                    {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                    <Save className="mr-2 h-4 w-4" />
                    Save Settings
                  </Button>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
  );
}

export default function CompanySettingsPage() {
  return <SettingsContent />;
}
