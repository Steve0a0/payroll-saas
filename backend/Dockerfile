# ============================
# Backend Dockerfile
# ============================
FROM python:3.12-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements/ /app/requirements/
ARG REQUIREMENTS_FILE=requirements/dev.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r ${REQUIREMENTS_FILE}

# Copy application code
COPY . /app/

# Make scripts executable
RUN chmod +x /app/scripts/*.sh

# Create directories for static/media
RUN mkdir -p /app/static/collected /app/media

# Create non-root user and set ownership
RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && chown -R appuser:appgroup /app

# Expose port
EXPOSE 8000

# Switch to non-root user
USER appuser

# Default entrypoint
ENTRYPOINT ["/app/scripts/entrypoint.sh"]
