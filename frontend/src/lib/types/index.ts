/**
 * Shared TypeScript types used across the frontend.
 */

// ------------------------------------------------------------------ Auth

export interface AuthUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  company: string | null;
  company_name: string | null;
  user_scope: "platform" | "company";
  status: "active" | "invited" | "disabled" | "locked";
  role_code: string | null;
  role_name: string | null;
  date_joined: string;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: AuthUser;
}

export interface RefreshResponse {
  access: string;
  refresh: string;
}

// ------------------------------------------------------------------ Roles & Permissions

export interface Permission {
  id: string;
  code: string;
  name: string;
  scope: "platform" | "company";
  description: string;
}

export interface Role {
  id: string;
  code: string;
  name: string;
  scope: "platform" | "company";
  description: string;
  is_system_role: boolean;
  permissions?: Permission[];
}

// ------------------------------------------------------------------ Company

export interface CompanySettings {
  payroll_frequency: string;
  pay_day: number;
  overtime_multiplier: string;
  work_hours_per_day: string;
  work_days_per_week: number;
  default_language: string;
  date_format: string;
  feature_flags: Record<string, unknown>;
}

export interface Company {
  id: string;
  name: string;
  legal_name: string;
  display_name: string;
  tax_id: string;
  country_code: string;
  timezone: string;
  currency: string;
  status: "draft" | "active" | "suspended" | "disabled";
  subdomain: string | null;
  primary_contact_email: string;
  primary_contact_name: string;
  notes: string;
  created_by_email: string | null;
  activated_at: string | null;
  suspended_at: string | null;
  disabled_at: string | null;
  created_at: string;
  updated_at: string;
  settings: CompanySettings | null;
  initial_invitation?: Invitation;
}

// ------------------------------------------------------------------ Users

export interface CompanyUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  user_scope: "platform" | "company";
  status: "active" | "invited" | "disabled" | "locked";
  role_name: string | null;
  role_code: string | null;
  date_joined: string;
  disabled_at: string | null;
}

export interface UserDetail extends CompanyUser {
  company: string | null;
  company_name: string | null;
  role: Role | null;
}

// ------------------------------------------------------------------ Invitations

export interface Invitation {
  id: string;
  email: string;
  company: string;
  company_name: string | null;
  role_name: string | null;
  role_code: string | null;
  status: "pending" | "accepted" | "expired" | "cancelled" | "revoked";
  invited_by_email: string | null;
  expires_at: string;
  accepted_at: string | null;
  cancelled_at: string | null;
  created_at: string;
}

export interface InvitationValidation {
  email: string;
  company_name: string;
  role_name: string | null;
  expires_at: string;
}

// ------------------------------------------------------------------ Health

export interface ComponentHealth {
  status: "ok" | "error" | "degraded";
  response_time_ms?: number;
  detail?: string;
}

export interface HealthReadyResponse {
  status: string;
  service: string;
  env: string;
  checks: {
    database: ComponentHealth;
    redis: ComponentHealth;
    celery?: ComponentHealth;
  };
}

export interface HealthLiveResponse {
  status: string;
  timestamp: string;
  service: string;
}

export interface HealthCombinedResponse {
  status: string;
  service: string;
  env: string;
  checks: {
    database: ComponentHealth;
    redis: ComponentHealth;
  };
}

// ------------------------------------------------------------------ System

export interface SystemPingResponse {
  ping: "pong";
}

export interface SystemVersionResponse {
  version: string;
  env: string;
  service: string;
}

// ------------------------------------------------------------------ Generic

// ------------------------------------------------------------------ Employees

export interface Department {
  id: string;
  name: string;
  code: string;
  is_active: boolean;
  employee_count?: number;
}

export interface Designation {
  id: string;
  name: string;
  code: string;
  level: number;
  is_active: boolean;
}

export interface Grade {
  id: string;
  name: string;
  code: string;
  rank: number;
  is_active: boolean;
}

export interface Location {
  id: string;
  name: string;
  code: string;
  city: string;
  state: string;
  country: string;
  is_active: boolean;
}

export interface EmployeeStatutoryDetail {
  id: string;
  pan: string;
  aadhaar: string;
  uan: string;
  pf_number: string;
  esic_number: string;
  tax_id: string;
  social_security_number: string;
}

