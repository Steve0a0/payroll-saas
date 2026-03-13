# Payroll SaaS — Frontend

Next.js 15 single-page application for the Payroll SaaS platform. Built with **React 19**, **TypeScript**, **Tailwind CSS**, and **shadcn/ui**.

> See the [root README](../README.md) for architecture overview and full system guide.
> See the [backend README](../backend/README.md) for API endpoints and seed commands.

---

## Table of Contents

- [Getting Started](#getting-started)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Pages & Routes](#pages--routes)
- [Components](#components)
- [API Client](#api-client)
- [TypeScript Types](#typescript-types)
- [Authentication](#authentication)
- [Environment Configuration](#environment-configuration)
- [Running Lint & Build](#running-lint--build)
- [Developer Commands](#developer-commands)

---

## Getting Started

From a **fresh git clone**, run these commands to get the frontend running:

```bash
# 1. Clone the repo
git clone https://github.com/Steve0a0/payroll-saas.git
cd payroll-saas

# 2. Copy the environment file (defaults work out of the box)
cp .env.example .env          # Linux / macOS
Copy-Item .env.example .env   # Windows PowerShell

# 3. Start all services (frontend + backend + DB + Redis)
docker compose up --build -d
```

The frontend is now running at **http://localhost:3000**.

| URL | What it is |
|---|---|
| http://localhost:3000 | App (login page) |
| http://localhost:3000/status | System health status |

> The backend must be running for the frontend to work. `docker compose up` starts both.
> Docker handles Node.js and all npm dependencies — no local installs needed.

---

## Tech Stack

| Component | Technology |
|---|---|
| Framework | Next.js 15 (App Router) |
| UI Library | React 19 |
| Language | TypeScript |
| Styling | Tailwind CSS |
| Component Library | shadcn/ui |
| Icons | Lucide React |
| Notifications | Sonner (toast) |
| HTTP Client | Fetch API (custom wrapper) |
| Auth | JWT (access + refresh tokens, stored in localStorage) |

---

## Project Structure

```
frontend/
├── Dockerfile
├── package.json
├── next.config.ts
├── tsconfig.json
├── eslint.config.mjs
├── postcss.config.mjs
├── components.json              # shadcn/ui config
├── public/
└── src/
    ├── app/                     # Next.js App Router
    │   ├── layout.tsx           # Root layout (AuthProvider, Sonner)
    │   ├── page.tsx             # Landing / redirect
    │   ├── globals.css          # Tailwind + global styles
    │   ├── error.tsx            # Global error boundary
    │   ├── not-found.tsx        # 404 page
    │   ├── login/               # Login page
    │   ├── status/              # System health status page
    │   ├── invitations/         # Invitation acceptance page
    │   └── dashboard/           # Protected dashboard (see routes below)
    │       ├── layout.tsx       # AppShell (sidebar + topbar)
    │       ├── page.tsx         # Dashboard home
    │       └── ...              # Sub-routes
    ├── components/
    │   ├── AppShell.tsx         # Main navigation shell (sidebar, topbar)
    │   ├── ProtectedRoute.tsx   # Auth guard wrapper
    │   ├── CreateCompanyDialog.tsx
    │   ├── InviteUrlBanner.tsx
    │   ├── dashboard-spinner.tsx # Shared loading spinner
    │   └── ui/                  # shadcn/ui primitives
    │       ├── alert.tsx
    │       ├── badge.tsx
    │       ├── button.tsx
    │       ├── card.tsx
    │       ├── dialog.tsx
    │       ├── dropdown-menu.tsx
    │       ├── input.tsx
    │       ├── label.tsx
    │       ├── select.tsx
    │       ├── separator.tsx
    │       ├── skeleton.tsx
    │       ├── sonner.tsx
    │       ├── table.tsx
    │       ├── tabs.tsx
    │       └── textarea.tsx
    └── lib/
        ├── utils.ts             # cn() helper (Tailwind merge)
        ├── api/                 # API client modules
        │   ├── client.ts        # Base fetch wrapper (auth headers, refresh)
        │   ├── employees.ts     # Employee, department, designation APIs
        │   ├── compensation.ts  # Components, structures, assignments APIs
        │   ├── payroll.ts       # Calendars, periods, variable inputs APIs
        │   └── claims.ts        # Claim types, claims, attachments APIs
        ├── auth/
        │   ├── context.tsx      # AuthContext (login, logout, user state)
        │   └── tokens.ts        # JWT token storage & helpers
        ├── config/
        │   └── env.ts           # Environment variable access
        ├── types/
        │   └── index.ts         # All TypeScript interfaces
        └── utils/               # Additional utilities
```

---

## Pages & Routes

### Public routes

| Route | Page | Description |
|---|---|---|
| `/` | Landing | Redirects to login or dashboard |
| `/login` | Login | Email + password authentication |
| `/status` | System Status | Health checks for all services |
| `/invitations/accept` | Accept Invite | Token-based invitation acceptance |

### Dashboard routes (protected)

| Route | Page | Sidebar Section |
|---|---|---|
| `/dashboard` | Dashboard Home | — |
| `/dashboard/employees` | Employee List | PAYROLL |
| `/dashboard/employees/[id]` | Employee Detail (5 tabs) | PAYROLL |
| `/dashboard/compensation` | Salary Components | PAYROLL |
| `/dashboard/compensation/structures` | Salary Structures | PAYROLL |
| `/dashboard/compensation/preview` | Salary Preview Calculator | PAYROLL |
| `/dashboard/payroll` | Payroll Overview | PAYROLL |
| `/dashboard/payroll/calendars` | Payroll Calendars | PAYROLL |
| `/dashboard/payroll/periods` | Pay Periods | PAYROLL |
| `/dashboard/payroll/variable-inputs` | Variable Inputs | PAYROLL |
| `/dashboard/payroll/attendance` | Attendance Management | PAYROLL |
| `/dashboard/payroll/imports` | Import Wizard | PAYROLL |
| `/dashboard/claims` | My Claims / Claims Management | CLAIMS |
| `/dashboard/claim-types` | Claim Types Admin | CLAIMS |
| `/dashboard/users` | User Management | MANAGEMENT |
| `/dashboard/invitations` | Invitations | MANAGEMENT |
| `/dashboard/settings` | Company Settings | MANAGEMENT |
| `/dashboard/platform/companies` | Platform Companies | PLATFORM (admin only) |

Each dashboard route has a `loading.tsx` that shows a spinner during page transitions.

---

## Components

### Application Shell (`AppShell.tsx`)

The main layout component wrapping all dashboard pages. Provides:
- **Sidebar** — collapsible navigation grouped by section (Payroll, Claims, Management, Platform)
- **Top bar** — user info, company name, logout
- **Responsive** — sidebar collapses on mobile

### UI Components (shadcn/ui)

Pre-built, accessible components from [shadcn/ui](https://ui.shadcn.com/):

| Component | Usage |
|---|---|
| `Button` | Actions, form submissions |
| `Card` | Content containers, stat cards |
| `Dialog` | Modal forms (create company, invite user) |
| `Table` | Data tables (employees, claims, etc.) |
| `Tabs` | Employee detail tabs, settings tabs |
| `Badge` | Status indicators (ACTIVE, DRAFT, etc.) |
| `Select` | Dropdowns (department, status filters) |
| `Input` / `Textarea` / `Label` | Form fields |
| `Alert` | Info/warning/error messages |
| `Skeleton` | Loading placeholders |
| `Sonner` | Toast notifications |
| `DropdownMenu` | Action menus |
| `Separator` | Visual dividers |

### Adding new shadcn/ui components

```bash
docker compose exec frontend npx shadcn@latest add <component-name>
```

---

## API Client

All backend communication goes through typed API client modules in `src/lib/api/`.

### Base client (`client.ts`)

- Wraps `fetch()` with automatic JWT `Authorization` header
- Auto-refreshes expired access tokens using the refresh token
- Redirects to login on 401 (after refresh failure)
- Returns typed JSON responses

### Module clients

| File | Covers |
|---|---|
| `employees.ts` | Employees, departments, designations, grades, locations, bank details, statutory, documents |
| `compensation.ts` | Salary components, structures, structure lines, assignments, preview |
| `payroll.ts` | Calendars, pay periods, variable inputs, attendance |
| `claims.ts` | Claim types, claims (CRUD + lifecycle), attachments |

### Usage pattern

```typescript
import { employeesApi } from "@/lib/api/employees";

// List
const employees = await employeesApi.list();

// Create
const newEmployee = await employeesApi.create({ ... });

// Update
await employeesApi.update(id, { ... });

// Delete
await employeesApi.delete(id);
```

---

## TypeScript Types

All interfaces are centralized in `src/lib/types/index.ts`:

| Category | Key Types |
|---|---|
| **Auth** | `User`, `LoginResponse` |
| **Company** | `Company`, `CompanySettings` |
| **Employees** | `Employee`, `Department`, `Designation`, `Grade`, `Location`, `BankDetail`, `StatutoryDetail` |
| **Compensation** | `SalaryComponent`, `SalaryStructure`, `StructureLine`, `SalaryAssignment`, `SalaryBreakdown` |
| **Payroll** | `PayrollCalendar`, `PayPeriod`, `VariableInput`, `AttendanceRecord` |
| **Claims** | `ClaimType`, `ClaimListItem`, `ClaimDetail`, `ClaimAttachment`, `ClaimActionLogItem` |
| **Access** | `Role`, `Permission`, `Invitation` |

---

## Authentication

Authentication uses JWT tokens managed by `AuthContext`:

1. **Login** — `POST /api/v1/auth/login/` returns `access` + `refresh` tokens
2. **Storage** — tokens stored in `localStorage` via `tokens.ts`
3. **API calls** — `client.ts` auto-attaches `Authorization: Bearer <access>` header
4. **Refresh** — when access token expires (~5 min), client auto-calls `/api/v1/auth/refresh/`
5. **Logout** — clears tokens and redirects to `/login`
6. **Route protection** — `ProtectedRoute` component checks auth state, redirects if unauthenticated

---

## Environment Configuration

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Backend API URL |
| `NEXT_PUBLIC_APP_ENV` | `local` | Environment label shown in UI |

These are set in the root `.env` file and exposed to the browser (the `NEXT_PUBLIC_` prefix makes them client-accessible).

> **Never put secrets in `NEXT_PUBLIC_*` variables** — they are embedded in the client bundle.

Access in code via `src/lib/config/env.ts`:

```typescript
import { env } from "@/lib/config/env";

const apiUrl = env.NEXT_PUBLIC_API_BASE_URL;
```

---

## Running Lint & Build

```bash
# ESLint
docker compose exec frontend npm run lint

# Production build (type-checks + compiles)
docker compose exec frontend npm run build

# Dev server is started automatically by Docker Compose
# Hot-reload is enabled — save a file and the browser updates
```

### Using Make

```bash
make frontend-lint    # Run ESLint
make frontend-build   # Production build
```

---

## Developer Commands

| Command | Description |
|---|---|
| `make frontend-lint` | Run ESLint |
| `make frontend-build` | Production build |
| `docker compose logs -f frontend` | Follow frontend logs |
| `docker compose restart frontend` | Restart frontend container |
| `docker compose exec frontend sh` | Shell inside frontend container |
| `docker compose exec frontend npx shadcn@latest add <name>` | Add a shadcn/ui component |

### Hot-reload

The Docker Compose dev override mounts `frontend/src/` as a volume, so file changes are picked up instantly by Next.js. On Windows, if file watching breaks, the compose config sets `WATCHPACK_POLLING=true` as a fallback.
