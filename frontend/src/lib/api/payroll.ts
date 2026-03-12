/**
 * API helpers for the Payroll module
 * (calendars, pay periods, attendance inputs, variable inputs, upload batches).
 */
import { api } from "./client";
import type {
  AttendanceInput,
  AttendanceInputListItem,
  BulkUpsertResult,
  PaginatedResponse,
  PayPeriod,
  PayPeriodListItem,
  PayrollCalendar,
  UploadBatch,
  UploadBatchListItem,
  UploadRowError,
  VariableInput,
  VariableInputListItem,
} from "@/lib/types";

const BASE = "/api/v1/payroll";

// ------------------------------------------------------------------ Calendars

export const payrollCalendarsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<PayrollCalendar>>(`${BASE}/calendars/`, { params }),

  get: (id: string) =>
    api.get<PayrollCalendar>(`${BASE}/calendars/${id}/`),

  create: (data: Partial<PayrollCalendar>) =>
    api.post<PayrollCalendar>(`${BASE}/calendars/`, { body: data }),

  update: (id: string, data: Partial<PayrollCalendar>) =>
    api.patch<PayrollCalendar>(`${BASE}/calendars/${id}/`, { body: data }),

  delete: (id: string) =>
    api.delete(`${BASE}/calendars/${id}/`),

  generatePeriods: (calendarId: string, fyStartYear: number) =>
    api.post<PayPeriodListItem[]>(
      `${BASE}/calendars/${calendarId}/generate-periods/`,
      { body: { fy_start_year: fyStartYear } },
    ),

  availableFyYears: (calendarId: string) =>
    api.get<{ years: number[] }>(
      `${BASE}/calendars/${calendarId}/available-fy-years/`,
    ),

  generatedFyYears: (calendarId: string) =>
    api.get<{ years: number[] }>(
      `${BASE}/calendars/${calendarId}/generated-fy-years/`,
    ),
};

// ------------------------------------------------------------------ Periods

export const payPeriodsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<PayPeriodListItem>>(`${BASE}/periods/`, { params }),

  get: (id: string) =>
    api.get<PayPeriod>(`${BASE}/periods/${id}/`),

  lock: (id: string, notes?: string) =>
    api.post<PayPeriod>(`${BASE}/periods/${id}/lock/`, {
      body: { notes: notes ?? "" },
    }),

  unlock: (id: string, notes?: string) =>
    api.post<PayPeriod>(`${BASE}/periods/${id}/unlock/`, {
      body: { notes: notes ?? "" },
    }),

  close: (id: string, notes?: string) =>
    api.post<PayPeriod>(`${BASE}/periods/${id}/close/`, {
      body: { notes: notes ?? "" },
    }),
};

// ------------------------------------------------------------------ Attendance Inputs

export const attendanceInputsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<AttendanceInputListItem>>(
      `${BASE}/attendance-inputs/`, { params },
    ),

  get: (id: string) =>
    api.get<AttendanceInput>(`${BASE}/attendance-inputs/${id}/`),

  create: (data: Record<string, unknown>) =>
    api.post<AttendanceInput>(`${BASE}/attendance-inputs/`, { body: data }),

  update: (id: string, data: Record<string, unknown>) =>
    api.patch<AttendanceInput>(`${BASE}/attendance-inputs/${id}/`, { body: data }),

  delete: (id: string) =>
    api.delete(`${BASE}/attendance-inputs/${id}/`),

  bulkUpsert: (payPeriod: string, rows: Record<string, unknown>[]) =>
    api.post<BulkUpsertResult>(`${BASE}/attendance-inputs/bulk-upsert/`, {
      body: { pay_period: payPeriod, rows },
    }),
};

// ------------------------------------------------------------------ Variable Inputs

export const variableInputsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<VariableInputListItem>>(
      `${BASE}/variable-inputs/`, { params },
    ),

  get: (id: string) =>
    api.get<VariableInput>(`${BASE}/variable-inputs/${id}/`),

  create: (data: Record<string, unknown>) =>
    api.post<VariableInput>(`${BASE}/variable-inputs/`, { body: data }),

  update: (id: string, data: Record<string, unknown>) =>
    api.patch<VariableInput>(`${BASE}/variable-inputs/${id}/`, { body: data }),

  delete: (id: string) =>
    api.delete(`${BASE}/variable-inputs/${id}/`),

  bulkUpsert: (payPeriod: string, rows: Record<string, unknown>[]) =>
    api.post<BulkUpsertResult>(`${BASE}/variable-inputs/bulk-upsert/`, {
      body: { pay_period: payPeriod, rows },
    }),
};

// ------------------------------------------------------------------ Upload Batches

export const uploadBatchesApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<UploadBatchListItem>>(
      `${BASE}/upload-batches/`, { params },
    ),

  get: (id: string) =>
    api.get<UploadBatch>(`${BASE}/upload-batches/${id}/`),

  errors: (id: string) =>
    api.get<UploadRowError[]>(`${BASE}/upload-batches/${id}/errors/`),

  upload: async (payPeriod: string, uploadType: string, file: File) => {
    // Must use FormData for file uploads — bypass the JSON wrapper
    const { tokenStore } = await import("@/lib/auth/tokens");
    const { env } = await import("@/lib/config/env");

    const formData = new FormData();
    formData.append("pay_period", payPeriod);
    formData.append("upload_type", uploadType);
    formData.append("file", file);

    const token = tokenStore.getAccess();
    const res = await fetch(
      `${env.apiBaseUrl}${BASE}/upload-batches/upload/`,
      {
        method: "POST",
        headers: {
          Accept: "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: formData,
      },
    );

    if (!res.ok) {
      const body = await res.json().catch(() => res.statusText);
      throw new Error(
        typeof body === "object" && body.detail
          ? body.detail
          : JSON.stringify(body),
      );
    }
    return res.json() as Promise<UploadBatch>;
  },
};
