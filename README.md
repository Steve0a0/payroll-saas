# Payroll SaaS Platform

- [Backend README](backend/README.md)
- [Frontend README](frontend/README.md)

---

## Manual Testing Guide — Step by Step

This guide walks you through **every feature** of the system, hands-on. Follow it in order — each step builds on the previous one.

---

### Step 0: Set Up the Environment

Before testing anything, get the system running from scratch.

1. Open a terminal and clone the repo:
   ```bash
   git clone https://github.com/Steve0a0/payroll-saas.git
   cd payroll-saas
   ```

2. Create the environment file:
   ```bash
   # Linux / macOS
   cp .env.example .env

   # Windows PowerShell
   Copy-Item .env.example .env
   ```

3. Start all services:
   ```bash
   docker compose up --build -d
   ```
   Wait until all containers are healthy (~3–5 minutes on first run).

4. Seed all demo data:
   ```bash
   docker compose exec backend python manage.py seed_all
   ```
   This creates: roles, a demo company ("Northwind Technologies"), a platform admin, 5 employees, salary components, salary structures, a payroll calendar with 12 pay periods, and sample claims.

5. Verify services are running:

   | URL | Expected |
   |---|---|
   | http://localhost:3000 | Next.js login page loads |
   | http://localhost:8000/api/docs/ | Swagger UI loads |
   | http://localhost:8000/health/ | `{"status": "healthy"}` |
   | http://localhost:8000/admin/ | Django admin login page |

---

### Step 1: Platform Admin Login

**Goal:** Log in as the platform super admin and see the platform dashboard.

1. Open **http://localhost:3000/login** in your browser
2. Enter these credentials:
   - **Email:** `admin@demo.com`
   - **Password:** `admin123!`
3. Click **Login**
4. **Expected:** You land on the **Dashboard** page
5. **Verify:** The dashboard shows platform-level stats — "Companies" count, "Total Users" count
6. **Verify:** The sidebar shows a **PLATFORM** section with "Companies" underneath

---

### Step 2: View & Manage Companies (Platform Admin)

**Goal:** See the seeded company and create a new one.

#### 2.1 View existing company

1. Click **Companies** in the sidebar (under PLATFORM)
2. **Verify:** "Northwind Technologies Pvt. Ltd." appears in the table
3. **Verify:** Its status shows **ACTIVE**
4. **Verify:** The subdomain shows `northwind`

#### 2.2 Create a new company

1. Click the **"Create Company"** button
2. Fill in the form:
   - **Company Name:** `CloudNest Solutions Pvt. Ltd.`
   - **Subdomain:** `cloudnest` (or leave it to auto-generate)
   - **Admin Email:** `priya@cloudnest.io`
3. Click **Create**
4. **Verify:** The company appears in the table with status **DRAFT**
5. **Verify:** An invitation URL is displayed in a banner at the top — **copy this URL**, you need it in the next step

#### 2.3 Test company lifecycle actions

1. Find "CloudNest Solutions" in the table
2. Click the action menu (⋮ or dropdown)
3. Try **Suspend** — verify the status changes to SUSPENDED
4. Try **Reactivate** — verify it goes back to ACTIVE (or DRAFT)
5. **Do NOT Disable** — that's permanent and irreversible

---

### Step 3: Accept Invitation & Company Admin Onboarding

**Goal:** Accept the invitation from Step 2 and onboard as a company admin.

