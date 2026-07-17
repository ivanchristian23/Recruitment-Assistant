from celery import Celery
from uuid import UUID

from .config import get_settings
from .cv_parser import extract_text, profile_from_text
from .db import SessionLocal
from .models import Candidate, CandidateDocument
from .storage import get_cv


settings = get_settings()
celery_app = Celery("atlas-recruit", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_always_eager=settings.run_tasks_eagerly,
)


@celery_app.task(name="atlas.health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@celery_app.task(
    bind=True,
    name="atlas.process_candidate_document",
    autoretry_for=(ConnectionError,),
    retry_backoff=True,
    max_retries=4,
)
def process_candidate_document(self, document_id: str) -> dict[str, str]:
    db = SessionLocal()
    try:
        document = db.get(CandidateDocument, UUID(document_id))
        if not document:
            return {"status": "missing", "document_id": document_id}
        document.status = "processing"
        db.commit()
        try:
            content = get_cv(document.storage_key)
            text = extract_text(content, document.content_type, document.filename)
            document.extracted_text = text
            document.status = "parsed"
            document.parse_error = ""
            candidate = db.get(Candidate, document.candidate_id)
            if candidate:
                candidate.profile = profile_from_text(text)
        except Exception as exc:
            document.status = "failed"
            document.parse_error = str(exc)[:1000]
        db.commit()
        return {"status": document.status, "document_id": document_id}
    finally:
        db.close()
