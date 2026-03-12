#!/bin/bash
set -e

echo "========================================"
echo "  Payroll SaaS Backend — Entrypoint"
echo "========================================"

# Wait for dependencies
echo "Waiting for PostgreSQL..."
/app/scripts/wait_for_postgres.sh

echo "Waiting for Redis..."
/app/scripts/wait_for_redis.sh

# Run migrations
echo "Making migrations (if any new)..."
python manage.py makemigrations --noinput

echo "Running database migrations..."
python manage.py migrate --noinput

# Auto-seed demo data on first run (idempotent — skips if already seeded)
if [ "$AUTO_SEED" != "false" ]; then
    echo "Seeding demo data (idempotent)..."
    python manage.py seed_all || echo "Seed skipped or already applied."
fi

# Collect static files (skip in local dev with DEBUG=True)
if [ "$DJANGO_DEBUG" != "True" ]; then
    echo "Collecting static files..."
    python manage.py collectstatic --noinput
fi

echo "========================================"
echo "  Starting backend..."
echo "========================================"

# Start appropriate server
if [ "$DJANGO_DEBUG" = "True" ]; then
    echo "Running Django development server..."
    exec python manage.py runserver 0.0.0.0:8000
else
    echo "Running Gunicorn production server..."
    exec gunicorn config.wsgi:application \
        --bind 0.0.0.0:8000 \
        --workers "${GUNICORN_WORKERS:-3}" \
        --timeout "${GUNICORN_TIMEOUT:-120}" \
        --access-logfile - \
        --error-logfile - \
        --log-level info
fi
