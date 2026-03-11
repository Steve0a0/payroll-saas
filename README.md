# Payroll SaaS Platform

A secure, scalable, multi-tenant payroll management SaaS built with **Django 5.1**, **Next.js 15**, **PostgreSQL 16**, **Redis 7**, and **Celery 5**.

> **One command to run everything.** Docker handles all dependencies — no local Python, Node, or database installs needed.

---

## Table of Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [Quick Start (New Setup)](#quick-start-new-setup)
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

Or use the demo data shortcut:

```bash
# Creates a demo company + admin user (admin@demo.com / AdminPass123!)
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
