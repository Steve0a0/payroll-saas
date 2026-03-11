# ============================================================
# Payroll SaaS — Makefile
# ============================================================
# Developer shortcuts for common operations.
# Run `make help` to see all available commands.
# ============================================================

.PHONY: help up down build rebuild logs \
        backend-shell backend-migrate backend-makemigrations \
        backend-superuser backend-test backend-lint \
        frontend-lint frontend-build \
        celery-logs db-reset clean

COMPOSE = docker compose
BACKEND = $(COMPOSE) exec backend
FRONTEND = $(COMPOSE) exec frontend

# ---- Help ----
help: ## Show this help message
	@echo ""
	@echo "Payroll SaaS — Developer Commands"
	@echo "=================================="
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-24s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ============================================================
# Docker Compose
# ============================================================
up: ## Start all services
	$(COMPOSE) up --build -d

up-attached: ## Start all services (attached, visible logs)
	$(COMPOSE) up --build

down: ## Stop all services
	$(COMPOSE) down

build: ## Build all images
	$(COMPOSE) build

rebuild: ## Rebuild all images from scratch (no cache)
	$(COMPOSE) build --no-cache

logs: ## Follow logs for all services
	$(COMPOSE) logs -f

logs-backend: ## Follow backend logs
	$(COMPOSE) logs -f backend

logs-worker: ## Follow Celery worker logs
	$(COMPOSE) logs -f celery_worker

logs-beat: ## Follow Celery beat logs
	$(COMPOSE) logs -f celery_beat

ps: ## Show running services
	$(COMPOSE) ps

# ============================================================
# Backend
# ============================================================
backend-shell: ## Open Django shell (IPython if available)
	$(BACKEND) python manage.py shell

backend-bash: ## Open bash shell in backend container
	$(BACKEND) bash

backend-migrate: ## Run database migrations
	$(BACKEND) python manage.py migrate

backend-makemigrations: ## Create new migrations
	$(BACKEND) python manage.py makemigrations

backend-superuser: ## Create a Django superuser
	$(BACKEND) python manage.py createsuperuser

backend-test: ## Run backend tests
	$(BACKEND) pytest

backend-test-coverage: ## Run backend tests with coverage
	$(BACKEND) coverage run -m pytest && $(BACKEND) coverage report

backend-lint: ## Run backend linters (flake8, black, isort)
	$(BACKEND) flake8 --max-line-length=120 --exclude=migrations .
	$(BACKEND) black --check --line-length=120 .
	$(BACKEND) isort --check-only --profile black .

backend-format: ## Auto-format backend code
	$(BACKEND) black --line-length=120 .
	$(BACKEND) isort --profile black .

backend-collectstatic: ## Collect static files
	$(BACKEND) python manage.py collectstatic --noinput

# ============================================================
# Frontend
# ============================================================
frontend-lint: ## Run frontend linter
	$(FRONTEND) npm run lint

frontend-build: ## Build frontend for production
	$(FRONTEND) npm run build

frontend-bash: ## Open bash shell in frontend container
	$(FRONTEND) sh

# ============================================================
# Database
# ============================================================
db-reset: ## Reset database (WARNING: destroys data)
	$(COMPOSE) down -v
	$(COMPOSE) up -d postgres redis
	@echo "Waiting for postgres..."
	@sleep 5
	$(COMPOSE) up -d backend
	@echo "Waiting for backend..."
	@sleep 10
	$(BACKEND) python manage.py migrate
	@echo "Database reset complete."

db-dump: ## Dump database to backup file
	$(COMPOSE) exec postgres pg_dump -U $${POSTGRES_USER:-payroll_user} $${POSTGRES_DB:-payroll_db} > backup.sql

db-backup: ## Create timestamped compressed backup
	$(COMPOSE) exec postgres sh -c 'pg_dump -U $${POSTGRES_USER:-payroll_user} $${POSTGRES_DB:-payroll_db} --no-owner --no-privileges | gzip' > backup_$$(date +%Y%m%d_%H%M%S).sql.gz
	@echo "Backup created."

db-backup-list: ## List available backup files
	@ls -lh backup_*.sql.gz 2>/dev/null || echo "No local backups found."

# ============================================================
# Celery
# ============================================================
celery-test-task: ## Run a test Celery task
	$(BACKEND) python -c "from apps.common.tasks import ping; result = ping.delay(); print(f'Task ID: {result.id}')"

# ============================================================
# Cleanup
# ============================================================
demo-data: ## Create demo company + platform admin user
	$(BACKEND) python manage.py create_demo_company
	$(BACKEND) python manage.py create_demo_user --superuser

clean: ## Stop services and remove volumes, images, orphans
	$(COMPOSE) down -v --remove-orphans
	docker image prune -f

clean-all: ## Full cleanup including all project images
	$(COMPOSE) down -v --rmi all --remove-orphans
	docker image prune -f
