# Import celery app so it is always loaded when Django starts.
from config.celery import app as celery_app

__all__ = ["celery_app"]
