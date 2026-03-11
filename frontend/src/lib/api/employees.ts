/**
 * API helpers for the Employees module.
 */
import { api } from "./client";
import type {
  Department,
  Designation,
  Employee,
  EmployeeBankDetail,
  EmployeeListItem,
  EmployeeStatutoryDetail,
  Grade,
  Location,
  PaginatedResponse,
} from "@/lib/types";

const BASE = "/api/v1/employees";

// Departments
export const departmentsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<Department>>(`${BASE}/departments/`, { params }),
  get: (id: string) => api.get<Department>(`${BASE}/departments/${id}/`),
  create: (data: Partial<Department>) =>
    api.post<Department>(`${BASE}/departments/`, { body: data }),
  update: (id: string, data: Partial<Department>) =>
    api.patch<Department>(`${BASE}/departments/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/departments/${id}/`),
};

// Designations
export const designationsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<Designation>>(`${BASE}/designations/`, { params }),
  create: (data: Partial<Designation>) =>
    api.post<Designation>(`${BASE}/designations/`, { body: data }),
  update: (id: string, data: Partial<Designation>) =>
    api.patch<Designation>(`${BASE}/designations/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/designations/${id}/`),
};

// Grades
export const gradesApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<Grade>>(`${BASE}/grades/`, { params }),
  create: (data: Partial<Grade>) =>
    api.post<Grade>(`${BASE}/grades/`, { body: data }),
  update: (id: string, data: Partial<Grade>) =>
    api.patch<Grade>(`${BASE}/grades/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/grades/${id}/`),
};

// Locations
export const locationsApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<Location>>(`${BASE}/locations/`, { params }),
  create: (data: Partial<Location>) =>
    api.post<Location>(`${BASE}/locations/`, { body: data }),
  update: (id: string, data: Partial<Location>) =>
    api.patch<Location>(`${BASE}/locations/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/locations/${id}/`),
};

// Employees
export const employeesApi = {
  list: (params?: Record<string, string>) =>
    api.get<PaginatedResponse<EmployeeListItem>>(`${BASE}/employees/`, { params }),
  get: (id: string) => api.get<Employee>(`${BASE}/employees/${id}/`),
  create: (data: Partial<Employee>) =>
    api.post<Employee>(`${BASE}/employees/`, { body: data }),
  update: (id: string, data: Partial<Employee>) =>
    api.patch<Employee>(`${BASE}/employees/${id}/`, { body: data }),
  delete: (id: string) => api.delete(`${BASE}/employees/${id}/`),
  changeStatus: (id: string, status: string) =>
    api.post<Employee>(`${BASE}/employees/${id}/change-status/`, { body: { status } }),
  orgChart: () => api.get(`${BASE}/employees/org-chart/`),

  // Nested: bank details
  listBankDetails: (employeeId: string) =>
    api.get<EmployeeBankDetail[]>(`${BASE}/employees/${employeeId}/bank-details/`),
  createBankDetail: (employeeId: string, data: Partial<EmployeeBankDetail>) =>
    api.post<EmployeeBankDetail>(`${BASE}/employees/${employeeId}/bank-details/`, { body: data }),

  // Nested: statutory
  getStatutory: (employeeId: string) =>
    api.get<EmployeeStatutoryDetail>(`${BASE}/employees/${employeeId}/statutory/`),
  updateStatutory: (employeeId: string, data: Partial<EmployeeStatutoryDetail>) =>
    api.put<EmployeeStatutoryDetail>(`${BASE}/employees/${employeeId}/statutory/`, { body: data }),
};
