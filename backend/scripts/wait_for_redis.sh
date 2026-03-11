#!/bin/bash
# Wait for Redis to be ready.
set -e

REDIS_HOST="${REDIS_HOST:-redis}"
REDIS_PORT="${REDIS_PORT:-6379}"
MAX_RETRIES=30
RETRY_INTERVAL=2

echo "Checking Redis at ${REDIS_HOST}:${REDIS_PORT}..."

for i in $(seq 1 $MAX_RETRIES); do
    if python -c "
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.settimeout(3)
try:
    s.connect(('${REDIS_HOST}', ${REDIS_PORT}))
    s.close()
    exit(0)
except Exception:
    exit(1)
" 2>/dev/null; then
        echo "Redis is available."
        exit 0
    fi
    echo "Redis not ready (attempt $i/$MAX_RETRIES). Retrying in ${RETRY_INTERVAL}s..."
    sleep $RETRY_INTERVAL
done

echo "ERROR: Redis was not available after $MAX_RETRIES attempts."
exit 1
