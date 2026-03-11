/**
 * Parse a DRF error response body into human-friendly messages.
 *
 * Backend wraps errors as:
 *   { error: { code, message, details?: { field: [msgs] } } }
 *
 * Instead of raw "employee_id: This field may not be blank." this produces
 * "Employee ID cannot be blank" — proper field names and natural phrasing.
 */
export function parseApiError(body: unknown, fallback = "Something went wrong"): string {
  if (!body || typeof body !== "object") return fallback;

  const obj = body as Record<string, unknown>;

  // Standard DRF custom wrapper: { error: { code, message, details } }
  const inner = obj.error;
  if (inner && typeof inner === "object") {
    const err = inner as Record<string, unknown>;
    const details = err.details;
    if (details && typeof details === "object") {
      return humanizeFieldErrors(details as Record<string, unknown>);
    }
    if (typeof err.message === "string" && err.message) {
      return err.message;
    }
  }

  // Flat DRF errors (no wrapper): { field: [msgs] } or { detail: "msg" }
  if (typeof obj.detail === "string") return obj.detail;

  return humanizeFieldErrors(obj) || fallback;
}

/* ------------------------------------------------------------------ */
/*  Field name → human label map                                      */
/* ------------------------------------------------------------------ */

const FIELD_LABELS: Record<string, string> = {
  employee_id: "Employee ID",
  first_name: "First name",
  last_name: "Last name",
  middle_name: "Middle name",
  work_email: "Work email",
  personal_email: "Personal email",
  date_of_birth: "Date of birth",
  date_of_joining: "Date of joining",
  date_of_confirmation: "Date of confirmation",
  date_of_exit: "Date of exit",
  employment_type: "Employment type",
  notice_period_days: "Notice period",
  phone: "Phone number",
  gender: "Gender",
  department: "Department",
  designation: "Designation",
  grade: "Grade",
  location: "Location",
  status: "Status",
  email: "Email",
  name: "Name",
  subdomain: "Subdomain",
  legal_name: "Legal name",
  display_name: "Display name",
  primary_contact_email: "Contact email",
  primary_contact_name: "Contact name",
  timezone: "Timezone",
  currency: "Currency",
  payroll_frequency: "Payroll frequency",
  pay_day: "Pay day",
  overtime_multiplier: "Overtime multiplier",
  work_hours_per_day: "Work hours per day",
  work_days_per_week: "Work days per week",
  role_code: "Role",
  annual_ctc: "Annual CTC",
  effective_from: "Effective from",
  effective_to: "Effective to",
  component_type: "Component type",
  category: "Category",
  code: "Code",
  calc_type: "Calculation type",
  calc_value: "Calculation value",
  admin_email: "Admin email",
  reason: "Reason",
  non_field_errors: "",
  detail: "",
};

/**
 * Convert snake_case field name to a readable label.
 * Uses the lookup table first, falls back to auto-formatting.
 */
function humanizeField(field: string): string {
  if (FIELD_LABELS[field] !== undefined) return FIELD_LABELS[field];
  // Auto-convert: "some_field_name" → "Some field name"
  const words = field.replace(/_/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * Rewrite common DRF validation messages into natural language.
 */
function humanizeMessage(field: string, raw: string): string {
  const label = humanizeField(field);
  const msg = raw.trim().replace(/\.$/, ""); // strip trailing dot

  // "This field may not be blank." → "X cannot be blank"
  if (/this field may not be blank/i.test(msg)) {
    return `${label} cannot be blank`;
  }
  // "This field is required." → "X is required"
  if (/this field is required/i.test(msg)) {
    return `${label} is required`;
  }
  // "This field may not be null." → "X is required"
  if (/this field may not be null/i.test(msg)) {
    return `${label} is required`;
  }
  // "Ensure this field has no more than X characters."
  const maxLen = msg.match(/no more than (\d+) character/i);
  if (maxLen) {
    return `${label} must be ${maxLen[1]} characters or fewer`;
  }
  // "Ensure this field has at least X characters."
  const minLen = msg.match(/at least (\d+) character/i);
  if (minLen) {
    return `${label} must be at least ${minLen[1]} characters`;
  }
  // "Enter a valid email address."
  if (/valid email/i.test(msg)) {
    return `${label} must be a valid email address`;
  }
  // "A valid integer is required."
  if (/valid integer/i.test(msg)) {
    return `${label} must be a number`;
  }
  // "A valid number is required."
  if (/valid number/i.test(msg)) {
    return `${label} must be a valid number`;
  }
  // "This field must be unique." / "... with this ... already exists." / "A record with this X already exists."
  if (/must be unique/i.test(msg) || /already exists/i.test(msg)) {
    // If the message already reads naturally (e.g. "An employee with this Employee ID already exists")
    // just return it directly instead of prepending the field label again.
    if (/^a\b/i.test(msg) || /^an\b/i.test(msg)) {
      return msg.charAt(0).toUpperCase() + msg.slice(1);
    }
    return label ? `${label} already exists` : "This value already exists";
  }
  // "Ensure this value is greater than or equal to X."
  const gteMatch = msg.match(/greater than or equal to (\S+)/i);
  if (gteMatch) {
    return `${label} must be at least ${gteMatch[1]}`;
  }
  // "Ensure this value is less than or equal to X."
  const lteMatch = msg.match(/less than or equal to (\S+)/i);
  if (lteMatch) {
    return `${label} must be at most ${lteMatch[1]}`;
  }
  // "Invalid pk ... - object does not exist."
  if (/does not exist/i.test(msg) || /invalid pk/i.test(msg)) {
    return label ? `${label} is not valid` : "The selected item does not exist";
  }
  // "Date has wrong format."
  if (/wrong format/i.test(msg) && /date/i.test(msg)) {
    return `${label} has an invalid date format`;
  }

  // Non-field errors or detail — return message as-is
  if (!label) return msg;

  // Default: "Label — message"
  return `${label} — ${msg}`;
}

/**
 * Turn { field: [msg, ...], field2: ... } into human-friendly sentences
 * joined by ". "
 */
function humanizeFieldErrors(obj: Record<string, unknown>): string {
  const parts: string[] = [];

  for (const [key, val] of Object.entries(obj)) {
    const rawMessages = Array.isArray(val)
      ? val.map(String)
      : typeof val === "object" && val !== null
        ? [JSON.stringify(val)]
        : [String(val ?? "")];

    for (const raw of rawMessages) {
      parts.push(humanizeMessage(key, raw));
    }
  }

  return parts.join(". ");
}
