from celery import Celery

from packages.core.config import settings

celery_app = Celery(
    "insightflow_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    task_routes={
        "apps.worker.tasks.research.*": {"queue": "research"},
        "apps.worker.tasks.documents.*": {"queue": "documents"},
        "apps.worker.tasks.maintenance.*": {"queue": "maintenance"},
    },
)
celery_app.autodiscover_tasks(["apps.worker.tasks"])
from celery import Celery

from packages.core.config import settings

celery_app = Celery(
    "insightflow",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "research.run": {"queue": "research"},
        "documents.ingest": {"queue": "ingestion"},
        "maintenance.*": {"queue": "default"},
    },
)

celery_app.autodiscover_tasks(["apps.worker.tasks"])
