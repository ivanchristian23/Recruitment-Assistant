import logging
import re
import uuid
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .ai import (
    communication_agent,
    interview_agent,
    interview_summary_agent,
    job_description_agent,
    ranking_criteria_agent,
    run_structured,
)
from .config import get_settings
from .db import get_db
from .file_security import scan_for_malware, validate_cv_content
from .models import (
    Application,
    Candidate,
    CandidateDocument,
    CVBatch,
    CVBatchItem,
    Interview,
    Job,
    JobCriterion,
    MessageDraft,
    RankingRun,
    StageEvent,
)
from .schemas import (
    ApplicationCreate,
    ApplicationView,
    BatchItemView,
    BatchView,
    CandidateCreate,
    CandidateRanking,
    CandidateView,
    DashboardView,
    DocumentView,
    InterviewCreate,
    InterviewQuestionRequest,
    InterviewQuestionSet,
    InterviewSummary,
    InterviewSummaryRequest,
    InterviewUpdate,
    InterviewView,
    JobCreate,
    JobDescription,
    JobDescriptionRequest,
    RankingCriteriaProposal,
    RankingCriteriaRequest,
    JobUpdate,
    JobView,
    MessageContent,
    MessageDraftCreate,
    MessageDraftView,
    RankingRequest,
    RankingDetailView,
    StageUpdate,
    Criterion,
)
from .services import (
    application_query,
    audit,
    create_job_version,
    ensure_demo_tenant,
    default_ranking_criteria,
    seed_demo_data,
)
from .ranking import evaluate_cv, rank_application_record
from .storage import put_cv
from .tasks import process_candidate_document, process_cv_batch


