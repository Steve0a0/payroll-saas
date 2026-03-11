"""
Celery tasks for the common app.
Infrastructure tasks for testing, monitoring, and backups.
"""
import logging
import subprocess
import os
from datetime import datetime

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name="common.ping")
def ping(self):
    """Simple ping task to verify Celery is functional."""
    logger.info("Ping task executed. Task ID: %s", self.request.id)
    return "pong"


@shared_task(bind=True, name="common.add")
def add(self, x: int, y: int) -> int:
    """Simple add task for testing."""
    result = x + y
    logger.info("Add task: %d + %d = %d (Task ID: %s)", x, y, result, self.request.id)
    return result


@shared_task(
    bind=True,
    name="common.healthcheck_task",
    max_retries=2,
    default_retry_delay=10,
)
def healthcheck_task(self):
    """
    Background health check task.
    Tests DB write capability from the worker.
    """
    try:
        from apps.common.models import AppHeartbeatLog

        log = AppHeartbeatLog.objects.create(
            service="celery_worker",
            status="ok",
            message=f"Worker health check (task_id={self.request.id})",
        )
        logger.info("Healthcheck task succeeded: %s", log.id)
        return {"status": "ok", "log_id": str(log.id)}
    except Exception as exc:
        logger.error("Healthcheck task failed: %s", exc)
        raise self.retry(exc=exc)


# --------------------------------------------------------------------------
# Database Backup Tasks
# --------------------------------------------------------------------------

@shared_task(
    bind=True,
    name="common.backup_database",
    max_retries=2,
    default_retry_delay=300,
    time_limit=1800,       # 30 min hard limit
    soft_time_limit=1500,  # 25 min soft limit
)
def backup_database(self):
    """
    Automated database backup via pg_dump.
    Creates a timestamped compressed SQL dump.
    Configured to run daily via Celery Beat.
    """
    backup_dir = os.environ.get("BACKUP_DIR", "/backups")
    db_host = os.environ.get("POSTGRES_HOST", "postgres")
    db_port = os.environ.get("POSTGRES_PORT", "5432")
    db_name = os.environ.get("POSTGRES_DB", "payroll_db")
    db_user = os.environ.get("POSTGRES_USER", "payroll_user")

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    backup_file = f"{backup_dir}/{db_name}_{timestamp}.sql.gz"

    try:
        os.makedirs(backup_dir, exist_ok=True)

        logger.info(
            "Starting database backup: %s -> %s",
            db_name, backup_file,
        )

        # pg_dump piped through gzip
        pg_dump_cmd = [
            "pg_dump",
            "-h", db_host,
            "-p", db_port,
            "-U", db_user,
            "-d", db_name,
            "--no-owner",
            "--no-privileges",
        ]

        with open(backup_file, "wb") as f:
            pg_dump = subprocess.Popen(
                pg_dump_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**os.environ, "PGPASSWORD": os.environ.get("POSTGRES_PASSWORD", "")},
            )
            gzip = subprocess.Popen(
                ["gzip"],
                stdin=pg_dump.stdout,
                stdout=f,
                stderr=subprocess.PIPE,
            )
            pg_dump.stdout.close()
            gzip_out, gzip_err = gzip.communicate()
            pg_dump.wait()

        if pg_dump.returncode != 0:
            raise RuntimeError(f"pg_dump failed with return code {pg_dump.returncode}")

        file_size = os.path.getsize(backup_file)
        logger.info(
            "Database backup completed: %s (%d bytes)",
            backup_file, file_size,
        )

        # Optional: upload to S3 if configured
        s3_bucket = os.environ.get("BACKUP_S3_BUCKET", "")
        if s3_bucket:
            _upload_to_s3(backup_file, s3_bucket)

        # Prune old backups
        _prune_old_backups(backup_dir, db_name)

        return {
            "status": "ok",
            "file": backup_file,
            "size_bytes": file_size,
        }

    except Exception as exc:
        logger.error("Database backup failed: %s", exc)
        raise self.retry(exc=exc)


def _upload_to_s3(filepath: str, bucket: str):
    """Upload backup file to S3 (best-effort)."""
    try:
        import boto3
        s3 = boto3.client("s3")
        key = f"db-backups/{os.path.basename(filepath)}"
        s3.upload_file(filepath, bucket, key)
        logger.info("Backup uploaded to s3://%s/%s", bucket, key)
    except ImportError:
        logger.warning("boto3 not installed — skipping S3 upload.")
    except Exception as exc:
        logger.error("S3 upload failed: %s", exc)


def _prune_old_backups(backup_dir: str, db_name: str, retention_days: int = 30):
    """Delete local backup files older than retention_days."""
    import glob
    import time

    cutoff = time.time() - (retention_days * 86400)
    pattern = os.path.join(backup_dir, f"{db_name}_*.sql.gz")
    deleted = 0

    for filepath in glob.glob(pattern):
        if os.path.getmtime(filepath) < cutoff:
            os.remove(filepath)
            deleted += 1

    if deleted:
        logger.info("Pruned %d old backup(s) from %s", deleted, backup_dir)
