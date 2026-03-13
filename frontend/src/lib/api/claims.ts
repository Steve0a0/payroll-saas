/**
 * Claims & Reimbursements API client.
 */
import { api } from "./client";
import type {
  ClaimAttachment,
  ClaimDetail,
  ClaimListItem,
  ClaimType,
  PaginatedResponse,
} from "@/lib/types";

const BASE = "/api/v1";

// ------------------------------------------------------------------ Claim Types

export const claimTypesApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<ClaimType>>(`${BASE}/claim-types/`, { params }),

  get: (id: string) =>
    api.get<ClaimType>(`${BASE}/claim-types/${id}/`),

  create: (data: Partial<ClaimType>) =>
    api.post<ClaimType>(`${BASE}/claim-types/`, { body: data }),

  update: (id: string, data: Partial<ClaimType>) =>
    api.patch<ClaimType>(`${BASE}/claim-types/${id}/`, { body: data }),

  deactivate: (id: string) =>
    api.post<ClaimType>(`${BASE}/claim-types/${id}/deactivate/`),
};

// ------------------------------------------------------------------ Claims

export const claimsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<ClaimListItem>>(`${BASE}/claims/`, { params }),

  get: (id: string) =>
    api.get<ClaimDetail>(`${BASE}/claims/${id}/`),

  create: (data: {
    claim_type: string;
    claim_date: string;
    title: string;
    description?: string;
    claimed_amount: number | string;
    currency?: string;
  }) => api.post<ClaimDetail>(`${BASE}/claims/`, { body: data }),

  update: (id: string, data: Record<string, unknown>) =>
    api.patch<ClaimDetail>(`${BASE}/claims/${id}/`, { body: data }),

  submit: (id: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/submit/`),

  cancel: (id: string, notes?: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/cancel/`, {
      body: { notes: notes || "" },
    }),

  approve: (
    id: string,
    data: {
      approved_amount: number | string;
      notes?: string;
      pay_period?: string | null;
    },
  ) => api.post<ClaimDetail>(`${BASE}/claims/${id}/approve/`, { body: data }),

  reject: (id: string, reason: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/reject/`, {
      body: { reason },
    }),

  assignPayPeriod: (id: string, payPeriodId: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/assign-pay-period/`, {
      body: { pay_period: payPeriodId },
    }),

  mapToPayroll: (id: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/map-to-payroll/`),

  markPaid: (id: string) =>
    api.post<ClaimDetail>(`${BASE}/claims/${id}/mark-paid/`),

  // Attachments
  listAttachments: (claimId: string) =>
    api.get<ClaimAttachment[]>(`${BASE}/claims/${claimId}/attachments/`),

  uploadAttachment: (claimId: string, file: File, notes?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    if (notes) formData.append("notes", notes);
    return api.post<ClaimAttachment>(
      `${BASE}/claims/${claimId}/attachments/`,
      { body: formData, isFormData: true },
    );
  },

  deleteAttachment: (claimId: string, attachmentId: string) =>
    api.delete(`${BASE}/claims/${claimId}/attachments/${attachmentId}/`),

  downloadAttachmentUrl: (claimId: string, attachmentId: string) =>
    `${BASE}/claims/${claimId}/attachments/${attachmentId}/download/`,
};