settings = get_settings()
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name, version="0.2.0", openapi_url=f"{settings.api_prefix}/openapi.json"
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-User-Id"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "atlas-recruit-api"}

    def tenant(
        db: Session = Depends(get_db),
        x_user_id: str | None = Header(default=None),
    ):
        if settings.environment != "development" and not x_user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        org, user = ensure_demo_tenant(db)
        seed_demo_data(db, org, user)
        return db, org, user

    def job_view(job: Job) -> JobView:
        return JobView(
            id=job.id,
            title=job.title,
            department=job.department,
            location=job.location,
            employment_type=job.employment_type,
            description=job.description,
            hiring_manager=job.hiring_manager,
            status=job.status,
            created_at=job.created_at,
            application_count=len(job.applications),
            criteria=[
                {
                    "criterion_id": str(item.id),
                    "name": item.name,
                    "description": item.description,
                    "weight": item.weight,
                    "required": item.required,
                }
                for item in job.criteria
            ],
        )

    def approved_criteria(job: Job) -> list[Criterion]:
        return [
            Criterion(
                criterion_id=str(item.id),
                name=item.name,
                description=item.description,
                weight=item.weight,
                required=item.required,
            )
            for item in job.criteria
        ]

    def candidate_view(candidate: Candidate) -> CandidateView:
        return CandidateView(
            id=candidate.id,
            full_name=candidate.full_name,
            email=candidate.email,
            phone=candidate.phone,
            location=candidate.location,
            headline=candidate.headline,
            source=candidate.source,
            profile=candidate.profile,
            created_at=candidate.created_at,
        )

    def application_view(item: Application) -> ApplicationView:
        return ApplicationView(
            id=item.id,
            job_id=item.job_id,
            job_title=item.job.title,
            candidate_id=item.candidate_id,
            candidate_name=item.candidate.full_name,
            candidate_email=item.candidate.email,
            candidate_headline=item.candidate.headline,
            stage=item.stage,
            score=item.score,
            recommendation=item.recommendation,
            ranking_status=item.ranking_status,
            required_gaps=item.required_gaps,
            ranking_confidence=item.ranking_confidence,
            created_at=item.created_at,
        )

    def interview_view(item: Interview, db: Session) -> InterviewView:
        application = db.scalar(
            application_query(item.organization_id).where(Application.id == item.application_id)
        )
        return InterviewView(
            id=item.id,
            application_id=item.application_id,
            scheduled_at=item.scheduled_at,
            duration_minutes=item.duration_minutes,
            interview_type=item.interview_type,
            meeting_url=item.meeting_url,
            participants=item.participants,
            questions=item.questions,
            notes=item.notes,
            summary=item.summary,
            status=item.status,
            candidate_name=application.candidate.full_name,
            job_title=application.job.title,
        )

    def message_view(item: MessageDraft, db: Session) -> MessageDraftView:
        application = db.scalar(
            application_query(item.organization_id).where(Application.id == item.application_id)
        )
        return MessageDraftView(
            id=item.id,
            application_id=item.application_id,
            candidate_name=application.candidate.full_name,
            candidate_email=application.candidate.email,
            subject=item.subject,
            body=item.body,
            status=item.status,
            approved_at=item.approved_at,
            sent_at=item.sent_at,
            created_at=item.created_at,
        )

    @app.get(f"{settings.api_prefix}/dashboard", response_model=DashboardView)
    def dashboard(ctx=Depends(tenant)):
        db, org, _ = ctx
        applications = (
            db.scalars(
                application_query(org.id).order_by(
                    Application.score.desc().nullslast(), Application.created_at.desc()
                )
            )
            .unique()
            .all()
        )
        open_jobs = (
            db.scalar(
                select(func.count(Job.id)).where(
                    Job.organization_id == org.id, Job.status == "open"
                )
            )
            or 0
        )
        start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(hour=23, minute=59, second=59)
        interviews_today = (
            db.scalar(
                select(func.count(Interview.id)).where(
                    Interview.organization_id == org.id, Interview.scheduled_at.between(start, end)
                )
            )
            or 0
        )
        stage_counts: dict[str, int] = {}
        for application in applications:
            stage_counts[application.stage] = stage_counts.get(application.stage, 0) + 1
        upcoming = db.scalars(
            select(Interview)
            .where(
                Interview.organization_id == org.id,
                Interview.scheduled_at >= datetime.now(timezone.utc),
            )
            .order_by(Interview.scheduled_at)
            .limit(5)
        ).all()
        return DashboardView(
            active_candidates=len({item.candidate_id for item in applications}),
            open_jobs=open_jobs,
            interviews_today=interviews_today,
            average_time_to_hire_days=18,
            stage_counts=stage_counts,
            top_applications=[application_view(item) for item in applications[:8]],
            upcoming_interviews=[interview_view(item, db) for item in upcoming],
        )

    @app.get(f"{settings.api_prefix}/jobs", response_model=list[JobView])
    def list_jobs(ctx=Depends(tenant)):
        db, org, _ = ctx
        jobs = (
            db.scalars(
                select(Job)
                .options(joinedload(Job.criteria), joinedload(Job.applications))
                .where(Job.organization_id == org.id)
                .order_by(Job.created_at.desc())
            )
            .unique()
            .all()
        )
        return [job_view(job) for job in jobs]

    @app.post(f"{settings.api_prefix}/jobs", response_model=JobView, status_code=201)
    def create_job(payload: JobCreate, ctx=Depends(tenant)):
        db, org, user = ctx
        if sum(item.weight for item in payload.criteria) != 100:
            raise HTTPException(422, "Criterion weights must total 100")
        data = payload.model_dump(exclude={"criteria"})
        job = Job(organization_id=org.id, **data)
        job.criteria = [
            JobCriterion(
                **criterion.model_dump(exclude={"criterion_id"}), position=index
            )
            for index, criterion in enumerate(payload.criteria)
        ]
        db.add(job)
        db.flush()
        create_job_version(db, job, approved_criteria(job), user.id)
        audit(db, org.id, user.id, "job.created", "job", job.id, {"title": job.title})
        db.commit()
        db.refresh(job)
        return job_view(job)

    @app.patch(f"{settings.api_prefix}/jobs/{{job_id}}", response_model=JobView)
    def update_job(job_id: uuid.UUID, payload: JobUpdate, ctx=Depends(tenant)):
        db, org, user = ctx
        job = db.scalar(
            select(Job)
            .options(joinedload(Job.criteria), joinedload(Job.applications))
            .where(Job.id == job_id, Job.organization_id == org.id)
        )
        if not job:
            raise HTTPException(404, "Job not found")
        changes = payload.model_dump(exclude_none=True)
        criteria_payload = changes.pop("criteria", None)
        if criteria_payload is not None:
            if sum(item["weight"] for item in criteria_payload) != 100:
                raise HTTPException(422, "Criterion weights must total 100")
            job.criteria = [
                JobCriterion(
                    name=item["name"],
                    description=item["description"],
                    weight=item["weight"],
                    required=item["required"],
                    position=index,
                )
                for index, item in enumerate(criteria_payload)
            ]
        for key, value in changes.items():
            setattr(job, key, value)
        db.flush()
        create_job_version(db, job, approved_criteria(job), user.id)
        audit(
            db, org.id, user.id, "job.updated", "job", job.id, payload.model_dump(exclude_none=True)
        )
        db.commit()
        return job_view(job)

    @app.post(f"{settings.api_prefix}/ai/job-description", response_model=JobDescription)
    async def generate_job_description(payload: JobDescriptionRequest, ctx=Depends(tenant)):
        _, _, user = ctx
        if settings.google_api_key:
            return await run_structured(
                job_description_agent(),
                payload.model_dump_json(),
                user_id=str(user.id),
                session_id=str(uuid.uuid4()),
            )
        return JobDescription(
            title=payload.title,
            summary=f"Join the {payload.department} team as {payload.title} in {payload.location}.",
            responsibilities=payload.outcomes,
            required_qualifications=payload.skills,
            preferred_qualifications=["Experience collaborating across functions"],
            inclusive_closing="We welcome applicants with transferable experience and varied career paths.",
        )

    @app.post(
        f"{settings.api_prefix}/ai/ranking-criteria",
        response_model=RankingCriteriaProposal,
    )
    async def generate_ranking_criteria(
        payload: RankingCriteriaRequest, ctx=Depends(tenant)
    ):
        _, _, user = ctx
        if settings.google_api_key:
            return await run_structured(
                ranking_criteria_agent(),
                payload.model_dump_json(),
                user_id=str(user.id),
                session_id=str(uuid.uuid4()),
            )
        return RankingCriteriaProposal(
            criteria=default_ranking_criteria(payload.title, payload.job_description),
            rationale="Title-and-description-aware starter rubric generated locally; recruiter review is required.",
        )

    @app.get(f"{settings.api_prefix}/candidates", response_model=list[CandidateView])
    def list_candidates(ctx=Depends(tenant)):
        db, org, _ = ctx
        return [
            candidate_view(item)
            for item in db.scalars(
                select(Candidate)
                .where(Candidate.organization_id == org.id)
                .order_by(Candidate.created_at.desc())
            ).all()
        ]

    @app.post(f"{settings.api_prefix}/candidates", response_model=CandidateView, status_code=201)
    def create_candidate(payload: CandidateCreate, ctx=Depends(tenant)):
        db, org, user = ctx
        exists = db.scalar(
            select(Candidate).where(
                Candidate.organization_id == org.id, Candidate.email == str(payload.email)
            )
        )
        if exists:
            raise HTTPException(409, "A candidate with this email already exists")
        candidate = Candidate(organization_id=org.id, **payload.model_dump(mode="json"))
        db.add(candidate)
        db.flush()
        audit(db, org.id, user.id, "candidate.created", "candidate", candidate.id)
        db.commit()
        return candidate_view(candidate)

    @app.post(
        f"{settings.api_prefix}/candidates/{{candidate_id}}/cv",
        response_model=DocumentView,
        status_code=201,
    )
    async def upload_cv(candidate_id: uuid.UUID, file: UploadFile = File(...), ctx=Depends(tenant)):
        db, org, user = ctx
        candidate = db.scalar(
            select(Candidate).where(
                Candidate.id == candidate_id, Candidate.organization_id == org.id
            )
        )
        if not candidate:
            raise HTTPException(404, "Candidate not found")
        content = await file.read()
        if len(content) > settings.max_cv_size_mb * 1024 * 1024:
            raise HTTPException(413, "CV exceeds the configured size limit")
        if not file.filename:
            raise HTTPException(422, "Filename is required")
        try:
            content_type = validate_cv_content(content, file.filename)
            scan_status = scan_for_malware(content)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from exc
        storage_key = f"{org.id}/{candidate.id}/{uuid.uuid4()}-{file.filename}"
        try:
            checksum = put_cv(storage_key, content, content_type)
        except Exception as exc:
            logger.exception("CV storage upload failed")
            raise HTTPException(503, "CV storage is unavailable") from exc
        document = CandidateDocument(
            organization_id=org.id,
            candidate_id=candidate.id,
            filename=file.filename,
            content_type=content_type,
            size_bytes=len(content),
            checksum=checksum,
            storage_key=storage_key,
            status="uploaded",
            extracted_text="",
            pages=[],
            parser="",
            malware_scan_status=scan_status,
            parse_error="",
        )
        db.add(document)
        db.flush()
        audit(
            db,
            org.id,
            user.id,
            "candidate.cv_uploaded",
            "candidate_document",
            document.id,
            {"status": "uploaded"},
        )
        db.commit()
        process_candidate_document.delay(str(document.id))
        db.refresh(document)
        return DocumentView(
            id=document.id,
            filename=document.filename,
            content_type=document.content_type,
            size_bytes=document.size_bytes,
            status=document.status,
            parse_error=document.parse_error,
            malware_scan_status=document.malware_scan_status,
            parser=document.parser,
            created_at=document.created_at,
        )

    @app.post(
        f"{settings.api_prefix}/jobs/{{job_id}}/cv-batches",
        response_model=BatchView,
        status_code=202,
    )
    async def upload_cv_batch(
        job_id: uuid.UUID,
        files: list[UploadFile] = File(...),
        ctx=Depends(tenant),
    ):
        db, org, user = ctx
        job = db.scalar(
            select(Job).where(Job.id == job_id, Job.organization_id == org.id)
        )
        if not job:
            raise HTTPException(404, "Job not found")
        if not files:
            raise HTTPException(422, "Select at least one CV")
        if len(files) > settings.max_batch_files:
            raise HTTPException(
                422, f"A batch can contain at most {settings.max_batch_files} CVs"
            )

        prepared_files: list[tuple[str, bytes, str, str]] = []
        total_bytes = 0
        for index, file in enumerate(files, start=1):
            filename = file.filename or f"candidate-{index}.pdf"
            content = await file.read()
            if len(content) > settings.max_cv_size_mb * 1024 * 1024:
                raise HTTPException(413, f"{filename} exceeds the configured size limit")
            total_bytes += len(content)
            if total_bytes > settings.max_batch_total_mb * 1024 * 1024:
                raise HTTPException(413, "The CV batch exceeds the total upload size limit")
            try:
                content_type = validate_cv_content(content, filename)
                scan_status = scan_for_malware(content)
            except ValueError as exc:
                raise HTTPException(422, f"{filename}: {exc}") from exc
            except RuntimeError as exc:
                raise HTTPException(503, f"{filename}: {exc}") from exc
            prepared_files.append((filename, content, content_type, scan_status))

        batch = CVBatch(
            organization_id=org.id,
            job_id=job.id,
            uploaded_by_id=user.id,
            status="uploading",
            total_files=len(files),
        )
        db.add(batch)
        db.flush()

        for index, (filename, content, content_type, scan_status) in enumerate(
            prepared_files, start=1
        ):
            stem = filename.rsplit(".", 1)[0]
            candidate_name = re.sub(r"[_-]+", " ", stem).strip() or f"Candidate {index}"
            candidate = Candidate(
                organization_id=org.id,
                full_name=candidate_name[:180],
                email=None,
                source="bulk_cv_upload",
            )
            db.add(candidate)
            db.flush()
            application = Application(
                organization_id=org.id,
                job_id=job.id,
                candidate_id=candidate.id,
                stage="applied",
                owner_id=user.id,
                ranking_status="queued",
            )
            db.add(application)
            db.flush()
            storage_key = f"{org.id}/{candidate.id}/{uuid.uuid4()}-{filename}"
            try:
                checksum = put_cv(storage_key, content, content_type)
            except Exception as exc:
                logger.exception("CV batch storage upload failed")
                raise HTTPException(503, "CV storage is unavailable") from exc
            document = CandidateDocument(
                organization_id=org.id,
                candidate_id=candidate.id,
                filename=filename,
                content_type=content_type,
                size_bytes=len(content),
                checksum=checksum,
                storage_key=storage_key,
                status="uploaded",
                extracted_text="",
                pages=[],
                parser="",
                malware_scan_status=scan_status,
                parse_error="",
            )
            db.add(document)
            db.flush()
            db.add(
                CVBatchItem(
                    batch_id=batch.id,
                    application_id=application.id,
                    document_id=document.id,
                    filename=filename,
                    status="uploaded",
                )
            )
        batch.status = "uploaded"
        audit(
            db,
            org.id,
            user.id,
            "cv_batch.uploaded",
            "cv_batch",
            batch.id,
            {"job_id": str(job.id), "files": len(files)},
        )
        db.commit()
        process_cv_batch.delay(str(batch.id))
        batch = db.scalar(
            select(CVBatch)
            .options(selectinload(CVBatch.items))
            .where(CVBatch.id == batch.id)
        )
        return batch_view(batch)

    @app.get(
        f"{settings.api_prefix}/cv-batches/{{batch_id}}",
        response_model=BatchView,
    )
    def get_cv_batch(batch_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, _ = ctx
        batch = db.scalar(
            select(CVBatch)
            .options(selectinload(CVBatch.items))
            .where(CVBatch.id == batch_id, CVBatch.organization_id == org.id)
        )
        if not batch:
            raise HTTPException(404, "CV batch not found")
        return batch_view(batch)

    @app.post(
        f"{settings.api_prefix}/cv-batches/{{batch_id}}/retry",
        response_model=BatchView,
        status_code=202,
    )
    def retry_cv_batch(batch_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, user = ctx
        batch = db.scalar(
            select(CVBatch)
            .options(selectinload(CVBatch.items))
            .where(CVBatch.id == batch_id, CVBatch.organization_id == org.id)
        )
        if not batch:
            raise HTTPException(404, "CV batch not found")
        for item in batch.items:
            if item.status == "failed":
                item.status = "uploaded"
                item.error = ""
        batch.status = "uploaded"
        audit(db, org.id, user.id, "cv_batch.retried", "cv_batch", batch.id)
        db.commit()
        process_cv_batch.delay(str(batch.id))
        return batch_view(batch)

    @app.get(f"{settings.api_prefix}/applications", response_model=list[ApplicationView])
    def list_applications(
        job_id: uuid.UUID | None = None,
        stage: str | None = None,
        ranking_status: str | None = None,
        min_score: int | None = None,
        required_gap: bool | None = None,
        sort: str = "-score",
        ctx=Depends(tenant),
    ):
        db, org, _ = ctx
        query = application_query(org.id)
        if job_id:
            query = query.where(Application.job_id == job_id)
        if stage:
            query = query.where(Application.stage == stage)
        if ranking_status:
            query = query.where(Application.ranking_status == ranking_status)
        if min_score is not None:
            query = query.where(Application.score >= min_score)
        if required_gap is True:
            query = query.where(func.jsonb_array_length(Application.required_gaps) > 0)
        elif required_gap is False:
            query = query.where(func.jsonb_array_length(Application.required_gaps) == 0)
        query = query.order_by(
            Application.score.asc().nullslast()
            if sort == "score"
            else Application.created_at.desc()
            if sort == "-created_at"
            else Application.score.desc().nullslast()
        )
        return [application_view(item) for item in db.scalars(query).unique().all()]

    @app.post(
        f"{settings.api_prefix}/applications", response_model=ApplicationView, status_code=201
    )
    def create_application(payload: ApplicationCreate, ctx=Depends(tenant)):
        db, org, user = ctx
        job = db.scalar(select(Job).where(Job.id == payload.job_id, Job.organization_id == org.id))
        candidate = db.scalar(
            select(Candidate).where(
                Candidate.id == payload.candidate_id, Candidate.organization_id == org.id
            )
        )
        if not job or not candidate:
            raise HTTPException(404, "Job or candidate not found")
        existing = db.scalar(
            select(Application).where(
                Application.job_id == job.id, Application.candidate_id == candidate.id
            )
        )
        if existing:
            raise HTTPException(409, "Candidate already applied to this job")
        application = Application(
            organization_id=org.id,
            job_id=job.id,
            candidate_id=candidate.id,
            stage=payload.stage.value,
            owner_id=user.id,
        )
        db.add(application)
        db.flush()
        audit(db, org.id, user.id, "application.created", "application", application.id)
        db.commit()
        application = db.scalar(application_query(org.id).where(Application.id == application.id))
        return application_view(application)

    @app.post(
        f"{settings.api_prefix}/jobs/{{job_id}}/rank-all",
        response_model=BatchView,
        status_code=202,
    )
    def rank_all_applications(job_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, user = ctx
        job = db.scalar(
            select(Job).where(Job.id == job_id, Job.organization_id == org.id)
        )
        if not job:
            raise HTTPException(404, "Job not found")
        applications = (
            db.scalars(application_query(org.id).where(Application.job_id == job.id))
            .unique()
            .all()
        )
        queued: list[tuple[Application, CandidateDocument]] = []
        for application in applications:
            document = db.scalar(
                select(CandidateDocument)
                .where(
                    CandidateDocument.candidate_id == application.candidate_id,
                    CandidateDocument.status == "parsed",
                )
                .order_by(CandidateDocument.created_at.desc())
            )
            if document:
                queued.append((application, document))
        if not queued:
            raise HTTPException(422, "No parsed CVs are available for this job")
        batch = CVBatch(
            organization_id=org.id,
            job_id=job.id,
            uploaded_by_id=user.id,
            status="uploaded",
            total_files=len(queued),
        )
        db.add(batch)
        db.flush()
        for application, document in queued:
            application.ranking_status = "queued"
            db.add(
                CVBatchItem(
                    batch_id=batch.id,
                    application_id=application.id,
                    document_id=document.id,
                    filename=document.filename,
                    status="uploaded",
                )
            )
        audit(
            db,
            org.id,
            user.id,
            "job.rank_all_queued",
            "job",
            job.id,
            {"applications": len(queued), "batch_id": str(batch.id)},
        )
        db.commit()
        process_cv_batch.delay(str(batch.id))
        batch = db.scalar(
            select(CVBatch)
            .options(selectinload(CVBatch.items))
            .where(CVBatch.id == batch.id)
        )
        return batch_view(batch)

    @app.patch(
        f"{settings.api_prefix}/applications/{{application_id}}/stage",
        response_model=ApplicationView,
    )
    def update_stage(application_id: uuid.UUID, payload: StageUpdate, ctx=Depends(tenant)):
        db, org, user = ctx
        application = db.scalar(application_query(org.id).where(Application.id == application_id))
        if not application:
            raise HTTPException(404, "Application not found")
        old_stage = application.stage
        application.stage = payload.stage.value
        db.add(
            StageEvent(
                application_id=application.id,
                from_stage=old_stage,
                to_stage=application.stage,
                actor_id=user.id,
                note=payload.note,
            )
        )
        audit(
            db,
            org.id,
            user.id,
            "application.stage_changed",
            "application",
            application.id,
            {"from": old_stage, "to": application.stage},
        )
        db.commit()
        return application_view(application)

    @app.post(
        f"{settings.api_prefix}/applications/{{application_id}}/rank",
        response_model=CandidateRanking,
    )
    async def rank_application(application_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, user = ctx
        application = db.scalar(application_query(org.id).where(Application.id == application_id))
        if not application:
            raise HTTPException(404, "Application not found")
        document = db.scalar(
            select(CandidateDocument)
            .where(
                CandidateDocument.candidate_id == application.candidate_id,
                CandidateDocument.status == "parsed",
            )
            .order_by(CandidateDocument.created_at.desc())
        )
        if not document:
            raise HTTPException(422, "Upload and parse a CV before ranking")
        ranking = await rank_application_record(
            db, application, document, user_id=user.id
        )
        audit(
            db,
            org.id,
            user.id,
            "application.ranked",
            "application",
            application.id,
            {"score": ranking.overall_score, "scoring_method": ranking.scoring_method},
        )
        db.commit()
        return ranking

    def batch_view(batch: CVBatch) -> BatchView:
        return BatchView(
            id=batch.id,
            job_id=batch.job_id,
            status=batch.status,
            total_files=batch.total_files,
            completed_files=batch.completed_files,
            failed_files=batch.failed_files,
            created_at=batch.created_at,
            items=[
                BatchItemView(
                    id=item.id,
                    application_id=item.application_id,
                    document_id=item.document_id,
                    filename=item.filename,
                    status=item.status,
                    error=item.error,
                )
                for item in batch.items
            ],
        )
    @app.get(
        f"{settings.api_prefix}/applications/{{application_id}}/ranking",
        response_model=RankingDetailView,
    )
    def ranking_detail(application_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, _ = ctx
        application = db.scalar(
            select(Application).where(
                Application.id == application_id,
                Application.organization_id == org.id,
            )
        )
        if not application:
            raise HTTPException(404, "Application not found")
        run = db.scalar(
            select(RankingRun)
            .where(RankingRun.application_id == application.id)
            .order_by(RankingRun.created_at.desc())
        )
        if not run:
            raise HTTPException(404, "Application has not been ranked")
        return RankingDetailView(
            application_id=application.id,
            overall_score=run.overall_score,
            recommendation=run.recommendation,
            evidence=run.evidence,
            uncertainty=run.uncertainty,
            required_gaps=application.required_gaps,
            confidence=application.ranking_confidence or "low",
            scoring_method=run.scoring_method,
            model=run.model,
            prompt_version=run.prompt_version,
            status=run.status,
            created_at=run.created_at,
        )

    @app.get(f"{settings.api_prefix}/interviews", response_model=list[InterviewView])
    def list_interviews(ctx=Depends(tenant)):
        db, org, _ = ctx
        items = db.scalars(
            select(Interview)
            .where(Interview.organization_id == org.id)
            .order_by(Interview.scheduled_at)
        ).all()
        return [interview_view(item, db) for item in items]

    @app.post(f"{settings.api_prefix}/interviews", response_model=InterviewView, status_code=201)
    def create_interview(payload: InterviewCreate, ctx=Depends(tenant)):
        db, org, user = ctx
        application = db.scalar(
            application_query(org.id).where(Application.id == payload.application_id)
        )
        if not application:
            raise HTTPException(404, "Application not found")
        item = Interview(organization_id=org.id, **payload.model_dump())
        db.add(item)
        db.flush()
        audit(db, org.id, user.id, "interview.created", "interview", item.id)
        db.commit()
        return interview_view(item, db)

    @app.post(
        f"{settings.api_prefix}/interviews/{{interview_id}}/questions",
        response_model=InterviewQuestionSet,
    )
    async def generate_interview_questions(
        interview_id: uuid.UUID, count: int = 6, ctx=Depends(tenant)
    ):
        db, org, user = ctx
        item = db.scalar(
            select(Interview).where(
                Interview.id == interview_id, Interview.organization_id == org.id
            )
        )
        if not item:
            raise HTTPException(404, "Interview not found")
        application = db.scalar(
            application_query(org.id).where(Application.id == item.application_id)
        )
        criteria = [
            Criterion(name=c.name, description=c.description, weight=c.weight, required=c.required)
            for c in application.job.criteria
        ]
        if settings.google_api_key:
            payload = InterviewQuestionRequest(
                job_title=application.job.title,
                criteria=criteria,
                candidate_summary=application.recommendation or application.candidate.headline,
                count=count,
            )
            questions = await run_structured(
                interview_agent(),
                payload.model_dump_json(),
                user_id=str(user.id),
                session_id=str(item.id),
            )
        else:
            names = [criterion.name for criterion in criteria] or ["relevant experience"]
            questions = InterviewQuestionSet(
                questions=[
                    {
                        "question": f"Tell us about a specific time you demonstrated {name}.",
                        "competency": name,
                        "why_ask": "Collect comparable job-related evidence.",
                        "strong_signal": "A specific example with actions, trade-offs, and measurable outcomes.",
                        "follow_up": "What would you do differently next time?",
                    }
                    for name in (names * count)[:count]
                ]
            )
        item.questions = [question.model_dump() for question in questions.questions]
        db.commit()
        return questions

    @app.patch(f"{settings.api_prefix}/interviews/{{interview_id}}", response_model=InterviewView)
    def update_interview(interview_id: uuid.UUID, payload: InterviewUpdate, ctx=Depends(tenant)):
        db, org, user = ctx
        item = db.scalar(
            select(Interview).where(
                Interview.id == interview_id, Interview.organization_id == org.id
            )
        )
        if not item:
            raise HTTPException(404, "Interview not found")
        for key, value in payload.model_dump(exclude_none=True).items():
            setattr(item, key, value)
        audit(db, org.id, user.id, "interview.updated", "interview", item.id)
        db.commit()
        return interview_view(item, db)

    @app.post(
        f"{settings.api_prefix}/interviews/{{interview_id}}/summary",
        response_model=InterviewSummary,
    )
    async def summarize_interview(
        interview_id: uuid.UUID, payload: InterviewSummaryRequest, ctx=Depends(tenant)
    ):
        db, org, user = ctx
        item = db.scalar(
            select(Interview).where(
                Interview.id == interview_id, Interview.organization_id == org.id
            )
        )
        if not item:
            raise HTTPException(404, "Interview not found")
        if settings.google_api_key:
            summary = await run_structured(
                interview_summary_agent(),
                payload.notes,
                user_id=str(user.id),
                session_id=str(item.id),
            )
        else:
            summary = InterviewSummary(
                overview=payload.notes[:400],
                competency_evidence=[],
                strengths=[],
                concerns=[],
                follow_ups=["Recruiter review required"],
                recommendation="Review interview evidence",
            )
        item.notes = payload.notes
        item.summary = summary.model_dump()
        item.status = "completed"
        audit(db, org.id, user.id, "interview.summarized", "interview", item.id)
        db.commit()
        return summary

    @app.get(f"{settings.api_prefix}/messages", response_model=list[MessageDraftView])
    def list_messages(ctx=Depends(tenant)):
        db, org, _ = ctx
        return [
            message_view(item, db)
            for item in db.scalars(
                select(MessageDraft)
                .where(MessageDraft.organization_id == org.id)
                .order_by(MessageDraft.created_at.desc())
            ).all()
        ]

    @app.post(f"{settings.api_prefix}/messages", response_model=MessageDraftView, status_code=201)
    async def create_message(payload: MessageDraftCreate, ctx=Depends(tenant)):
        db, org, user = ctx
        application = db.scalar(
            application_query(org.id).where(Application.id == payload.application_id)
        )
        if not application:
            raise HTTPException(404, "Application not found")
        if payload.subject and payload.body:
            content = MessageContent(subject=payload.subject, body=payload.body)
        elif settings.google_api_key:
            prompt = f"Draft a {payload.purpose} for {application.candidate.full_name} regarding {application.job.title}. Tone: {payload.tone}."
            content = await run_structured(
                communication_agent(), prompt, user_id=str(user.id), session_id=str(application.id)
            )
        else:
            content = MessageContent(
                subject=f"Update on your application for {application.job.title}",
                body=f"Hello {application.candidate.full_name},\n\nThank you for your interest in the {application.job.title} role. We would like to share an update and coordinate the next step.\n\nBest regards,\nRecruitment Team",
            )
        item = MessageDraft(
            organization_id=org.id,
            application_id=application.id,
            subject=content.subject,
            body=content.body,
            status="draft",
        )
        db.add(item)
        db.flush()
        audit(db, org.id, user.id, "message.drafted", "message", item.id)
        db.commit()
        return message_view(item, db)

    @app.post(
        f"{settings.api_prefix}/messages/{{message_id}}/approve", response_model=MessageDraftView
    )
    def approve_message(message_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, user = ctx
        item = db.scalar(
            select(MessageDraft).where(
                MessageDraft.id == message_id, MessageDraft.organization_id == org.id
            )
        )
        if not item:
            raise HTTPException(404, "Message not found")
        if item.status != "draft":
            raise HTTPException(409, "Only drafts can be approved")
        item.status = "approved"
        item.approved_by_id = user.id
        item.approved_at = datetime.now(timezone.utc)
        audit(db, org.id, user.id, "message.approved", "message", item.id)
        db.commit()
        return message_view(item, db)

    @app.post(
        f"{settings.api_prefix}/messages/{{message_id}}/send", response_model=MessageDraftView
    )
    def send_message(message_id: uuid.UUID, ctx=Depends(tenant)):
        db, org, user = ctx
        item = db.scalar(
            select(MessageDraft).where(
                MessageDraft.id == message_id, MessageDraft.organization_id == org.id
            )
        )
        if not item:
            raise HTTPException(404, "Message not found")
        if item.status != "approved":
            raise HTTPException(409, "Message requires human approval before sending")
        item.status = "sent"
        item.sent_at = datetime.now(timezone.utc)
        audit(
            db,
            org.id,
            user.id,
            "message.sent_simulated",
            "message",
            item.id,
            {"provider": "development-simulator"},
        )
        db.commit()
        return message_view(item, db)

    @app.post(f"{settings.api_prefix}/ai/rank", response_model=CandidateRanking)
    async def rank_text(payload: RankingRequest, ctx=Depends(tenant)):
        _, _, user = ctx
        if sum(item.weight for item in payload.criteria) != 100:
            raise HTTPException(422, "Criterion weights must total 100")
        ranking, _, _ = await evaluate_cv(
            payload.criteria,
            payload.candidate_cv,
            user_id=str(user.id),
            session_id=str(uuid.uuid4()),
        )
        return ranking

    return app


app = create_app()