export interface EmployeeBankDetail {
  id: string;
  bank_name: string;
  branch_name: string;
  account_number: string;
  ifsc_code: string;
  swift_code: string;
  account_type: string;
  is_primary: boolean;
}

export interface EmployeeListItem {
  id: string;
  employee_id: string;
  first_name: string;
  last_name: string;
  full_name: string;
  work_email: string;
  department: string | null;
  department_name: string;
  designation: string | null;
  designation_name: string;
  location: string | null;
  location_name: string;
  employment_type: string;
  status: string;
  date_of_joining: string | null;
}

export interface Employee extends EmployeeListItem {
  company: string;
  user: string | null;
  middle_name: string;
  date_of_birth: string | null;
  gender: string;
  marital_status: string;
  blood_group: string;
  personal_email: string;
  phone: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  address_line1: string;
  address_line2: string;
  city: string;
  state: string;
  country: string;
  postal_code: string;
  grade: string | null;
  reporting_manager: string | null;
  date_of_confirmation: string | null;
  date_of_exit: string | null;
  notice_period_days: number;
  notes: string;
  statutory_detail: EmployeeStatutoryDetail | null;
  bank_details: EmployeeBankDetail[];
  created_at: string;
  updated_at: string;
}

// ------------------------------------------------------------------ Compensation

export interface SalaryComponent {
  id: string;
  name: string;
  code: string;
  component_type: "earning" | "deduction" | "employer_contribution";
  category: string;
  taxability: "taxable" | "exempt" | "partial";
  is_statutory: boolean;
  show_on_payslip: boolean;
  is_proratable: boolean;
  is_pf_wage: boolean;
  is_esic_wage: boolean;
  is_pt_wage: boolean;
  is_gross_component: boolean;
  statutory_rate: string | null;
  is_active: boolean;
  description: string;
}

export interface SalaryStructureListItem {
  id: string;
  name: string;
  code: string;
  is_active: boolean;
  line_count: number;
  created_at: string;
}

export interface SalaryStructureLine {
  id: string;
  component: string;
  component_name: string;
  component_code: string;
  component_type: string;
  calc_type: "flat" | "pct_ctc" | "pct_basic";
  value: string;
  formula: string;
  sort_order: number;
}

export interface SalaryStructure extends SalaryStructureListItem {
  company: string;
  description: string;
  created_by: string | null;
  lines: SalaryStructureLine[];
  updated_at: string;
}

export interface SalaryBreakdownComponent {
  component_id: string;
  component_code: string;
  component_name: string;
  component_type: string;
  category: string;
  taxability: string;
  calc_type: string;
  calc_value: string;
  annual_amount: string;
  monthly_amount: string;
}

export interface SalaryBreakdown {
  structure_id?: string;
  structure_name?: string;
  annual_ctc: string;
  monthly_ctc: string;
  components: SalaryBreakdownComponent[];
  totals: {
    annual_earnings: string;
    annual_deductions: string;
    annual_employer_contributions: string;
    monthly_earnings: string;
    monthly_deductions: string;
    monthly_net: string;
  };
}

export interface SalaryAssignment {
  id: string;
  employee: string;
  structure: string;
  structure_name: string;
  structure_code: string;
  annual_ctc: string;
  effective_from: string;
  effective_to: string | null;
  is_active: boolean;
  reason: string;
  approved_by: string | null;
  approved_by_name: string;
  created_at: string;
  updated_at: string;
  breakdown?: SalaryBreakdown;
}

// ------------------------------------------------------------------ Payroll

export interface PayrollCalendar {
  id: string;
  name: string;
  code: string;
  description: string;
  country_code: string;
  timezone: string;
  period_type: "monthly";
  pay_day: number;
  cutoff_day: number;
  is_active: boolean;
  is_default: boolean;
  created_by: string | null;
  period_count: number;
  created_at: string;
  updated_at: string;
}

export type PayPeriodStatus = "open" | "locked" | "closed";

