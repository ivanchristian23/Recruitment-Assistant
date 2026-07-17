import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from .config import get_settings
from .models import (
    Application,
    AuditEvent,
    Candidate,
    Interview,
    Job,
    JobCriterion,
    Organization,
    RankingRun,
    User,
)
from .schemas import CandidateEvidence, CandidateRanking, Criterion


DEMO_ORG_SLUG = "atlas-demo"


def ensure_demo_tenant(db: Session) -> tuple[Organization, User]:
    org = db.scalar(select(Organization).where(Organization.slug == DEMO_ORG_SLUG))
    if not org:
        org = Organization(name="Atlas Recruitment Team", slug=DEMO_ORG_SLUG)
        db.add(org)
        db.flush()
    user = db.scalar(
        select(User).where(User.organization_id == org.id, User.email == "recruiter@atlas.local")
    )
    if not user:
        user = User(
            organization_id=org.id,
            email="recruiter@atlas.local",
            full_name="Local Recruiter",
            role="admin",
        )
        db.add(user)
        db.flush()
    db.commit()
    return org, user


def seed_demo_data(db: Session, org: Organization, user: User) -> None:
    if not get_settings().seed_demo_data or db.scalar(
        select(func.count(Job.id)).where(Job.organization_id == org.id)
    ):
        return
    job = Job(
        organization_id=org.id,
        title="Senior Product Designer",
        department="Product",
        location="Doha · Hybrid",
        employment_type="full-time",
        status="open",
        hiring_manager="Nadia Rahman",
        description="Lead end-to-end product design for our B2B recruitment platform.",
    )
    job.criteria = [
        JobCriterion(
            name="Product design",
            description="End-to-end SaaS product design",
            weight=35,
            required=True,
            position=0,
        ),
        JobCriterion(
            name="User research",
            description="Planning and synthesizing research",
            weight=25,
            required=True,
            position=1,
        ),
        JobCriterion(
            name="Design systems",
            description="Building scalable systems",
            weight=20,
            required=False,
            position=2,
        ),
        JobCriterion(
            name="Leadership",
            description="Cross-functional influence",
            weight=20,
            required=False,
            position=3,
        ),
    ]
    db.add(job)
    db.flush()
    samples = [
        ("Maya Chen", "maya@example.com", "Senior product designer · B2B SaaS", "interview", 94),
        ("Omar Haddad", "omar@example.com", "Product designer · 0→1 products", "screening", 89),
        ("Sofia Martins", "sofia@example.com", "Fintech product designer", "offer", 86),
        ("Daniel Kim", "daniel@example.com", "Enterprise UX designer", "applied", 82),
    ]
    applications = []
    for name, email, headline, stage, score in samples:
        candidate = Candidate(
            organization_id=org.id, full_name=name, email=email, headline=headline, source="demo"
        )
        db.add(candidate)
        db.flush()
        application = Application(
            organization_id=org.id,
            job_id=job.id,
            candidate_id=candidate.id,
            owner_id=user.id,
            stage=stage,
            score=score,
            recommendation="Strong role alignment based on approved criteria.",
        )
        db.add(application)
        applications.append(application)
    db.flush()
    tomorrow = datetime.now(timezone.utc).replace(hour=10, minute=30, second=0, microsecond=0)
    for index, application in enumerate(applications[:3]):
        db.add(
            Interview(
                organization_id=org.id,
                application_id=application.id,
                scheduled_at=tomorrow + timedelta(hours=index * 2),
                interview_type="structured",
                participants=[user.email],
            )
        )
    db.commit()


def audit(
    db: Session,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    details: dict | None = None,
) -> None:
    db.add(
        AuditEvent(
            organization_id=org_id,
            actor_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
        )
    )


def application_query(org_id: uuid.UUID):
    return (
        select(Application)
        .options(joinedload(Application.job), joinedload(Application.candidate))
        .where(Application.organization_id == org_id, Application.archived.is_(False))
    )


def deterministic_rank(criteria: list[Criterion], cv_text: str) -> CandidateRanking:
    normalized = re.sub(r"\s+", " ", cv_text.lower())
    evidence: list[CandidateEvidence] = []
    weighted = 0.0
    for criterion in criteria:
        tokens = [
            token
            for token in re.findall(
                r"[a-z0-9+#.]+", f"{criterion.name} {criterion.description}".lower()
            )
            if len(token) > 2
        ]
        matches = sorted({token for token in tokens if token in normalized})
        coverage = len(matches) / max(len(set(tokens)), 1)
        score = min(100, round(coverage * 115))
        if criterion.required and not matches:
            score = 0
        weighted += score * criterion.weight / 100
        evidence.append(
            CandidateEvidence(
                criterion=criterion.name,
                score=score,
                evidence=[f"CV contains job-related evidence: {', '.join(matches[:8])}"]
                if matches
                else [],
                gaps=[] if matches else ["No explicit evidence found in the CV text"],
            )
        )
    overall = round(weighted)
    recommendation = (
        "Strong review"
        if overall >= 75
        else "Recruiter review"
        if overall >= 50
        else "Evidence gaps require review"
    )
    return CandidateRanking(
        overall_score=overall,
        recommendation=recommendation,
        evidence=evidence,
        uncertainty=["Deterministic keyword score; recruiter validation required"],
    )


def save_ranking(
    db: Session, application: Application, ranking: CandidateRanking, model: str
) -> RankingRun:
    run = RankingRun(
        application_id=application.id,
        model=model,
        overall_score=ranking.overall_score,
        recommendation=ranking.recommendation,
        evidence=[item.model_dump() for item in ranking.evidence],
        uncertainty=ranking.uncertainty,
    )
    application.score = ranking.overall_score
    application.recommendation = ranking.recommendation
    db.add(run)
    return run
