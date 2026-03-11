/**
 * API helpers for the Payroll module (calendars & pay periods).
 */
import { api } from "./client";
import type {
  PaginatedResponse,
  PayPeriod,
  PayPeriodListItem,
  PayrollCalendar,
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
