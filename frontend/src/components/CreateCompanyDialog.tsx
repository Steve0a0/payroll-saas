"use client";

/**
 * CreateCompanyDialog — clean, minimal dialog for creating a new tenant company.
 */

import { useState, useCallback } from "react";
import { api, ApiError } from "@/lib/api/client";
import { parseApiError } from "@/lib/utils/parse-api-error";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Loader2, CheckCircle2, Globe, Plus } from "lucide-react";
import { InviteUrlBanner } from "@/components/InviteUrlBanner";

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

export interface CreateCompanyPayload {
  name: string;
  subdomain?: string;
  primary_contact_name?: string;
  primary_contact_email?: string;
  admin_email?: string;
}

export interface CreateCompanyDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onCreated?: () => void;
  endpoint?: string;
}

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

function slugify(value: string) {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 40);
}

/* ------------------------------------------------------------------ */
/*  Component                                                          */
/* ------------------------------------------------------------------ */

export function CreateCompanyDialog({
  open,
  onOpenChange,
  onCreated,
  endpoint = "/api/v1/platform-admin/companies/",
}: CreateCompanyDialogProps) {
  const [name, setName] = useState("");
  const [subdomain, setSubdomain] = useState("");
  const [autoSubdomain, setAutoSubdomain] = useState(true);
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [adminEmail, setAdminEmail] = useState("");

  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);
  const [inviteUrl, setInviteUrl] = useState("");

  const reset = useCallback(() => {
    setName("");
    setSubdomain("");
    setAutoSubdomain(true);
    setContactName("");
    setContactEmail("");
    setAdminEmail("");
    setSuccess(false);
    setInviteUrl("");
  }, []);

  const handleOpenChange = useCallback(
    (next: boolean) => {
      if (!next) setTimeout(reset, 200);
      onOpenChange(next);
    },
    [onOpenChange, reset],
  );

  const handleNameChange = (value: string) => {
    setName(value);
    if (autoSubdomain) setSubdomain(slugify(value));
  };

  const handleSubdomainChange = (value: string) => {
    setAutoSubdomain(false);
    setSubdomain(slugify(value));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const body: CreateCompanyPayload = { name };
      if (subdomain) body.subdomain = subdomain;
      if (contactName) body.primary_contact_name = contactName;
      if (contactEmail) body.primary_contact_email = contactEmail;
      if (adminEmail) body.admin_email = adminEmail;

      const res = await api.post(endpoint, { body });
      const data = res as Record<string, unknown>;
      const inv = data?.initial_invitation as Record<string, unknown> | undefined;
      const url = (inv?.accept_url as string) || "";
      if (url) setInviteUrl(url);
      setSuccess(true);
      toast.success("Company created successfully");
      onCreated?.();
      setTimeout(() => handleOpenChange(false), url ? 12000 : 1200);
    } catch (err) {
      if (err instanceof ApiError) {
        const msg = parseApiError(err.body, "Failed to create company.");
        toast.error(msg);
      } else {
        toast.error("Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const isValid = name.trim().length >= 2;

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-md">
        {success ? (
          <div className="flex flex-col items-center gap-3 py-10">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100">
              <CheckCircle2 className="h-6 w-6 text-emerald-600" />
            </div>
            <p className="text-base font-semibold">Company Created</p>
            <p className="text-sm text-muted-foreground">
              <span className="font-medium text-foreground">{name}</span> is ready to go
              {adminEmail ? ` — invite sent to ${adminEmail}` : ""}.
            </p>
            {inviteUrl && (
              <div className="mt-2 w-full">
                <InviteUrlBanner url={inviteUrl} />
              </div>
            )}
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <DialogHeader>
              <DialogTitle>Create Company</DialogTitle>
            </DialogHeader>

            <div className="mt-5 space-y-4">
              {/* Company name */}
              <div className="space-y-1.5">
                <Label htmlFor="cc-name">
                  Company Name <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="cc-name"
                  value={name}
                  onChange={(e) => handleNameChange(e.target.value)}
                  placeholder="Acme Corporation"
                  autoFocus
                />
              </div>

              {/* Subdomain */}
              <div className="space-y-1.5">
                <Label htmlFor="cc-subdomain">Subdomain</Label>
                <div className="flex items-center gap-2">
                  <div className="relative flex-1">
                    <Globe className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                      id="cc-subdomain"
                      value={subdomain}
                      onChange={(e) => handleSubdomainChange(e.target.value)}
                      placeholder="acme"
                      className="pl-9"
                    />
                  </div>
                  <span className="shrink-0 text-xs text-muted-foreground">.payroll.app</span>
                </div>
              </div>

              {/* Contact — inline */}
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="cc-cname">Contact Name</Label>
                  <Input
                    id="cc-cname"
                    value={contactName}
                    onChange={(e) => setContactName(e.target.value)}
                    placeholder="Jane Doe"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="cc-cemail">Contact Email</Label>
                  <Input
                    id="cc-cemail"
                    type="email"
                    value={contactEmail}
                    onChange={(e) => setContactEmail(e.target.value)}
                    placeholder="jane@acme.com"
                  />
                </div>
              </div>

              {/* Admin invite */}
              <div className="space-y-1.5">
                <Label htmlFor="cc-admin">Admin Email <span className="text-xs font-normal text-muted-foreground">(optional — sends invite)</span></Label>
                <Input
                  id="cc-admin"
                  type="email"
                  value={adminEmail}
                  onChange={(e) => setAdminEmail(e.target.value)}
                  placeholder="admin@acme.com"
                />
              </div>
            </div>

            {/* Actions */}
            <div className="mt-6 flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={() => handleOpenChange(false)}
                disabled={loading}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={!isValid || loading} className="gap-2">
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Plus className="h-4 w-4" />
                )}
                {loading ? "Creating…" : "Create"}
              </Button>
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