export interface PayPeriod {
  id: string;
  calendar: string;
  calendar_code: string;
  calendar_name: string;
  financial_year_label: string;
  fy_start_year: number;
  month: number;
  period_start: string;
  period_end: string;
  calendar_days: number;
  working_days: number | null;
  status: PayPeriodStatus;
  is_editable: boolean;
  locked_at: string | null;
  locked_by: string | null;
  locked_by_email: string | null;
  closed_at: string | null;
  closed_by: string | null;
  closed_by_email: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface PayPeriodListItem {
  id: string;
  calendar: string;
  calendar_code: string;
  financial_year_label: string;
  fy_start_year: number;
  month: number;
  period_start: string;
  period_end: string;
  calendar_days: number;
  working_days: number | null;
  status: PayPeriodStatus;
  is_editable: boolean;
}

// ------------------------------------------------------------------ Attendance & Variable Inputs

export type InputSource = "manual" | "csv_upload" | "api_sync";
export type UploadType = "attendance" | "variable_input";
export type UploadStatus = "received" | "validating" | "failed" | "partial" | "imported";

export interface AttendanceInput {
  id: string;
  pay_period: string;
  employee: string;
  employee_code: string;
  employee_name: string;
  paid_days: string;
  lop_days: string;
  overtime_hours: string;
  shift_allowance_amount: string;
  source: InputSource;
  uploaded_batch: string | null;
  remarks: string;
  created_by: string | null;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface AttendanceInputListItem {
  id: string;
  pay_period: string;
  employee: string;
  employee_code: string;
  paid_days: string;
  lop_days: string;
  overtime_hours: string;
  shift_allowance_amount: string;
  source: InputSource;
}

export interface VariableInput {
  id: string;
  pay_period: string;
  employee: string;
  employee_code: string;
  employee_name: string;
  component: string;
  component_code: string;
  component_name: string;
  amount: string;
  input_type: string;
  description: string;
  source: InputSource;
  uploaded_batch: string | null;
  created_by: string | null;
  updated_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface VariableInputListItem {
  id: string;
  pay_period: string;
  employee: string;
  employee_code: string;
  component: string;
  component_code: string;
  amount: string;
  input_type: string;
  source: InputSource;
}

export interface UploadBatch {
  id: string;
  pay_period: string;
  upload_type: UploadType;
  source: string;
  status: UploadStatus;
  file: string | null;
  error_report: string | null;
  total_rows: number;
  success_rows: number;
  failed_rows: number;
  error_count: number;
  notes: string;
  created_by: string | null;
  created_by_email: string | null;
  created_at: string;
  updated_at: string;
}

export interface UploadBatchListItem {
  id: string;
  pay_period: string;
  upload_type: UploadType;
  status: UploadStatus;
  total_rows: number;
  success_rows: number;
  failed_rows: number;
  created_at: string;
}

export interface UploadRowError {
  id: string;
  batch: string;
  row_number: number;
  employee_code: string;
  raw_row: Record<string, string>;
  errors: string[] | Record<string, string>;
}

export interface BulkUpsertResult {
  created: number;
  updated: number;
  total: number;
}

// ------------------------------------------------------------------ Claims

export type ClaimTaxability = "taxable" | "non_taxable" | "partial";

export type ClaimStatusType =
  | "draft"
  | "submitted"
  | "under_review"
  | "approved"
  | "rejected"
  | "paid"
  | "cancelled";

export interface ClaimType {
  id: string;
  code: string;
  name: string;
  description: string;
  taxability: ClaimTaxability;
  max_amount_per_claim: string | null;
  max_amount_per_month: string | null;
  requires_receipt: boolean;
  requires_approval: boolean;
  payout_component: string | null;
  payout_component_name: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ClaimListItem {
  id: string;
  title: string;
  claim_date: string;
  claimed_amount: string;
  approved_amount: string | null;
  currency: string;
  status: ClaimStatusType;
  claim_type: string;
  claim_type_name: string;
  employee: string;
  employee_name: string;
  pay_period: string | null;
  attachment_count: number;
  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ClaimActionLogItem {
  id: string;
  action: string;
  actor: string | null;
  actor_email: string | null;
  from_status: string;
  to_status: string;
  notes: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ClaimDetail extends ClaimListItem {
  description: string;
  approval_notes: string;
  rejection_reason: string;
  claim_type_detail: ClaimType;
  reviewed_by: string | null;
  reviewed_by_email: string | null;
  variable_input: string | null;
  paid_at: string | null;
  action_logs: ClaimActionLogItem[];
}

export interface ClaimAttachment {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  notes: string;
  uploaded_by: string | null;
  created_at: string;
}

// ------------------------------------------------------------------ Generic
export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

/** Standard DRF error shape */
export interface ApiErrorResponse {
  detail?: string;
  [field: string]: unknown;
}
