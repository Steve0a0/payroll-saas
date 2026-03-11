/**
 * API helpers for the Compensation module.
 */
import { api } from "./client";
import type {
  PaginatedResponse,
  SalaryAssignment,
  SalaryBreakdown,
  SalaryComponent,
  SalaryStructure,
  SalaryStructureListItem,
} from "@/lib/types";

const BASE = "/api/v1/compensation";
const EMP_BASE = "/api/v1/employees/employees";

// Salary Components
export const salaryComponentsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<SalaryComponent>>(`${BASE}/components/`, { params }),
  get: (id: string) => api.get<SalaryComponent>(`${BASE}/components/${id}/`),
  create: (data: Partial<SalaryComponent>) =>
    api.post<SalaryComponent>(`${BASE}/components/`, { body: data }),
  update: (id: string, data: Partial<SalaryComponent>) =>
    api.patch<SalaryComponent>(`${BASE}/components/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/components/${id}/`),
};

// Salary Structures
export const salaryStructuresApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<SalaryStructureListItem>>(`${BASE}/structures/`, { params }),
  get: (id: string) => api.get<SalaryStructure>(`${BASE}/structures/${id}/`),
  create: (data: Record<string, unknown>) =>
    api.post<SalaryStructure>(`${BASE}/structures/`, { body: data }),
  update: (id: string, data: Record<string, unknown>) =>
    api.patch<SalaryStructure>(`${BASE}/structures/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/structures/${id}/`),
};

// Salary Preview
export const salaryPreviewApi = {
  preview: (structureId: string, annualCtc: string) =>
    api.post<SalaryBreakdown>(`${BASE}/preview/`, {
      body: { structure_id: structureId, annual_ctc: annualCtc },
    }),
};

// Employee Salary Assignments
export const salaryAssignmentsApi = {
  list: (employeeId: string) =>
    api.get<SalaryAssignment[]>(`${EMP_BASE}/${employeeId}/salary-assignments/`),
  get: (employeeId: string, assignmentId: string) =>
    api.get<SalaryAssignment>(`${EMP_BASE}/${employeeId}/salary-assignments/${assignmentId}/`),
  current: (employeeId: string) =>
    api.get<SalaryAssignment>(`${EMP_BASE}/${employeeId}/salary-assignments/current/`),
  create: (employeeId: string, data: Record<string, unknown>) =>
    api.post<SalaryAssignment>(`${EMP_BASE}/${employeeId}/salary-assignments/`, { body: data }),
};
