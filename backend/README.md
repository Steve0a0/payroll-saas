# Payroll SaaS — Backend

Django 5.1 REST API powering the Payroll SaaS platform. Built with **Django REST Framework 3.15**, **PostgreSQL 16**, **Redis 7**, and **Celery 5.4**.

> See the [root README](../README.md) for architecture overview and full system guide.

---

## Table of Contents

- [Getting Started](#getting-started)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [API Endpoints](#api-endpoints)
- [API Authentication](#api-authentication)
- [Seed Commands Reference](#seed-commands-reference)
- [Environment Configuration](#environment-configuration)
- [Running Tests](#running-tests)
- [Developer Commands](#developer-commands)

---

## Getting Started

From a **fresh git clone**, run these commands to get the backend running:

```bash
# 1. Clone the repo
git clone https://github.com/Steve0a0/payroll-saas.git
cd payroll-saas

# 2. Copy the environment file (defaults work out of the box)
cp .env.example .env          # Linux / macOS
Copy-Item .env.example .env   # Windows PowerShell

# 3. Start all services (backend + DB + Redis + Celery)
docker compose up --build -d

# 4. Seed roles and create a demo admin
docker compose exec backend python manage.py seed_all
```

The backend API is now running at **http://localhost:8000**.

| URL | What it is |
|---|---|
| http://localhost:8000/api/docs/ | Swagger UI |
| http://localhost:8000/admin/ | Django Admin |
| http://localhost:8000/health/ | Health check |

**Default login:** `sysadmin@payrollsaas.io` / `AdminPass123!`

> Docker handles Python, PostgreSQL, Redis, and Celery — no local installs needed.

---

## Tech Stack

| Component | Technology |
|---|---|
| Framework | Django 5.1.5 |
| REST API | Django REST Framework 3.15.2 |
| Auth | SimpleJWT 5.4.0 (access + refresh tokens) |
| Database | PostgreSQL 16 (Alpine) |
| Cache / Broker | Redis 7 (Alpine) |
| Async Tasks | Celery 5.4.0 (Redis broker) |
| Scheduler | Celery Beat |
| Testing | pytest + factory_boy |
| Linting | flake8, black, isort |

---

## Project Structure

```
backend/
├── manage.py
├── Dockerfile
├── conftest.py                  # Pytest configuration
├── pytest.ini
├── config/                      # Django project settings
│   ├── __init__.py
│   ├── celery.py                # Celery app config
│   ├── urls.py                  # Root URL routing
│   ├── wsgi.py / asgi.py
│   └── settings/
│       ├── base.py              # Shared settings (all envs)
│       ├── local.py             # Local dev (DEBUG=True)
│       ├── staging.py           # Staging (SSL, Sentry)
│       └── production.py        # Production (max security)
├── apps/
│   ├── common/                  # Health checks, audit log, base models
│   ├── accounts/                # User model, JWT auth, login/register
│   ├── access/                  # Roles, permissions, invitations
│   ├── companies/               # Multi-tenant company management
│   ├── employees/               # Employee CRUD, departments, org chart
│   ├── compensation/            # Salary structures, components, assignments
│   ├── claims/                  # Claims & reimbursements, attachments
│   └── payroll/                 # Calendars, pay periods, variable inputs
├── requirements/
│   ├── base.txt                 # Shared dependencies
│   ├── dev.txt                  # Dev tools (extends base)
│   └── prod.txt                 # Production extras (extends base)
├── scripts/
│   ├── entrypoint.sh            # Container entrypoint (migrate + serve)
│   ├── wait_for_postgres.sh
│   └── wait_for_redis.sh
├── templates/
├── static/
└── media/
```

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
| Claim Types | `/api/v1/claim-types/` | CRUD + deactivate |
| Claims | `/api/v1/claims/` | CRUD + lifecycle (submit/approve/reject/cancel) |
| Access / Roles | `/api/v1/access/` | Roles, invitations, user management |

> Full interactive documentation at **http://localhost:8000/api/docs/**

### Claims API (detailed)

```
GET    /api/v1/claim-types/                          # List all active types
POST   /api/v1/claim-types/                          # Create (admin only)
PATCH  /api/v1/claim-types/<id>/                     # Update
POST   /api/v1/claim-types/<id>/deactivate/          # Soft-delete

GET    /api/v1/claims/                                # List (employees see own, approvers see all)
POST   /api/v1/claims/                                # Create draft
PATCH  /api/v1/claims/<id>/                           # Update draft
POST   /api/v1/claims/<id>/submit/                    # Submit for approval
POST   /api/v1/claims/<id>/cancel/                    # Cancel
POST   /api/v1/claims/<id>/approve/                   # Approve (with amount + optional pay period)
POST   /api/v1/claims/<id>/reject/                    # Reject (with reason)
POST   /api/v1/claims/<id>/assign-pay-period/         # Assign pay period to approved claim
POST   /api/v1/claims/<id>/map-to-payroll/            # Create VariableInput from approved claim
POST   /api/v1/claims/<id>/mark-paid/                 # Mark as paid

GET    /api/v1/claims/<id>/attachments/               # List attachments
POST   /api/v1/claims/<id>/attachments/               # Upload (multipart)
DELETE /api/v1/claims/<id>/attachments/<att-id>/      # Delete (draft only)
GET    /api/v1/claims/<id>/attachments/<att-id>/download/  # Secure download
```

---

## API Authentication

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

## Seed Commands Reference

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
docker compose exec backend python manage.py seed_claims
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
| `seed_claims` | 6 claim types + 4 sample claims (draft, submitted, approved, rejected) |

**One-liner:**
```bash
docker compose exec backend python manage.py seed_all
```
Or: `make demo-data`

---

## Environment Configuration

### Settings files

| File | When used | DEBUG |
|---|---|---|
| `config/settings/local.py` | Local development | True |
| `config/settings/staging.py` | Staging server | False |
| `config/settings/production.py` | Production server | False |

Controlled by `DJANGO_SETTINGS_MODULE` in `.env`.

### Environment variables (backend)

| Variable | Default | Description |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.local` | Which settings file to use |
| `DJANGO_SECRET_KEY` | `django-insecure-dev-key...` | **Change in production** |
| `DJANGO_DEBUG` | `True` | Enable debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,...` | Allowed hostnames |
| `DATABASE_URL` | `postgres://...@postgres:5432/payroll_db` | DB connection string |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery message broker |
| `SENTRY_DSN` | *(empty)* | Error tracking (optional) |

> **Important:** `.env` is git-ignored. Only `.env.example` is committed.

---

## Running Tests

```bash
# All tests (pytest)
docker compose exec backend pytest

# With verbose output
docker compose exec backend pytest -v

# Specific app
docker compose exec backend pytest apps/payroll/tests/ -v
docker compose exec backend pytest apps/claims/tests/ -v
docker compose exec backend pytest apps/employees/tests/ -v

# With coverage
docker compose exec backend coverage run -m pytest
docker compose exec backend coverage report

# Django test runner alternative
docker compose exec backend python manage.py test --verbosity 2

# Specific app via Django
docker compose exec backend python manage.py test apps.payroll.tests --verbosity 2
```

### Using Make

```bash
make backend-test            # Run all tests (pytest)
make backend-test-coverage   # Tests + coverage report
```

---

## Developer Commands

### Using Make

| Command | Description |
|---|---|
| `make backend-shell` | Django shell (IPython) |
| `make backend-bash` | Bash inside backend container |
| `make backend-migrate` | Run DB migrations |
| `make backend-makemigrations` | Create migration files |
| `make backend-superuser` | Create admin user |
| `make backend-test` | Run all tests (pytest) |
| `make backend-test-coverage` | Tests + coverage report |
| `make backend-lint` | Run flake8, black, isort checks |
| `make backend-format` | Auto-format Python code |

### Raw Docker commands

```bash
# Run migrations
docker compose exec backend python manage.py migrate

# Create superuser
docker compose exec backend python manage.py createsuperuser

# Open Django shell
docker compose exec backend python manage.py shell

# Check migration status
docker compose exec backend python manage.py showmigrations

# Collect static files (staging/production)
docker compose exec backend python manage.py collectstatic --noinput

# View backend logs
docker compose logs -f backend

# View Celery worker logs
docker compose logs -f celery_worker
```

---

## Django Admin

Access at **http://localhost:8000/admin/** with your superuser credentials.

| Section | What you can do |
|---|---|
| **Users** | View/edit all users, filter by scope/status/company |
| **Companies** | View/edit company details + inline settings |
| **Roles & Permissions** | View seeded roles, see permission assignments |
| **Invitations** | View invitation status, token hashes, expiry dates |
| **Departments / Designations / Grades / Locations** | Full CRUD with company filters |
| **Employees** | Full detail view with inline statutory, bank, document sections |
| **Salary Components** | View/edit components with all flags |
| **Salary Structures** | View structures with inline component lines |
| **Salary Assignments** | View/edit assignments, see effective dates |
| **Payroll Calendars** | View calendars with inline pay periods |
| **Pay Periods** | View/edit period status, locked/closed timestamps |
| **Claim Types** | View/edit claim types, taxability, ceilings, payout component |
| **Claims** | View all claims with inline attachments + action logs |
| **Audit Logs** | Browse the immutable audit trail (who did what, when, from where) |
