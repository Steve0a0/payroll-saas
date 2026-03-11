#!/bin/bash
# ============================================================
# Database Backup Script
# ============================================================
# Creates timestamped PostgreSQL dumps.
# Supports local file storage and optional S3/GCS upload.
#
# Usage:
#   ./backup_db.sh                       # Dump to /backups/
#   ./backup_db.sh /custom/path          # Dump to custom path
#   BACKUP_S3_BUCKET=my-bucket ./backup_db.sh  # Also upload to S3
#
# Environment variables:
#   POSTGRES_HOST       (default: postgres)
#   POSTGRES_PORT       (default: 5432)
#   POSTGRES_DB         (default: payroll_db)
#   POSTGRES_USER       (default: payroll_user)
#   PGPASSWORD          (set this for non-interactive auth)
#   BACKUP_RETENTION_DAYS (default: 30)
#   BACKUP_S3_BUCKET    (optional — if set, uploads to S3)
# ============================================================
set -euo pipefail

# Configuration
BACKUP_DIR="${1:-/backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DB_HOST="${POSTGRES_HOST:-postgres}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-payroll_db}"
DB_USER="${POSTGRES_USER:-payroll_user}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
S3_BUCKET="${BACKUP_S3_BUCKET:-}"

BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.sql.gz"

# Ensure backup directory exists
mkdir -p "${BACKUP_DIR}"

echo "========================================"
echo "  Database Backup"
echo "========================================"
echo "  Host:      ${DB_HOST}:${DB_PORT}"
echo "  Database:  ${DB_NAME}"
echo "  Output:    ${BACKUP_FILE}"
echo "  Retention: ${RETENTION_DAYS} days"
echo "========================================"

# Create compressed backup
echo "Creating backup..."
pg_dump \
    -h "${DB_HOST}" \
    -p "${DB_PORT}" \
    -U "${DB_USER}" \
    -d "${DB_NAME}" \
    --no-owner \
    --no-privileges \
    --format=plain \
    | gzip > "${BACKUP_FILE}"

BACKUP_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
echo "Backup created: ${BACKUP_FILE} (${BACKUP_SIZE})"

# Upload to S3 if configured
if [ -n "${S3_BUCKET}" ]; then
    echo "Uploading to S3: s3://${S3_BUCKET}/db-backups/"
    if command -v aws &> /dev/null; then
        aws s3 cp "${BACKUP_FILE}" "s3://${S3_BUCKET}/db-backups/$(basename ${BACKUP_FILE})"
        echo "S3 upload complete."
    else
        echo "WARNING: aws CLI not found. Skipping S3 upload."
    fi
fi

# Prune old local backups
echo "Pruning backups older than ${RETENTION_DAYS} days..."
DELETED=$(find "${BACKUP_DIR}" -name "${DB_NAME}_*.sql.gz" -mtime +${RETENTION_DAYS} -print -delete | wc -l)
echo "Deleted ${DELETED} old backup(s)."

echo "========================================"
echo "  Backup complete!"
echo "========================================"
