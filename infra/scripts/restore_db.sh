#!/bin/bash
# ============================================================
# Database Restore Script
# ============================================================
# Restores a PostgreSQL dump from a .sql.gz backup file.
#
# Usage:
#   ./restore_db.sh /backups/payroll_db_20260101_120000.sql.gz
#
# Environment variables:
#   POSTGRES_HOST       (default: postgres)
#   POSTGRES_PORT       (default: 5432)
#   POSTGRES_DB         (default: payroll_db)
#   POSTGRES_USER       (default: payroll_user)
#   PGPASSWORD          (set this for non-interactive auth)
# ============================================================
set -euo pipefail

BACKUP_FILE="${1:?Usage: restore_db.sh <backup_file.sql.gz>}"
DB_HOST="${POSTGRES_HOST:-postgres}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-payroll_db}"
DB_USER="${POSTGRES_USER:-payroll_user}"

if [ ! -f "${BACKUP_FILE}" ]; then
    echo "ERROR: Backup file not found: ${BACKUP_FILE}"
    exit 1
fi

echo "========================================"
echo "  Database Restore"
echo "========================================"
echo "  Host:     ${DB_HOST}:${DB_PORT}"
echo "  Database: ${DB_NAME}"
echo "  File:     ${BACKUP_FILE}"
echo "========================================"
echo ""
echo "WARNING: This will drop and recreate the database '${DB_NAME}'."
read -p "Type 'yes' to continue: " CONFIRM

if [ "${CONFIRM}" != "yes" ]; then
    echo "Restore cancelled."
    exit 0
fi

echo "Dropping existing database..."
psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d postgres \
    -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='${DB_NAME}' AND pid <> pg_backend_pid();" \
    2>/dev/null || true
psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d postgres \
    -c "DROP DATABASE IF EXISTS ${DB_NAME};"
psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d postgres \
    -c "CREATE DATABASE ${DB_NAME} OWNER ${DB_USER};"

echo "Restoring from backup..."
gunzip -c "${BACKUP_FILE}" | psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d "${DB_NAME}" --quiet

echo "========================================"
echo "  Restore complete!"
echo "========================================"