1. Open a **new incognito/private browser window** (so you're not logged in as sysadmin)
2. Paste the invitation URL from Step 2.2 (format: `http://localhost:3000/invitations/accept?token=<token>`)
3. **Verify:** The page shows the invitee email (`priya@cloudnest.io`), company name, and role
4. Fill in:
   - **First Name:** `Priya`
   - **Last Name:** `Nair`
   - **Password:** `SecurePass123!`
   - **Confirm Password:** `SecurePass123!`
5. Click **Accept & Create Account**
6. **Verify:** You are automatically logged in
7. **Verify:** You see the company dashboard (not the platform dashboard)
8. **Verify:** Go back to the **other browser** (sysadmin) → Companies page → CloudNest's status is now **ACTIVE** (auto-activated when first admin accepts)

---

### Step 4: Invite More Users & Test Roles

**Goal:** Invite users with different roles and verify their access levels.

#### 4.1 Invite a user

1. Login as company admin (use the Northwind company admin or the CloudNest admin from Step 3)
   - If using Northwind: `companyadmin@northwind.com` / `AdminPass123!`
2. Go to **Users** page (sidebar under MANAGEMENT)
3. Click **"Invite User"**
4. Enter:
   - **Email:** `viewer@test.com`
   - **Role:** `Viewer`
5. Click **Send Invitation**
6. **Verify:** The invitation appears in the list with status PENDING

#### 4.2 Accept as Viewer

1. Go to **Invitations** page (sidebar under MANAGEMENT)
2. Find the invitation for `viewer@test.com`
3. Copy the invitation URL
4. Open incognito, paste the URL, accept the invitation with name + password
5. **Verify:** Logged in as a Viewer

#### 4.3 Verify Viewer restrictions

1. As the Viewer, go to **Employees** page
2. **Verify:** You can **see** the employee list
3. **Verify:** There is **no** "Add Employee" button (read-only)
4. Go to **Compensation → Components**
5. **Verify:** You can see components but **cannot** create/edit/delete them
6. Logout

---

### Step 5: Company Settings Configuration

**Goal:** Configure company profile and payroll settings.

1. Login as company admin (`companyadmin@northwind.com` / `AdminPass123!`)
2. Go to **Settings** (sidebar under MANAGEMENT)

#### 5.1 Company Profile tab

1. **Verify:** Company name, legal name, contact info are shown
2. Edit the **Display Name** to something like `Northwind Tech`
3. Set **Timezone** to `Asia/Kolkata`
4. Set **Currency** to `INR`
5. Click **Save Profile**
6. **Verify:** Success toast appears
7. Refresh the page — verify changes persisted

#### 5.2 Payroll Settings tab

1. Click the **Payroll Settings** tab
2. Set:
   - **Payroll Frequency:** `Monthly`
   - **Pay Day:** `25`
   - **Overtime Multiplier:** `1.5`
   - **Work Hours Per Day:** `8`
   - **Work Days Per Week:** `5`
3. Click **Save Settings**
4. **Verify:** Success toast appears
5. Refresh — verify values persisted

---

### Step 6: Organization Structure (Departments, Designations, Grades, Locations)

**Goal:** Verify the seeded org structure and add new entries.

> The seed command already created departments, designations, grades, and locations. These are managed via the API or Django Admin.

#### 6.1 Via Django Admin (easiest)

1. Open **http://localhost:8000/admin/** in a new tab
2. Login with `sysadmin@payrollsaas.io` / `AdminPass123!`
3. Click **Departments** — verify 5 departments exist (Engineering, HR, Finance, etc.)
4. Click **Designations** — verify 6 designations exist (Software Engineer, Sr. Engineer, etc.)
5. Click **Grades** — verify 5 grades exist
6. Click **Locations** — verify 2 locations exist
7. Try adding a new department:
   - Click **Add Department**
   - Name: `Marketing`, Code: `MKT`
   - Select the Northwind company
   - Click Save
8. **Verify:** Marketing department now appears in the list

#### 6.2 Via API (Swagger)

1. Open **http://localhost:8000/api/docs/**
2. Click **Authorize** at the top
3. Get a token first — expand `POST /api/v1/auth/login/`, click Try it Out, enter:
   ```json
   {"email": "companyadmin@northwind.com", "password": "AdminPass123!"}
   ```
4. Copy the `access` token from the response
5. Click **Authorize** again → paste `Bearer <your-token>` → click Authorize
6. Expand `GET /api/v1/employees/departments/` → Try it Out → Execute
7. **Verify:** All departments are returned (including "Marketing" if you added it)
8. Expand `POST /api/v1/employees/departments/` → Try it Out → enter:
   ```json
   {"name": "Sales", "code": "SALES"}
   ```
9. Execute — **Verify:** 201 Created response with the new department

---

### Step 7: Employee Management

**Goal:** View seeded employees, add a new one, edit details, and test status changes.

#### 7.1 View employee list

1. Go to **http://localhost:3000/dashboard/employees** (login as company admin)
2. **Verify:** 5 seeded employees appear in the table
3. **Verify:** Each row shows: Employee ID, Name, Department, Designation, Status
4. **Verify:** Status badges are coloured (green = active, gray = draft, etc.)

#### 7.2 Add a new employee

1. Click **"Add Employee"** button
2. Fill in **Personal Info**:
   - **Employee ID:** `EMP006`
   - **First Name:** `Vikram`
   - **Last Name:** `Mehta`
   - **Work Email:** `vikram.mehta@northwind.com`
   - **Phone:** `+91-9876543210`
   - **Date of Birth:** `1992-05-15`
   - **Gender:** `Male`
3. Fill in **Employment Details**:
   - **Department:** select `Engineering`
   - **Designation:** select `Software Engineer`
   - **Grade:** select any grade
   - **Location:** select any location
   - **Employment Type:** `Full Time`
   - **Date of Joining:** `2025-04-01`
   - **Status:** `Draft`
4. Click **Create Employee**
5. **Verify:** Success toast, redirected to employee list
6. **Verify:** Vikram Mehta appears in the list with status **DRAFT**

#### 7.3 View employee details

1. Click on **Vikram Mehta** in the list
2. You land on the **Employee Detail** page with **5 tabs**:
   - **Profile** — personal info (name, email, phone, DOB)
   - **Employment** — department, designation, employment type, joining date
   - **Statutory** — PAN, Aadhaar, UAN, PF Number (empty for now)
   - **Bank Details** — bank accounts (empty for now)
   - **Salary** — salary assignment history (empty for now)
3. **Verify:** Click through each tab — all should load without errors

#### 7.4 Edit employee

1. On the **Profile** tab, click **Edit** (if available) or update a field
2. Change the phone number to `+91-1111111111`
3. Save
4. **Verify:** Change persisted — refresh and check

#### 7.5 Test status changes

1. On Vikram's detail page, find the status change option
2. Change status from `Draft` → `Active`
3. **Verify:** Status badge changes to green **ACTIVE**
4. Try changing to `On Notice` or `Suspended`
5. **Verify:** Status transitions follow the allowed flow (you can't go from Draft directly to Terminated)

#### 7.6 Add bank details (via API)

1. Open **http://localhost:8000/api/docs/**
2. Find Vikram's UUID from the employee list API (`GET /api/v1/employees/employees/`)
3. Call `POST /api/v1/employees/employees/<vikram-uuid>/bank-details/` with:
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
4. **Verify:** 201 Created
5. Go back to Vikram's detail page → **Bank Details** tab → verify it shows HDFC Bank

#### 7.7 Add statutory details (via API)

1. Call `PUT /api/v1/employees/employees/<vikram-uuid>/statutory/` with:
   ```json
   {
     "pan": "ABCDE1234F",
     "aadhaar": "123456789012",
     "uan": "100123456789",
     "pf_number": "MH/BOM/12345/123"
   }
   ```
2. **Verify:** 200 OK
3. Go to Vikram's **Statutory** tab — verify PAN shows masked as `XXXXX1234F` (write-only security)

---

### Step 8: Compensation — Salary Components

**Goal:** View seeded salary components and create a custom one.

#### 8.1 View seeded components

1. Go to **Dashboard → Compensation** (sidebar under PAYROLL → Compensation → Components)
2. **Verify:** 14 seeded components are listed:

   | Code | Name | Type |
   |---|---|---|
   | `BASIC` | Basic Salary | Earning |
   | `HRA` | House Rent Allowance | Earning |
   | `DA` | Dearness Allowance | Earning |
   | `CONV` | Conveyance Allowance | Earning |
   | `MED` | Medical Allowance | Earning |
   | `SA` | Special Allowance | Earning |
   | `LTA` | Leave Travel Allowance | Earning |
   | `BONUS` | Performance Bonus | Earning |
   | `PF_EMP` | Employee PF | Deduction |
   | `ESI_EMP` | Employee ESI | Deduction |
   | `PT` | Professional Tax | Deduction |
   | `TDS` | Tax Deducted at Source | Deduction |
   | `PF_ER` | Employer PF | Employer Contribution |
   | `ESI_ER` | Employer ESI | Employer Contribution |

3. **Verify:** Each component shows its type, category, taxability, and flags

#### 8.2 Create a custom component

1. Click **"New Component"**
2. Fill in:
   - **Name:** `Meal Allowance`
   - **Code:** `MEAL` (auto-uppercased)
   - **Type:** `Earning`
   - **Category:** `other`
   - **Taxability:** `Fully Taxable`
   - **Flags:** Check "Part of Gross" and "Proratable"
3. Click **Create**
4. **Verify:** "Meal Allowance" now appears in the component list
5. Try editing it — change taxability to "Exempt" → save → verify it updated

---

### Step 9: Compensation — Salary Structures

**Goal:** View seeded structures, create a new one, and add component lines.

#### 9.1 View seeded structures

1. Go to **Dashboard → Compensation → Structures**
2. **Verify:** 2 seeded structures exist (created by `seed_demo_compensation`)
3. Click on one to see its component lines (the breakdown formula)

#### 9.2 Create a new structure

1. Click **"New Structure"**
2. Enter:
   - **Name:** `Junior Engineer Package`
   - **Code:** `JR_ENG` (auto-generated or manual)
3. **Add component lines:**

   | Component | Calculation Type | Value | Meaning |
   |---|---|---|---|
   | Basic Salary | % of CTC | `40` | Basic = 40% of annual CTC |
   | HRA | % of Basic | `50` | HRA = 50% of Basic |
   | Conveyance | Flat Amount | `1600` | ₹1,600/month fixed |
   | Special Allowance | % of CTC | `10` | 10% of CTC |
   | Employee PF | % of Basic | `12` | PF deduction = 12% of Basic |
   | Employer PF | % of Basic | `12` | Company PF contribution |
   | Professional Tax | Flat Amount | `200` | ₹200/month |

4. Click **Create Structure**
5. **Verify:** Structure appears in the list
6. Click into it — verify all 7 lines are saved correctly

---

### Step 10: Compensation — Salary Preview Calculator

**Goal:** Preview how a salary structure breaks down for a given CTC.

1. Go to **Dashboard → Compensation → Preview**
2. Select **"Junior Engineer Package"** from the structure dropdown
3. Enter **Annual CTC:** `600000` (₹6 lakhs)
4. Click **Preview**
5. **Verify 4 summary cards:**
   - **Annual CTC:** ₹6,00,000
   - **Monthly Gross:** calculated correctly
   - **Monthly Deductions:** PF + PT totals
   - **Monthly Net:** Gross − Deductions
6. **Verify detail table** shows each component with:
   - Component name, type (earning/deduction), calculation method, monthly amount, annual amount
7. **Verify footer totals:** Total Earnings, Total Deductions, Employer Contributions
8. Try a different CTC (e.g., `1200000`) — verify all numbers recalculate correctly
9. Try a different structure — verify it shows that structure's components

> This is read-only — nothing is saved. Use it to verify structure math before assigning.

---

### Step 11: Assign Salary Structure to an Employee

**Goal:** Give an employee a salary and verify the assignment.

#### 11.1 Assign from the employee page

1. Go to **Employees** → click **Vikram Mehta** → click **Salary** tab
2. Click **"Assign Structure"**
3. Fill in:
   - **Salary Structure:** select `Junior Engineer Package`
   - **Annual CTC:** `600000`
   - **Effective From:** `2025-04-01`
   - **Effective To:** leave empty (ongoing)
   - **Reason:** `New hire`
4. Click **Assign Structure**
5. **Verify:** The assignment appears in the salary history table
6. **Verify:** It shows the structure name, CTC, effective dates, and status

#### 11.2 View the full salary breakdown

1. Call `GET /api/v1/employees/employees/<vikram-uuid>/salary-assignments/current/` in Swagger
2. **Verify:** Response includes the full component-by-component breakdown with monthly/annual amounts

#### 11.3 Test auto-close on reassignment

1. Assign a **new** structure to Vikram with a later effective date (e.g., `2025-10-01`, CTC `700000`)
2. **Verify:** The previous assignment's `effective_to` was automatically set to `2025-10-01`
3. **Verify:** The salary history now shows 2 entries — one closed, one open

---

### Step 12: Payroll Calendar

**Goal:** View the seeded payroll calendar and verify pay periods.

#### 12.1 View calendars

1. Go to **Dashboard → Payroll → Calendars**
2. **Verify:** One seeded calendar exists (e.g., "Monthly Payroll (India)")
3. **Verify:** It shows: name, code, country, period type (Monthly), pay day, cutoff day, active status

#### 12.2 Create a new calendar

1. Click **"New Calendar"** (or create button)
2. Fill in:
   - **Name:** `Weekly Payroll (Test)`
   - **Code:** `WEEK_TEST`
   - **Country Code:** `IN`
   - **Timezone:** `Asia/Kolkata`
   - **Period Type:** `Monthly`
   - **Pay Day:** `1`
   - **Cutoff Day:** `28`
   - **Is Active:** checked
   - **Is Default:** unchecked
3. Click **Create**
4. **Verify:** New calendar appears in the list

#### 12.3 Generate pay periods

1. On the calendar you just created, click **"Generate Periods"** (row action)
2. Select financial year `2025-2026` (April 2025 → March 2026)
3. Click **Generate**
4. **Verify:** Success message — 12 periods created

---

### Step 13: Pay Period Lifecycle (Lock / Unlock / Close)

**Goal:** Test the full pay period lifecycle — every status transition.

#### 13.1 View pay periods

1. Go to **Dashboard → Payroll → Pay Periods**
2. Filter by the seeded calendar
3. **Verify:** 12 monthly periods exist for FY 2025-2026
4. **Verify:** All show status **OPEN** 🟢

#### 13.2 Lock a period

1. Find **April 2025** (the first period)
2. Click the **"Lock"** button
3. **Verify:** Status changes to **LOCKED** 🟡
4. **Verify:** The available actions now show "Unlock" and "Close" (no more "Lock")

#### 13.3 Test that locked periods block salary changes

1. Go to any employee → **Salary** tab → try to **Assign Structure** with an effective date inside April 2025 (e.g., `2025-04-15`)
2. **Verify:** The system shows an **error** — salary assignments cannot be created for a locked pay period
3. This confirms the pay period lock gate is working

#### 13.4 Unlock the period

1. Go back to **Pay Periods** → find April 2025 (LOCKED)
2. Click **"Unlock"**
3. **Verify:** Status goes back to **OPEN** 🟢
4. Now retry the salary assignment from Step 13.3 — it should **succeed**

#### 13.5 Close a period (permanent)

1. **Lock** April 2025 again (Lock button)
2. Now click **"Close"**
3. **Verify:** Status changes to **CLOSED** 🔴
4. **Verify:** The period shows "Finalized" — no more action buttons
5. **Verify:** This is **irreversible** — there's no "Reopen" option

---

### Step 14: Claim Types Administration

**Goal:** Manage claim types that define what employees can claim.

#### 14.1 View seeded claim types

1. Go to **Dashboard → Claims → Claim Types** (sidebar under CLAIMS)
2. **Verify:** 6 seeded types exist:

   | Code | Name | Receipt Required | Taxability |
   |---|---|---|---|
   | `TRAVEL` | Travel & Conveyance | Yes | Non-Taxable |
   | `MEALS` | Meals & Entertainment | Yes | Taxable |
   | `FUEL` | Fuel & Mileage | Yes | Non-Taxable |
   | `MEDICAL` | Medical Expenses | Yes | Non-Taxable |
   | `PHONE` | Phone & Internet | No | Taxable |
   | `BOOKS` | Books & Learning | No | Partial |

3. **Verify:** Each type shows its taxability badge and whether receipts are required

#### 14.2 Create a new claim type

1. Click **"Add"** (or New Claim Type button)
2. Fill in:
   - **Code:** `OFFICE`
   - **Name:** `Office Supplies`
   - **Taxability:** `Taxable`
   - **Max Amount Per Claim:** `5000` (optional ceiling)
   - **Receipt Required:** check it
3. Click **Create**
4. **Verify:** "Office Supplies" appears in the list

#### 14.3 Edit a claim type

1. Click on "Office Supplies"
2. Change the max amount to `10000`
3. Save
4. **Verify:** Updated amount persisted

#### 14.4 Deactivate a claim type

1. Find "Books & Learning" in the list
2. Click **"Deactivate"**
3. **Verify:** It shows as inactive / disappears from the active list
4. **Verify:** Employees can no longer create new claims of this type

---

### Step 15: Claims — Full Lifecycle (Create → Submit → Approve → Reject → Cancel)

**Goal:** Walk through the entire claim lifecycle step by step.

#### 15.1 View existing claims

1. Go to **Dashboard → Claims → My Claims** (sidebar under CLAIMS)
2. **Verify:** 4 seeded sample claims exist in different statuses:
   - 1 × DRAFT (gray badge)
   - 1 × SUBMITTED (blue badge)
   - 1 × APPROVED (green badge)
   - 1 × REJECTED (red badge)

#### 15.2 Create a new draft claim

1. Click **"New Claim"**
2. Fill in:
   - **Claim Type:** select `Travel & Conveyance`
   - **Claim Date:** `2025-06-15`
   - **Title:** `Client visit to Pune`
   - **Description:** `Round trip cab fare for client meeting`
   - **Claimed Amount:** `8000`
3. Click **Create**
4. **Verify:** New claim appears in the list with status **DRAFT** ✏️
5. **Verify:** The claim row shows: title, type, amount, date, status badge

#### 15.3 Verify draft controls

1. Click on the new draft claim
2. **Verify** you see these action buttons:
   - **Edit** — update title/amount/description
   - **Upload** — attach receipt files
   - **Submit** — send for approval
   - **Cancel** — discard the claim
3. Try **Edit** — change the amount to `8500` → save → verify it updated

#### 15.4 Submit the claim

1. Click **"Submit"** on the draft claim
2. **Verify:** Status changes to **SUBMITTED** 📤
3. **Verify:** You can no longer edit the claim
4. **Verify:** You can still **Cancel** it (employees can cancel submitted claims)

#### 15.5 Approve a claim (as approver)

1. As company admin, you have approver rights
2. Find a **SUBMITTED** claim (either the one you just submitted, or the seeded one)
3. Click the claim → click **"Approve"**
4. Enter:
   - **Approved Amount:** `8500` (can be equal to or less than claimed amount)
   - **Notes:** `Approved - valid business expense` (optional)
   - **Pay Period:** optionally select a pay period
5. Click **Confirm Approve**
6. **Verify:** Status changes to **APPROVED** ✅
7. **Verify:** The approved amount is shown (may differ from claimed amount)

#### 15.6 Reject a claim

1. Find another **SUBMITTED** claim (you may need to create + submit a new one)
2. Click it → click **"Reject"**
3. Enter:
   - **Reason:** `Missing receipts — please resubmit with proof`
4. Click **Confirm Reject**
5. **Verify:** Status changes to **REJECTED** ❌
6. **Verify:** The rejection reason is visible

#### 15.7 Cancel a claim

1. Create another draft claim → submit it
2. Before it's approved/rejected, click **"Cancel"**
3. **Verify:** Status changes to **CANCELLED** 🚫
4. **Verify:** No further actions available — it's a terminal state

#### 15.8 Test status filters

1. Go to the claims list page
2. Use the **status dropdown filter**:
   - Select **Draft** → verify only draft claims appear
   - Select **Approved** → verify only approved claims appear
   - Select **All** → verify all claims appear
3. **Verify:** Counts match your actions above

---

### Step 16: Claims via API (Advanced)

**Goal:** Test the full claims API using curl or Swagger.

```bash
# 1. Get a JWT token
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "companyadmin@northwind.com", "password": "AdminPass123!"}'
# Copy the "access" token from the response

# 2. List claim types
curl http://localhost:8000/api/v1/claim-types/ \
  -H "Authorization: Bearer <token>"
# Verify: Returns 6+ claim types

# 3. Create a draft claim (replace <claim_type_id> with a real UUID from step 2)
curl -X POST http://localhost:8000/api/v1/claims/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "claim_type": "<claim_type_id>",
    "claim_date": "2025-06-20",
    "title": "API test claim",
    "claimed_amount": "2500.00"
  }'
# Verify: 201 Created, status = "draft"
# Copy the claim "id" from the response

# 4. Submit the claim
curl -X POST http://localhost:8000/api/v1/claims/<claim_id>/submit/ \
  -H "Authorization: Bearer <token>"
# Verify: status changed to "submitted"

# 5. Approve the claim
curl -X POST http://localhost:8000/api/v1/claims/<claim_id>/approve/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"approved_amount": "2500.00", "notes": "Looks good"}'
# Verify: status changed to "approved"

# 6. Upload an attachment to a draft claim (create a new one first)
curl -X POST http://localhost:8000/api/v1/claims/<draft_claim_id>/attachments/ \
  -H "Authorization: Bearer <token>" \
  -F "file=@receipt.pdf" \
  -F "description=Cab receipt"
# Verify: 201 Created with attachment details
```

---

### Step 17: Access Control — Verify Role-Based Permissions

**Goal:** Confirm that different roles see different things and have different permissions.

#### 17.1 Test as Company Admin

1. Login as `companyadmin@northwind.com`
2. **Verify you CAN:**
   - See all employees
   - Add/edit/delete employees
   - Create salary components and structures
   - Assign salaries
   - Lock/unlock/close pay periods
   - Manage claim types (create, edit, deactivate)
   - Approve/reject claims
   - Invite users

#### 17.2 Test as Viewer

1. Login as the Viewer you created in Step 4 (or create one now)
2. **Verify you CAN:**
   - See employee list
   - See compensation components and structures
   - See payroll calendars and periods
3. **Verify you CANNOT:**
   - Add or edit employees (no buttons visible)
   - Create or modify salary components/structures
   - Lock/unlock/close pay periods
   - Approve or reject claims
   - Invite users

#### 17.3 Test across companies (tenant isolation)

1. Login as the CloudNest admin (`priya@cloudnest.io` from Step 3)
2. Go to **Employees** page
3. **Verify:** The list is **empty** — CloudNest has no employees
4. **Verify:** You do NOT see Northwind's employees, departments, or compensation data
5. This confirms **multi-tenant data isolation** is working

---

### Step 18: Django Admin (Power User Interface)

**Goal:** Verify the Django Admin gives full access to all models.

1. Open **http://localhost:8000/admin/**
2. Login with `sysadmin@payrollsaas.io` / `AdminPass123!`
3. Walk through each section:

   | Section | What to verify |
   |---|---|
   | **Users** | All users visible, filter by scope/company works |
   | **Companies** | Company + inline settings visible |
   | **Roles** | 4 platform + 5 company roles exist |
   | **Invitations** | All invitations with status and token hash |
   | **Departments** | All departments with company filter |
   | **Employees** | Click one — verify inline statutory, bank, document sections |
   | **Salary Components** | 14+ components with all flags |
   | **Salary Structures** | Structures with inline component lines |
   | **Salary Assignments** | Assignments with effective dates |
   | **Payroll Calendars** | Calendar with inline pay periods |
   | **Claim Types** | All types with taxability and ceilings |
   | **Claims** | All claims with inline attachments + action logs |
   | **Audit Logs** | Browse entries — verify they exist for your test actions |

4. In **Audit Logs**, search for recent entries
5. **Verify** each log shows: actor (who), action (what), target (which record), timestamp, IP address

---

### Step 19: Audit Trail Verification

**Goal:** Confirm that all actions you performed above were logged.

1. In Django Admin → **Audit Logs**
2. Look for entries from your testing session. You should find logs for:
   - Login events
   - Company creation (Step 2)
   - Invitation acceptance (Step 3)
   - Employee creation (Step 7)
   - Salary assignment (Step 11)
   - Pay period lock/unlock/close (Step 13)
   - Claim creation, submission, approval, rejection (Step 15)
3. **Verify** each entry has: actor email, action type, target object, timestamp, IP address

---

### Step 20: Health Checks & System Status

**Goal:** Verify all health check endpoints work and degrade gracefully.

#### 20.1 Happy path

1. Open **http://localhost:8000/health/** → should show `{"status": "healthy"}`
2. Open **http://localhost:8000/health/live/** → liveness probe
3. Open **http://localhost:8000/health/ready/** → readiness probe (checks DB + Redis + Celery)
4. Open **http://localhost:3000/status** → should show all green dots for every service

#### 20.2 Test degraded state

1. Stop Redis:
   ```bash
   docker compose stop redis
   ```
2. Check **http://localhost:8000/health/** again
3. **Verify:** Status shows degraded or unhealthy (Redis is down)
4. Check **http://localhost:3000/status** → Redis dot should be red/orange
5. Restart Redis:
   ```bash
   docker compose start redis
   ```
6. Check health again — should be back to healthy

---

### Step 21: Automated Tests

**Goal:** Run the full test suite and verify everything passes.

```bash
# Run all backend tests
docker compose exec backend pytest -v
```

**Verify:**
- All tests pass (0 failures)
- Test count should be 135+ tests across:
  - `apps/access/tests/` — roles, permissions, invitations
  - `apps/employees/tests/` — employee CRUD, validators, services
  - `apps/compensation/tests/` — components, structures, assignments
  - `apps/payroll/tests/` — calendars, periods, status gates
  - `apps/claims/tests/` — models, submission, approval, payroll mapping, permissions, tenant isolation

```bash
# Run frontend lint (no runtime errors)
docker compose exec frontend npm run lint

# Run frontend build (type-check + compile)
docker compose exec frontend npm run build
```

**Verify:** Both complete with 0 errors.

---

### Quick Reference — Test Accounts

| Email | Password | Role | Scope |
|---|---|---|---|
| `sysadmin@payrollsaas.io` | `AdminPass123!` | Platform Super Admin | Platform |
| `companyadmin@northwind.com` | `AdminPass123!` | Company Admin | Northwind |
| `priya@cloudnest.io` | `SecurePass123!` | Company Admin | CloudNest (if you created it) |
| `viewer@test.com` | *(your password)* | Viewer | Northwind (if you created it) |
