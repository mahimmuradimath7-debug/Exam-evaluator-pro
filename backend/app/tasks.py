"""Optional Celery worker. Only used when CELERY_BROKER_URL is set."""
from celery import Celery

from .config import get_settings

_s = get_settings()
celery_app = Celery("exam_evaluator", broker=_s.celery_broker_url or "memory://", backend=None)


@celery_app.task(name="process_submission")
def process_submission_task(submission_id: int):
    from .services.pipeline import process_submission

    process_submission(submission_id)
