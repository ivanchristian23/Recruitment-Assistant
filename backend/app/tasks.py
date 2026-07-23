import asyncio
from uuid import UUID

from celery import Celery
from sqlalchemy import func, select

from .config import get_settings
from .cv_parser import extract_document, profile_from_text
from .db import SessionLocal
from .models import Application, CVBatch, CVBatchItem, Candidate, CandidateDocument
from .ranking import rank_application_record
from .services import application_query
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
    task_routes={
        "atlas.process_candidate_document": {"queue": "documents"},
        "atlas.process_cv_batch": {"queue": "documents"},
        "atlas.process_cv_batch_item": {"queue": "ranking"},
    },
)


@celery_app.task(name="atlas.health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _parse_document(db, document: CandidateDocument) -> None:
    document.status = "processing"
    db.commit()
    content = get_cv(document.storage_key)
    extracted = extract_document(content, document.content_type, document.filename)
    document.extracted_text = extracted.text
    document.pages = extracted.pages
    document.parser = extracted.parser
    document.status = "parsed"
    document.parse_error = ""
    candidate = db.get(Candidate, document.candidate_id)
    if candidate:
        candidate.profile = profile_from_text(extracted.text)
    db.commit()


def _refresh_batch(db, batch_id: UUID) -> None:
    batch = db.get(CVBatch, batch_id)
    if not batch:
        return
    counts = dict(
        db.execute(
            select(CVBatchItem.status, func.count(CVBatchItem.id))
            .where(CVBatchItem.batch_id == batch_id)
            .group_by(CVBatchItem.status)
        ).all()
    )
    batch.completed_files = int(counts.get("completed", 0))
    batch.failed_files = int(counts.get("failed", 0))
    finished = batch.completed_files + batch.failed_files
    batch.status = (
        "completed"
        if finished == batch.total_files and batch.failed_files == 0
        else "completed_with_errors"
        if finished == batch.total_files
        else "processing"
    )
    db.commit()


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
        try:
            _parse_document(db, document)
        except Exception as exc:
            document.status = "failed"
            document.parse_error = str(exc)[:1000]
            db.commit()
        return {"status": document.status, "document_id": document_id}
    finally:
        db.close()


@celery_app.task(name="atlas.process_cv_batch")
def process_cv_batch(batch_id: str) -> dict[str, object]:
    db = SessionLocal()
    try:
        batch_uuid = UUID(batch_id)
        batch = db.get(CVBatch, batch_uuid)
        if not batch:
            return {"status": "missing", "batch_id": batch_id}
        batch.status = "processing"
        db.commit()
        item_ids = db.scalars(
            select(CVBatchItem.id).where(
                CVBatchItem.batch_id == batch_uuid,
                CVBatchItem.status.in_(["uploaded", "failed"]),
            )
        ).all()
        for item_id in item_ids:
            process_cv_batch_item.delay(str(item_id))
        return {"status": "processing", "batch_id": batch_id, "queued": len(item_ids)}
    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="atlas.process_cv_batch_item",
    autoretry_for=(ConnectionError,),
    retry_backoff=True,
    max_retries=4,
)
def process_cv_batch_item(self, item_id: str) -> dict[str, str]:
    db = SessionLocal()
    item = None
    try:
        item = db.get(CVBatchItem, UUID(item_id))
        if not item or not item.document_id or not item.application_id:
            return {"status": "missing", "item_id": item_id}
        document = db.get(CandidateDocument, item.document_id)
        application = db.scalar(
            application_query(
                db.scalar(
                    select(Application.organization_id).where(
                        Application.id == item.application_id
                    )
                )
            ).where(Application.id == item.application_id)
        )
        if not document or not application:
            raise ValueError("Batch application or document is missing")
        item.status = "parsing"
        application.ranking_status = "parsing"
        db.commit()
        _parse_document(db, document)
        item.status = "ranking"
        application.ranking_status = "queued"
        db.commit()
        asyncio.run(
            rank_application_record(
                db,
                application,
                document,
                user_id=None,
            )
        )
        item.status = "completed"
        item.error = ""
        db.commit()
        _refresh_batch(db, item.batch_id)
        return {"status": "completed", "item_id": item_id}
    except Exception as exc:
        db.rollback()
        if item:
            item = db.get(CVBatchItem, item.id)
            if item:
                item.status = "failed"
                item.error = str(exc)[:1000]
                if item.application_id:
                    application = db.get(Application, item.application_id)
                    if application:
                        application.ranking_status = "failed"
                db.commit()
                _refresh_batch(db, item.batch_id)
        return {"status": "failed", "item_id": item_id, "error": str(exc)[:500]}
    finally:
        db.close()
