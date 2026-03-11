# Payroll SaaS Platform

A secure, scalable, multi-tenant payroll management SaaS built with **Django 5.1**, **Next.js 15**, **PostgreSQL 16**, **Redis 7**, and **Celery 5**.

> **One command to run everything.** Docker handles all dependencies — no local Python, Node, or database installs needed.

---

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start (New Setup)](#quick-start-new-setup)
- [How the System Works — Complete Guide](#how-the-system-works--complete-guide)
  - [Phase 1: Platform Setup & First Login](#phase-1-platform-setup--first-login)
  - [Phase 2: Company & User Onboarding](#phase-2-company--user-onboarding)
  - [Phase 3: Company Configuration](#phase-3-company-configuration)
  - [Phase 4: Organization Structure](#phase-4-organization-structure)
  - [Phase 5: Employee Management](#phase-5-employee-management)
  - [Phase 6: Compensation Setup](#phase-6-compensation-setup)
  - [Phase 7: Payroll Calendar & Pay Periods](#phase-7-payroll-calendar--pay-periods)
  - [Phase 8: Django Admin](#phase-8-django-admin-power-user-interface)
  - [Manual Testing Walkthrough](#manual-testing-walkthrough)
  - [API Authentication for Manual Testing](#api-authentication-for-manual-testing)
  - [Seed Commands Reference](#seed-commands-reference)
- [Pulling Latest Changes](#pulling-latest-changes)
- [Service URLs](#service-urls)
- [Developer Commands](#developer-commands)
- [Running Tests](#running-tests)
- [Project Structure](#project-structure)
- [Environment Configuration](#environment-configuration)
- [API Endpoints](#api-endpoints)
- [Git Workflow](#git-workflow)
- [Troubleshooting](#troubleshooting)
- [Security Notes](#security-notes)

---

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  Next.js 15  │────▶│  Django 5.1   │────▶│ PostgreSQL 16  │
│  :3000       │     │  DRF  :8000   │     │  :5432         │
└─────────────┘     └──────┬───────┘     └───────────────┘
                           │
                    ┌──────▼───────┐
                    │   Redis 7     │
                    │   :6379       │
                    └──────┬───────┘
                           │
              ┌────────────┼────────────┐
              │                         │
       ┌──────▼───────┐         ┌──────▼───────┐
       │ Celery Worker │         │ Celery Beat   │
       │ (async tasks) │         │ (scheduler)   │
       └──────────────┘         └──────────────┘
```

| Service | Technology | Default Port |
|---|---|---|
| Backend API | Django 5.1 + DRF 3.15 | 8000 |
| Frontend | Next.js 15 (React 19, TypeScript) | 3000 |
| Database | PostgreSQL 16 (Alpine) | 5432 |
| Cache / Broker | Redis 7 (Alpine) | 6379 |
| Async Worker | Celery 5.4 (Redis broker) | — |
| Scheduler | Celery Beat | — |

---

## Prerequisites

| Tool | Version | Check |
|---|---|---|
| **Docker** | v24+ | `docker --version` |
| **Docker Compose** | v2+ (built into Docker Desktop) | `docker compose version` |
| **Git** | Any recent version | `git --version` |
| **Make** *(optional)* | Any version | `make --version` |

> **That's it.** You do NOT need Python, Node.js, PostgreSQL, or Redis installed locally — Docker provides everything.

---

## Quick Start (New Setup)

Run these commands when cloning the project for the **first time**:

### 1. Clone the repository

```bash
git clone https://github.com/Steve0a0/payroll-saas.git payroll-saas
cd payroll-saas
```

### 2. Create the environment file

```bash
# Linux / macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

> The defaults in `.env.example` are pre-configured for local development. No changes needed to get started.

### 3. Start all services

```bash
docker compose up --build
```

This will:
- Pull base images (Python 3.12, Node 20, PostgreSQL 16, Redis 7)
- Build the backend and frontend Docker images
- Install all Python and Node dependencies
- Start PostgreSQL and Redis, wait for them to be healthy
- Run Django database migrations automatically
- Start the Django API server with hot-reload
- Start the Next.js dev server with hot-reload
- Start Celery worker and Celery Beat scheduler

**First build takes 3–5 minutes.** Subsequent starts are much faster.

### 4. Create an admin user

Open a **new terminal** and run:

```bash
docker compose exec backend python manage.py createsuperuser
```

Or use the quick-start shortcut:

```bash
# Creates a company + platform admin user (sysadmin@payrollsaas.io / AdminPass123!)
docker compose exec backend python manage.py create_demo_company
docker compose exec backend python manage.py create_demo_user --superuser
```

### 5. Verify everything works

| What | URL | Expected |
|---|---|---|
| Frontend | http://localhost:3000 | Next.js app loads |
| API Docs (Swagger) | http://localhost:8000/api/docs/ | Interactive API explorer |
| Health Check | http://localhost:8000/health/ | `{"status": "healthy"}` |
| Django Admin | http://localhost:8000/admin/ | Login page |

**You're done!** The full stack is running.

---

## How the System Works — Complete Guide

This section explains the **entire system flow** from first login to running payroll. Follow it in order — each step builds on the previous one.

### The Big Picture

```
Platform Admin creates a Company
        ↓
Invites a Company Admin
        ↓
Company Admin accepts invitation → account created → company activates
        ↓
Company Admin sets up Company Settings (payroll frequency, pay day, etc.)
        ↓
Creates Departments, Designations, Grades, Locations
        ↓
Adds Employees (personal info + employment details)
        ↓
Creates Salary Components (Basic, HRA, PF, etc.)
        ↓
Builds Salary Structures (templates splitting CTC into components)
        ↓
Assigns Salary Structures to Employees (with CTC amount + effective date)
        ↓
Creates Payroll Calendar + Generates Pay Periods for the Financial Year
        ↓
Locks periods after review → Closes periods when finalized
```

---

### Phase 1: Platform Setup & First Login

#### 1.1 Seed initial data (quickest way to start)

```bash
docker compose exec backend python manage.py seed_roles
docker compose exec backend python manage.py create_demo_company --name "Northwind Technologies Pvt. Ltd." --subdomain northwind
docker compose exec backend python manage.py create_demo_user --email sysadmin@payrollsaas.io --password AdminPass123! --scope platform --superuser
```

Or all at once: `make demo-data`

#### 1.2 Login

1. Open **http://localhost:3000/login**
2. Enter `sysadmin@payrollsaas.io` / `AdminPass123!`
3. You land on the **Dashboard** showing platform admin stats (Companies, Total Users, etc.)

#### 1.3 Check system health

Go to **http://localhost:3000/status** — you should see green dots for Backend API, Database, Redis, and Celery Workers.

---

### Phase 2: Company & User Onboarding

#### 2.1 Create a company (Platform Admin)

1. Navigate to **Dashboard → Companies** (sidebar under PLATFORM)
2. Click **"Create Company"**
3. Fill in:
   - **Company Name**: e.g., `CloudNest Solutions Pvt. Ltd.`
   - **Subdomain**: auto-generated (e.g., `cloudnest-solutions`)
   - **Contact Name** / **Contact Email**: optional
   - **Admin Email**: enter the email of the person who will manage this company (e.g., `priya.nair@cloudnest.io`)
4. Click **Create** → the company is created in **DRAFT** status
5. An invitation URL is displayed — copy it (in local dev it's shown in a banner)

> **Via API (Swagger):** `POST /api/v1/platform-admin/companies/` with body:
> ```json
> { "name": "CloudNest Solutions Pvt. Ltd.", "subdomain": "cloudnest-solutions", "admin_email": "priya.nair@cloudnest.io" }
> ```

#### 2.2 Accept the invitation (Company Admin)

1. Open the invitation URL: `http://localhost:3000/invitations/accept?token=<token>`
2. The form shows the invitee's email (read-only), company name, and role
3. Fill in **First Name**, **Last Name**, **Password**, **Confirm Password**
4. Click **Accept & Create Account**
5. You are auto-logged in and redirected to the **Dashboard**
6. The company status automatically changes from **DRAFT → ACTIVE**

> **Via API:** First validate: `GET /api/v1/invitations/validate/?token=<token>`, then accept:
> ```json
> POST /api/v1/invitations/accept/
> { "token": "<token>", "first_name": "Priya", "last_name": "Nair", "password": "SecurePass123!" }
> ```

#### 2.3 Invite more team members (Company Admin)

1. Go to **Dashboard → Users** (sidebar under MANAGEMENT)
2. Click **"Invite User"**
3. Enter their email and select a role:
   - **Company Admin** — full control
   - **HR** — manage employees, invite users, view payroll
   - **Payroll Admin** — manage payroll runs, compensation
   - **Finance** — view/approve payroll, reports
   - **Viewer** — read-only access
4. Click **Send Invitation** → invitation email is sent (async via Celery)

#### 2.4 Company lifecycle management (Platform Admin)

From the **Companies** page, you can:
- **Suspend** a company (blocks all company user logins, reversible)
- **Reactivate** a suspended company
- **Disable** a company (permanent — cannot be undone)

---

### Phase 3: Company Configuration

#### 3.1 Update company profile

1. Go to **Dashboard → Company Settings** (sidebar under MANAGEMENT)
2. **Company Profile** tab:
   - Company Name, Legal Name, Display Name
   - Contact Email, Contact Name
   - Timezone (e.g., `Asia/Kolkata`), Currency (e.g., `INR`)
3. Click **Save Profile**

#### 3.2 Configure payroll settings

1. **Payroll Settings** tab:
   - **Payroll Frequency**: Monthly / Weekly / Biweekly / Semimonthly
   - **Pay Day**: 1–31 (e.g., `25` = salary credited on the 25th)
   - **Overtime Multiplier**: e.g., `1.5`
   - **Work Hours Per Day**: e.g., `8`
   - **Work Days Per Week**: e.g., `5`
2. Click **Save Settings**

---

### Phase 4: Organization Structure

Set up these **before** adding employees — they're used as dropdown choices.

#### 4.1 Create departments

1. Go to **Dashboard → Employees**
2. The departments, designations, grades, and locations are managed through the API or Django Admin
3. **Via API:** `POST /api/v1/employees/departments/`
   ```json
   { "name": "Engineering", "code": "ENG" }
   { "name": "Human Resources", "code": "HR" }
   { "name": "Finance", "code": "FIN" }
   ```
4. Departments support **hierarchy** — set `parent` to create sub-departments

#### 4.2 Create designations

`POST /api/v1/employees/designations/`
```json
{ "name": "Software Engineer", "code": "SWE", "level": 3 }
{ "name": "Senior Engineer", "code": "SR_SWE", "level": 5 }
{ "name": "Engineering Manager", "code": "ENG_MGR", "level": 7 }
```
> `level` represents seniority (0 = entry level, higher = more senior)

#### 4.3 Create grades

`POST /api/v1/employees/grades/`
```json
{ "name": "Grade A", "code": "GA", "rank": 1 }
{ "name": "Grade B", "code": "GB", "rank": 2 }
```

#### 4.4 Create locations

`POST /api/v1/employees/locations/`
```json
{ "name": "Mumbai HQ", "code": "MUM", "city": "Mumbai", "state": "Maharashtra", "country": "IN" }
```

> **Shortcut:** Run `docker compose exec backend python manage.py seed_sample_employees --company-subdomain northwind` to auto-create 5 departments, 6 designations, 5 grades, 2 locations, and 5 sample employees.

#### 4.5 Django Admin alternative

Go to **http://localhost:8000/admin/** and manage all of the above with a full GUI. Login with your superuser credentials.

---

### Phase 5: Employee Management

#### 5.1 Add a new employee (UI)

1. Go to **Dashboard → Employees** (sidebar under PAYROLL)
2. Click **"Add Employee"**
3. Fill in:
   - **Personal Info**: Employee ID (e.g., `EMP001`), First Name, Last Name, Work Email, Phone, DOB, Gender
   - **Employment Details**: Department, Designation, Grade, Location (dropdowns), Employment Type, Date of Joining, Initial Status (`Draft` or `Active`)
4. Click **Create Employee**

> **Via API:** `POST /api/v1/employees/employees/`
> ```json
> {
>   "employee_id": "EMP001",
>   "first_name": "Vikram",
>   "last_name": "Mehta",
>   "work_email": "vikram.mehta@cloudnest.io",
>   "date_of_joining": "2025-04-01",
>   "department": "<department-uuid>",
>   "designation": "<designation-uuid>",
>   "employment_type": "full_time",
>   "status": "active"
> }
> ```

#### 5.2 View & edit employee details

1. Click any employee in the list to open their **detail page**
2. Navigate through **5 tabs**:
   - **Profile** — edit personal info (name, email, phone, DOB)
   - **Employment** — view/edit department, designation, employment type, joining date
   - **Statutory** — view PAN, Aadhaar, UAN, PF Number (read-only in UI, write via API or Django Admin)
   - **Bank Details** — view bank accounts (manage via API or Admin)
   - **Salary** — view assignment history, assign new structures

#### 5.3 Add bank details (API)

```
POST /api/v1/employees/employees/<employee-id>/bank-details/
```
```json
{
  "bank_name": "HDFC Bank",
  "branch_name": "Mumbai Main",
  "account_number": "1234567890",
  "ifsc_code": "HDFC0001234",
  "account_type": "savings",
  "is_primary": true
}
```

#### 5.4 Add statutory details (API)

```
PUT /api/v1/employees/employees/<employee-id>/statutory/
```
```json
{
  "pan": "ABCDE1234F",
  "aadhaar": "123456789012",
  "uan": "100123456789",
  "pf_number": "MH/BOM/12345/123"
}
```
> PAN and Aadhaar are **write-only** — the API returns masked values (e.g., `XXXXX1234F`)

#### 5.5 Upload documents (API)

```
POST /api/v1/employees/employees/<employee-id>/documents/
Content-Type: multipart/form-data

title: Offer Letter
doc_type: offer_letter
file: <upload file>
```
> Max 10 MB. Allowed types: pdf, doc, docx, jpg, jpeg, png

#### 5.6 Employee status changes

From the employee detail page or API, you can change status:

| From | To | Notes |
|---|---|---|
| `draft` | `active` | Employee officially joins |
| `active` | `on_notice` | Resignation filed |
| `active` | `on_leave` | Extended leave |
| `active` | `suspended` | Under investigation |
| `on_notice` | `terminated` | Exit processed |
| `active` | `retired` | Retirement |

**Employee Exit** (terminates everything cleanly):
```
POST /api/v1/employees/employees/<employee-id>/exit/
{ "date_of_exit": "2026-03-31", "reason": "resignation" }
```
This sets status to `terminated`, records the exit date, and **auto-closes all open salary assignments**.

---

### Phase 6: Compensation Setup

#### 6.1 Create salary components (building blocks)

Go to **Dashboard → Compensation → Components** or use the API.

**From the UI:**
1. Click **"New Component"**
2. Fill in:
   - **Name**: e.g., `Basic Salary`
   - **Code**: e.g., `BASIC` (auto-uppercased)
   - **Type**: Earning / Deduction / Employer Contribution
   - **Category**: basic, hra, da, conveyance, medical, special, lta, bonus, pf, esic, pt, tds, other
   - **Taxability**: Fully Taxable / Exempt / Partial
   - **Flags**: Statutory, Proratable, PF Wage, ESIC Wage, PT Wage, Part of Gross

**Standard Indian payroll components (seed all at once):**
```bash
docker compose exec backend python manage.py seed_salary_components --company-subdomain northwind
```
This creates 14 components:

| Code | Name | Type | Notes |
|---|---|---|---|
| `BASIC` | Basic Salary | Earning | PF/ESIC wage, taxable |
| `HRA` | House Rent Allowance | Earning | Partially exempt |
| `DA` | Dearness Allowance | Earning | PF/ESIC wage |
| `CONV` | Conveyance Allowance | Earning | Exempt up to limit |
| `MED` | Medical Allowance | Earning | Exempt |
| `SA` | Special Allowance | Earning | Taxable, balances CTC |
| `LTA` | Leave Travel Allowance | Earning | Exempt |
| `BONUS` | Performance Bonus | Earning | Taxable |
| `PF_EMP` | Employee PF | Deduction | 12% statutory |
| `ESI_EMP` | Employee ESI | Deduction | 0.75% statutory |
| `PT` | Professional Tax | Deduction | Statutory |
| `TDS` | Tax Deducted at Source | Deduction | Taxable |
| `PF_ER` | Employer PF | Employer Contribution | 12% statutory |
| `ESI_ER` | Employer ESI | Employer Contribution | 3.25% statutory |

#### 6.2 Build salary structures (CTC templates)

Go to **Dashboard → Compensation → Structures**

1. Click **"New Structure"**
2. Enter:
   - **Name**: e.g., `Standard Engineering`
   - **Code**: e.g., `STD_ENG` (auto-generated from name)
3. **Add component lines** — each line defines how a component is calculated:

| Component | Calc Type | Value | Meaning |
|---|---|---|---|
| Basic Salary | % of CTC | 40 | Basic = 40% of Annual CTC |
| HRA | % of Basic | 50 | HRA = 50% of Basic |
| Conveyance | Flat Amount | 1600 | ₹1,600/month fixed |
| Special Allowance | % of CTC | 10 | 10% of CTC |
| Employee PF | % of Basic | 12 | PF deduction = 12% of Basic |
| Employer PF | % of Basic | 12 | Company's PF contribution |
| Professional Tax | Flat Amount | 200 | ₹200/month |

4. Click **Create Structure**

#### 6.3 Preview salary breakdown (calculator)

Go to **Dashboard → Compensation → Preview**

1. Select a structure from the dropdown
2. Enter Annual CTC (e.g., `1200000` for ₹12 lakhs)
3. Click **Preview**
4. See the full breakdown:
   - **4 summary cards**: Annual CTC, Monthly Gross, Monthly Deductions, Monthly Net
   - **Detail table**: each component with type, calc method, monthly amount, annual amount
   - **Footer totals**: Total Earnings, Total Deductions, Employer Contributions

> This is read-only — no data is saved. Use it to verify structure math before assigning.

#### 6.4 Assign salary structure to an employee

**From the UI:**
1. Go to **Dashboard → Employees** → click an employee → **Salary** tab
2. Click **"Assign Structure"**
3. Fill in:
   - **Salary Structure**: select from dropdown
   - **Annual CTC**: e.g., `1200000`
   - **Effective From**: e.g., `2025-04-01` (when this salary starts)
   - **Effective To**: leave empty for current/ongoing
   - **Reason**: e.g., `New hire` or `Annual revision`
4. Click **Assign Structure**

> **What happens behind the scenes:**
> - If the employee had a previous open-ended assignment, it's **auto-closed** (effective_to set to new effective_from)
> - If the pay period covering `effective_from` is **LOCKED or CLOSED**, the assignment is **blocked** (you must unlock the period first)

**Via API:**
```
POST /api/v1/employees/employees/<employee-id>/salary-assignments/
```
```json
{
  "structure": "<structure-uuid>",
  "annual_ctc": 1200000,
  "effective_from": "2025-04-01",
  "reason": "New hire"
}
```

**View current assignment + full breakdown:**
```
GET /api/v1/employees/employees/<employee-id>/salary-assignments/current/
```

---

### Phase 7: Payroll Calendar & Pay Periods

#### 7.1 Create a payroll calendar

Go to **Dashboard → Payroll Calendar → Calendars**

1. Click **"New Calendar"** (or use the create button)
2. Fill in:
   - **Name**: e.g., `Monthly Payroll (India)`
   - **Code**: e.g., `MON_IN`
   - **Country Code**: `IN` (India — FY runs Apr to Mar) or `US` (Jan to Dec)
   - **Timezone**: `Asia/Kolkata`
   - **Period Type**: Monthly
   - **Pay Day**: `25` (salary credited on the 25th)
   - **Cutoff Day**: `20` (attendance cutoff on the 20th)
   - **Is Active**: checked
   - **Is Default**: checked (one default per company)
3. Click **Create**

#### 7.2 Generate pay periods for a financial year

1. On the **Calendars** page, click the calendar's row action → **"Generate Periods"**
2. Select a financial year (e.g., `2025-2026` for India = Apr 2025 → Mar 2026)
3. Click **Generate** → 12 monthly periods are created, all in **OPEN** status

> **Via API:**
> ```
> POST /api/v1/payroll/calendars/<calendar-id>/generate-periods/
> { "fy_start_year": 2025 }
> ```

**Check available FY years:** `GET /api/v1/payroll/calendars/<id>/available-fy-years/`
**Check generated FY years:** `GET /api/v1/payroll/calendars/<id>/generated-fy-years/`

#### 7.3 Manage pay period lifecycle

Go to **Dashboard → Payroll Calendar → Pay Periods**

Filter by calendar and financial year. Each period shows its status and available actions:

| Status | What it means | Available actions |
|---|---|---|
| **OPEN** 🟢 | Data entry allowed. Salary assignments can be created/modified for dates in this period | **Lock** |
| **LOCKED** 🟡 | Frozen for review. No salary data changes allowed for this period | **Unlock** (back to OPEN), **Close** |
| **CLOSED** 🔴 | Permanently finalized. Cannot be reopened | None — shows "Finalized" |

**Typical monthly workflow:**
1. Period starts as **OPEN** — HR adds/edits employee salary assignments
2. After cutoff day → admin **Locks** the period (no more edits)
3. Payroll team reviews, runs calculations
4. After approval → admin **Closes** the period (permanent, irreversible)

> **Via API:**
> ```
> POST /api/v1/payroll/periods/<period-id>/lock/
> POST /api/v1/payroll/periods/<period-id>/unlock/
> POST /api/v1/payroll/periods/<period-id>/close/
> ```

---

### Phase 8: Django Admin (Power User Interface)

The Django Admin at **http://localhost:8000/admin/** gives you full CRUD access to everything:

| Section | What you can do |
|---|---|
| **Users** | View/edit all users, filter by scope/status/company |
| **Companies** | View/edit company details + inline settings |
| **Roles & Permissions** | View seeded roles, see permission assignments |
| **Invitations** | View invitation status, token hashes, expiry dates |
| **Departments / Designations / Grades / Locations** | Full CRUD with company filters |
| **Employees** | Full detail view with inline statutory, bank, document sections |
| **Salary Components** | View/edit components with all flags (taxability, statutory, PF wage, etc.) |
| **Salary Structures** | View structures with inline component lines |
| **Salary Assignments** | View/edit assignments, see effective dates |
| **Payroll Calendars** | View calendars with inline pay periods |
| **Pay Periods** | View/edit period status, locked/closed timestamps |
| **Audit Logs** | Browse the immutable audit trail (who did what, when, from where) |

---

### Manual Testing Walkthrough

Follow this **step-by-step** to test the entire system end-to-end:

#### Step 1: Quick setup

```bash
# Start everything
docker compose up --build -d

# Seed all data
docker compose exec backend python manage.py seed_roles
docker compose exec backend python manage.py create_demo_company --name "Northwind Technologies Pvt. Ltd." --subdomain northwind
docker compose exec backend python manage.py create_demo_user --email sysadmin@payrollsaas.io --password AdminPass123! --scope platform --superuser
docker compose exec backend python manage.py seed_sample_employees --company-subdomain northwind
docker compose exec backend python manage.py seed_salary_components --company-subdomain northwind
docker compose exec backend python manage.py seed_demo_compensation --company-subdomain northwind
docker compose exec backend python manage.py seed_demo_payroll_calendar --company-subdomain northwind
```

#### Step 2: Test platform admin flow

1. **Login** at http://localhost:3000/login with `sysadmin@payrollsaas.io` / `AdminPass123!`
2. **Dashboard** — verify you see platform stats (Companies, Total Users)
3. **Companies** — verify "Northwind Technologies Pvt. Ltd." appears with status ACTIVE
4. **Create a new company** — click Create Company, fill in details + admin email
5. **Copy the invitation URL** shown in the banner

#### Step 3: Test invitation flow

1. Open the invitation URL in an **incognito/private browser window**
2. Fill in name + password → accept
3. Verify you're auto-logged in and see the company dashboard
4. Verify the company changed from DRAFT to ACTIVE

#### Step 4: Test employee management

1. Go to **Employees** page — verify seeded employees appear
2. **Add a new employee** — click Add Employee, fill in details, create
3. **View employee detail** — click into the new employee, check all tabs
4. **Change status** — try changing from `draft` → `active`

#### Step 5: Test compensation

1. Go to **Compensation → Components** — verify 14 seeded components exist
2. **Create a new component** — try adding a custom one
3. Go to **Compensation → Structures** — verify seeded structures exist
4. **Create a new structure** — add component lines with different calc types
5. Go to **Compensation → Preview** — select a structure, enter a CTC, verify breakdown math
6. Go to an **Employee → Salary tab** — click Assign Structure, assign one, verify it appears in history

#### Step 6: Test payroll calendar

1. Go to **Payroll → Calendars** — verify seeded calendar exists
2. Go to **Payroll → Pay Periods** — verify 12 periods for FY 2025-2026 exist (all OPEN)
3. **Lock a period** — click Lock on April 2025, verify status changes to LOCKED
4. **Try creating a salary assignment** for a date in the locked period — verify it's blocked with an error
5. **Unlock the period** — click Unlock, verify it goes back to OPEN
6. **Lock + Close a period** — lock it, then close it, verify it shows "Finalized" and cannot be changed

#### Step 7: Test access control

1. **Invite a Viewer** from the Users page
2. Accept in incognito → login as the Viewer
3. Verify they can **see** employees and compensation but **cannot** add/edit/delete

#### Step 8: Test via Swagger (API)

1. Open **http://localhost:8000/api/docs/**
2. Click **Authorize** → enter JWT token (get it from `POST /api/v1/auth/login/`)
3. Try each endpoint group — verify responses match expected data

#### Step 9: Test audit trail

1. Open **http://localhost:8000/admin/** → Audit Logs
2. Verify entries exist for: login, company creation, invitations, employee changes, salary assignments, period locks
3. Each entry shows: actor, action, target, timestamp, IP address

#### Step 10: Test health checks

1. **http://localhost:8000/health/** — should show `{"status": "healthy"}`
2. **http://localhost:3000/status** — should show all green dots
3. Try stopping Redis: `docker compose stop redis` → check health again (should show degraded)
4. Restart: `docker compose start redis`

---

### API Authentication for Manual Testing

To test API endpoints directly (via Swagger, Postman, or curl):

**Get a token:**
```bash
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "sysadmin@payrollsaas.io", "password": "AdminPass123!"}'
```

**Response:**
```json
{
  "access": "eyJ0eXAi...",
  "refresh": "eyJ0eXAi...",
  "user": { "id": "...", "email": "sysadmin@payrollsaas.io", "scope": "platform" }
}
```

**Use the access token:**
```bash
curl http://localhost:8000/api/v1/employees/employees/ \
  -H "Authorization: Bearer eyJ0eXAi..."
```

**Refresh when expired (access tokens expire in ~5 minutes):**
```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh/ \
  -H "Content-Type: application/json" \
  -d '{"refresh": "eyJ0eXAi..."}'
```

---

### Seed Commands Reference

Run these inside the backend container. All are **idempotent** (safe to re-run).

```bash
# Full environment (run in this order)
docker compose exec backend python manage.py seed_roles
docker compose exec backend python manage.py create_demo_company --name "Northwind Technologies Pvt. Ltd." --subdomain northwind
docker compose exec backend python manage.py create_demo_user --email sysadmin@payrollsaas.io --password AdminPass123! --scope platform --superuser
docker compose exec backend python manage.py seed_sample_employees --company-subdomain northwind
docker compose exec backend python manage.py seed_salary_components --company-subdomain northwind
docker compose exec backend python manage.py seed_demo_compensation --company-subdomain northwind
docker compose exec backend python manage.py seed_demo_payroll_calendar --company-subdomain northwind
```

| Command | What it creates |
|---|---|
| `seed_roles` | 4 platform roles + 5 company roles + all permissions |
| `create_demo_company` | 1 company (ACTIVE) + default settings |
| `create_demo_user` | 1 user (platform superuser or company user) |
| `seed_sample_employees` | 5 departments, 6 designations, 5 grades, 2 locations, 5 employees |
| `seed_salary_components` | 14 standard Indian payroll components |
| `seed_demo_compensation` | 2 salary structures + assignments for 5 employees |
| `seed_demo_payroll_calendar` | 1 payroll calendar + 12 pay periods (FY 2025-2026) |

---

## Pulling Latest Changes

When someone pushes new code and you want to update your local setup:

### Standard update (most common)

```bash
# 1. Pull the latest code
git pull origin main

# 2. Rebuild and restart (picks up new dependencies + migrations)
docker compose up --build -d
```

**That's it.** Docker Compose automatically:
- Rebuilds images if `Dockerfile`, `requirements/*.txt`, or `package.json` changed
- Runs the entrypoint script which applies new migrations
- Restarts services with the new code

### When you see specific changes in a pull

| What changed | Command needed |
|---|---|
| **Any Python/JS code** | `docker compose up --build -d` (volumes auto-sync in dev) |
| **requirements/*.txt** (new Python packages) | `docker compose up --build -d` (image rebuild needed) |
| **package.json** (new Node packages) | `docker compose up --build -d` (image rebuild needed) |
| **New migrations** | Automatic — entrypoint runs `migrate` on boot |
| **Dockerfile changed** | `docker compose up --build -d` |
| **.env.example** has new variables | Copy new variables into your `.env`, then restart |
| **docker-compose.yml changed** | `docker compose up --build -d` |

### If something breaks after a pull

```bash
# Nuclear option — full clean rebuild
docker compose down -v          # stop everything, remove DB data
docker compose build --no-cache # rebuild images from scratch
docker compose up               # start fresh
```

> **Note:** `docker compose down -v` deletes the database volume. You'll need to run `createsuperuser` again.

### Quick reference for daily workflow

```bash
# Morning — start your day
git pull origin main
docker compose up -d

# Working — code changes auto-reload (volumes are mounted)
# Just save your files — Django and Next.js hot-reload automatically

# Done for the day — stop services
docker compose down

# Or leave them running — they auto-restart on crash
```

---

## Service URLs

| Service | URL |
|---|---|
| **Frontend** | http://localhost:3000 |
| **Backend API** | http://localhost:8000 |
| **Swagger Docs** | http://localhost:8000/api/docs/ |
| **ReDoc** | http://localhost:8000/api/redoc/ |
| **OpenAPI Schema** | http://localhost:8000/api/schema/ |
| **Django Admin** | http://localhost:8000/admin/ |
| **Health (combined)** | http://localhost:8000/health/ |
| **Liveness Probe** | http://localhost:8000/health/live/ |
| **Readiness Probe** | http://localhost:8000/health/ready/ |

---

## Developer Commands

### Using Make (recommended)

```bash
make help    # Show all available commands
```

| Category | Command | Description |
|---|---|---|
| **Docker** | `make up` | Start all services (detached) |
| | `make up-attached` | Start with visible logs |
| | `make down` | Stop all services |
| | `make build` | Build all images |
| | `make rebuild` | Rebuild from scratch (no cache) |
| | `make logs` | Follow all logs |
| | `make logs-backend` | Follow backend logs |
| | `make logs-worker` | Follow Celery worker logs |
| | `make ps` | Show running containers |
| **Backend** | `make backend-shell` | Django shell (IPython) |
| | `make backend-bash` | Bash inside backend container |
| | `make backend-migrate` | Run DB migrations |
| | `make backend-makemigrations` | Create migration files |
| | `make backend-superuser` | Create admin user |
| | `make backend-test` | Run all tests (pytest) |
| | `make backend-test-coverage` | Tests + coverage report |
| | `make backend-lint` | Run flake8, black, isort checks |
| | `make backend-format` | Auto-format Python code |
| **Frontend** | `make frontend-lint` | Run ESLint |
| | `make frontend-build` | Production build |
| **Database** | `make db-reset` | Full database reset (destroys data) |
| | `make db-dump` | Dump DB to `backup.sql` |
| | `make db-backup` | Timestamped compressed backup |
| **Celery** | `make celery-test-task` | Dispatch a test task |
| **Demo** | `make demo-data` | Create demo company + admin user |
| **Cleanup** | `make clean` | Stop + remove volumes |
| | `make clean-all` | Full cleanup including images |

### Without Make (raw Docker commands)

```bash
# Start
docker compose up --build -d

# Stop
docker compose down

# View logs
docker compose logs -f backend

# Run migrations
docker compose exec backend python manage.py migrate

# Create superuser
docker compose exec backend python manage.py createsuperuser

# Open Django shell
docker compose exec backend python manage.py shell

# Run tests
docker compose exec backend python manage.py test --verbosity 2

# Check container status
docker compose ps
```

---

## Running Tests

### Backend (Django)

```bash
# All tests
docker compose exec backend python manage.py test --verbosity 2

# Specific app
docker compose exec backend python manage.py test apps.payroll.tests --verbosity 2

# With pytest (if available)
docker compose exec backend pytest

# With coverage
docker compose exec backend coverage run -m pytest
docker compose exec backend coverage report
```

### Frontend (Next.js)

```bash
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```

---

## Project Structure

```
payroll-saas/
├── backend/                         # Django API server
│   ├── manage.py
│   ├── Dockerfile
│   ├── conftest.py                  # Pytest configuration
│   ├── pytest.ini
│   ├── config/                      # Django project settings
│   │   ├── __init__.py
│   │   ├── celery.py                # Celery app config
│   │   ├── urls.py                  # Root URL routing
│   │   ├── wsgi.py / asgi.py
│   │   └── settings/
│   │       ├── base.py              # Shared settings (all envs)
│   │       ├── local.py             # Local dev (DEBUG=True)
│   │       ├── staging.py           # Staging (SSL, Sentry)
│   │       └── production.py        # Production (max security)
│   ├── apps/
│   │   ├── common/                  # Health checks, audit log, base models
│   │   ├── accounts/                # User model, JWT auth, login/register
│   │   ├── access/                  # Roles, permissions, invitations
│   │   ├── companies/               # Multi-tenant company management
│   │   ├── employees/               # Employee CRUD, departments, org chart
│   │   ├── compensation/            # Salary structures, components, assignments
│   │   └── payroll/                 # Calendars, pay periods, status gates
│   ├── requirements/
│   │   ├── base.txt                 # Shared dependencies
│   │   ├── dev.txt                  # Dev tools (extends base)
│   │   └── prod.txt                 # Production extras (extends base)
│   ├── scripts/
│   │   ├── entrypoint.sh            # Container entrypoint (migrate + serve)
│   │   ├── wait_for_postgres.sh
│   │   └── wait_for_redis.sh
│   ├── templates/
│   ├── static/
│   └── media/
│
├── frontend/                        # Next.js 15 App
│   ├── Dockerfile
│   ├── package.json
│   ├── next.config.ts
│   ├── tsconfig.json
│   ├── src/
│   │   ├── app/                     # Next.js App Router pages
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx
│   │   │   └── dashboard/           # Protected dashboard pages
│   │   ├── components/              # Reusable UI components (shadcn/ui)
│   │   └── lib/
│   │       ├── api/                 # API client helpers per module
│   │       ├── types/               # TypeScript interfaces
│   │       └── utils/               # Shared utilities
│   └── public/
│
├── infra/                           # Infrastructure configs
│   ├── nginx/nginx.conf             # Reverse proxy (staging/prod)
│   ├── docker/
│   ├── scripts/
│   └── env/
│
├── .github/workflows/               # CI/CD pipelines
│   ├── backend-ci.yml               # Python lint + test + vulnerability scan
│   └── frontend-ci.yml              # Node lint + build + audit
│
├── docker-compose.yml               # Base service definitions
├── docker-compose.override.yml      # Local dev overrides (volumes, ports, hot-reload)
├── .env.example                     # Template environment file
├── .gitignore
├── Makefile                         # Developer shortcuts
└── README.md                        # ← You are here
```

---

## Environment Configuration

### Settings files (Django)

| File | When used | DEBUG |
|---|---|---|
| `config/settings/local.py` | Local development | True |
| `config/settings/staging.py` | Staging server | False |
| `config/settings/production.py` | Production server | False |

Controlled by `DJANGO_SETTINGS_MODULE` in `.env`.

### Environment variables

All variables are documented in `.env.example`. Copy it to `.env` and adjust:

```bash
cp .env.example .env
```

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | Which settings file to use |
| `DJANGO_SECRET_KEY` | `django-insecure-dev-key...` | **Change in production** |
| `DJANGO_DEBUG` | `True` | Enable debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,...` | Allowed hostnames |
| `DATABASE_URL` | `postgres://...@postgres:5432/payroll_db` | DB connection string |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery message broker |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend URL for frontend |
| `NEXT_PUBLIC_APP_ENV` | `local` | Environment label in UI |
| `SENTRY_DSN` | *(empty)* | Error tracking (optional) |

> **Important:** `.env` is git-ignored. Only `.env.example` is committed.

---

## API Endpoints

### System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health/` | Combined health check |
| GET | `/health/live/` | Liveness probe |
| GET | `/health/ready/` | Readiness probe (DB + Redis + Celery) |
| GET | `/api/schema/` | OpenAPI 3.0 schema |
| GET | `/api/docs/` | Swagger UI |
| GET | `/api/redoc/` | ReDoc documentation |
| GET | `/api/v1/system/ping/` | Ping/pong |
| GET | `/api/v1/system/version/` | App version + environment |

### Auth

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/login/` | JWT login (email + password) |
| POST | `/api/v1/auth/refresh/` | Refresh access token |
| POST | `/api/v1/auth/register/` | Register new user |

### Core Resources

| Module | Base Path | Operations |
|---|---|---|
| Companies | `/api/v1/companies/` | CRUD |
| Employees | `/api/v1/employees/` | CRUD + org chart + status changes |
| Departments | `/api/v1/employees/departments/` | CRUD |
| Compensation | `/api/v1/compensation/` | Components, structures, assignments |
| Payroll Calendars | `/api/v1/payroll/calendars/` | CRUD + FY generation |
| Pay Periods | `/api/v1/payroll/periods/` | List + lock/unlock/close |
| Access / Roles | `/api/v1/access/` | Roles, invitations, user management |

> Full interactive documentation at **http://localhost:8000/api/docs/**

---

## Git Workflow

### For the project owner (pushing changes)

```bash
# 1. Make your changes (code auto-reloads while Docker is running)

# 2. Stage and commit
git add .
git commit -m "feat: add payroll calendar period locking"

# 3. Push to remote
git push origin main
```

### For collaborators (pulling changes)

```bash
# 1. Pull latest code
git pull origin main

# 2. Rebuild & restart (handles all dependency + migration changes)
docker compose up --build -d

# 3. Done — changes are live locally
```

### Working on branches

```bash
# Create a feature branch
git checkout -b feature/my-feature

# Work, commit, push
git add .
git commit -m "feat: my new feature"
git push origin feature/my-feature

# After merge, switch back and pull
git checkout main
git pull origin main
docker compose up --build -d
```

### When `.env.example` adds new variables

If a pull introduces new environment variables:

```bash
# Check what's new
git diff HEAD~1 .env.example

# Manually add the new variables to your .env file
# (or re-copy and re-fill your values)
```

---

## Troubleshooting

### Containers won't start

```bash
# Check what's happening
docker compose logs -f

# Rebuild everything from scratch
docker compose down -v
docker compose build --no-cache
docker compose up
```

### "Module not found" / Import errors

A Python or Node package was added. Rebuild the images:

```bash
docker compose up --build -d
```

### Database migration errors

```bash
# Check current migration status
docker compose exec backend python manage.py showmigrations

# Apply migrations manually
docker compose exec backend python manage.py migrate

# Nuclear: full DB reset
docker compose down -v
docker compose up --build
```

### Port conflicts (8000, 3000, 5432, 6379)

```bash
# Windows PowerShell — find what's using a port
netstat -ano | findstr :8000

# Linux / macOS
lsof -i :8000
```

Stop the conflicting process or change ports in `docker-compose.override.yml`.

### Frontend hot-reload not working (Windows)

If file changes aren't detected, the compose override already sets `WATCHPACK_POLLING=true`. If still broken:

```bash
docker compose restart frontend
```

### Celery worker not connecting

```bash
# Check Redis
docker compose exec redis redis-cli ping
# Should return: PONG

# Check worker logs
docker compose logs -f celery_worker
```

### Stale Docker cache

```bash
docker compose down
docker system prune -f
docker compose build --no-cache
docker compose up
```

### Wrong settings module

Check your `.env` file:

```
DJANGO_SETTINGS_MODULE=config.settings.local
```

---

## Security Notes

- **Never commit `.env`** — only `.env.example` is tracked in git
- **Change `DJANGO_SECRET_KEY`** in any non-local environment
- **`DEBUG=False`** is enforced in staging and production settings
- **`ALLOWED_HOSTS`** must be explicitly set (no wildcards) outside local
- **CORS** is locked to `localhost:3000` in dev, configurable per environment
- **PostgreSQL and Redis** are not exposed externally in staging/production
- **`NEXT_PUBLIC_*`** variables are exposed to the browser — never put secrets there
- **JWT authentication** with access + refresh tokens, rate-limited login
- **Sentry** integration is pre-configured (set `SENTRY_DSN` to enable)
- **All state changes are audit-logged** (who, what, when, IP address)
- **Tenant isolation** — each company's data is strictly scoped

---

## Staging / Production Deployment

1. Set `DJANGO_SETTINGS_MODULE=config.settings.staging` (or `production`)
2. Use managed PostgreSQL and Redis (or dedicated containers)
3. Set real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, CORS origins
4. Enable HTTPS (staging/production settings expect SSL)
5. Set `SENTRY_DSN` for error monitoring
6. Run `docker compose exec backend python manage.py collectstatic --noinput`
7. Gunicorn is used automatically when `DJANGO_DEBUG != True`

---

## License

Proprietary — All rights reserved.
