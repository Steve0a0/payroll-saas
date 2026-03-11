#!/bin/bash
# Wait for PostgreSQL to be ready.
set -e

POSTGRES_HOST="${POSTGRES_HOST:-postgres}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
MAX_RETRIES=30
RETRY_INTERVAL=2

echo "Checking PostgreSQL at ${POSTGRES_HOST}:${POSTGRES_PORT}..."

for i in $(seq 1 $MAX_RETRIES); do
    if python -c "
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(3)
try:
    s.connect(('${POSTGRES_HOST}', ${POSTGRES_PORT}))
    s.close()
    exit(0)
except Exception:
    exit(1)
" 2>/dev/null; then
        echo "PostgreSQL is available."
        exit 0
    fi
    echo "PostgreSQL not ready (attempt $i/$MAX_RETRIES). Retrying in ${RETRY_INTERVAL}s..."
    sleep $RETRY_INTERVAL
done

echo "ERROR: PostgreSQL was not available after $MAX_RETRIES attempts."
exit 1
