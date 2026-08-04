import hashlib
import json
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
    JobVersion,
    Organization,
    RankingRun,
    User,
)
from .schemas import CandidateAssessmentSet, CandidateEvidence, CandidateRanking, Criterion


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


def criteria_fingerprint(criteria: list[Criterion]) -> str:
    payload = [
        {
            "criterion_id": item.criterion_id,
            "name": item.name,
            "description": item.description,
            "weight": item.weight,
            "required": item.required,
        }
        for item in criteria
    ]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def create_job_version(
    db: Session, job: Job, criteria: list[Criterion], approved_by_id: uuid.UUID | None
) -> JobVersion:
    latest = (
        db.scalar(
            select(func.max(JobVersion.version)).where(JobVersion.job_id == job.id)
        )
        or 0
    )
    version = JobVersion(
        organization_id=job.organization_id,
        job_id=job.id,
        version=latest + 1,
        title=job.title,
        description=job.description,
        criteria=[item.model_dump() for item in criteria],
        criteria_hash=criteria_fingerprint(criteria),
        approved_by_id=approved_by_id,
    )
    db.add(version)
    db.flush()
    return version


def deterministic_assessments(
    criteria: list[Criterion], cv_text: str
) -> CandidateAssessmentSet:
    normalized = re.sub(r"\s+", " ", cv_text.lower())
    evidence: list[CandidateEvidence] = []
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
        snippets = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", cv_text)
            if any(match in sentence.lower() for match in matches)
        ][:3]
        evidence.append(
            CandidateEvidence(
                criterion_id=criterion.criterion_id,
                criterion=criterion.name,
                score=score,
                evidence=snippets,
                gaps=[] if matches else ["No explicit evidence found in the CV text"],
                confidence="low",
                required=criterion.required,
                weight=criterion.weight,
                required_missing=criterion.required and not matches,
            )
        )
    return CandidateAssessmentSet(
        assessments=evidence,
        uncertainty=["Deterministic keyword fallback; recruiter validation required"],
    )


def _grounded_quotes(quotes: list[str], cv_text: str) -> list[str]:
    normalized_cv = re.sub(r"\s+", " ", cv_text).casefold()
    return [
        quote.strip()
        for quote in quotes
        if quote.strip() and re.sub(r"\s+", " ", quote).casefold() in normalized_cv
    ][:5]


def calculate_ranking(
    criteria: list[Criterion],
    assessment_set: CandidateAssessmentSet,
    cv_text: str,
    *,
    scoring_method: str = "weighted-criteria-v2",
) -> CandidateRanking:
    by_id = {
        item.criterion_id: item
        for item in assessment_set.assessments
        if item.criterion_id
    }
    by_name = {item.criterion.casefold(): item for item in assessment_set.assessments}
    evidence: list[CandidateEvidence] = []
    uncertainty = list(assessment_set.uncertainty)
    weighted = 0.0
    required_gaps: list[str] = []

    for criterion in criteria:
        assessment = by_id.get(criterion.criterion_id) or by_name.get(criterion.name.casefold())
        if not assessment:
            assessment = CandidateEvidence(
                criterion_id=criterion.criterion_id,
                criterion=criterion.name,
                score=0,
                evidence=[],
                gaps=["The assessment did not return this approved criterion"],
                confidence="low",
            )
            uncertainty.append(f"Missing assessment for {criterion.name}")

        grounded = _grounded_quotes(assessment.evidence, cv_text)
        if assessment.evidence and not grounded:
            uncertainty.append(f"Unverified quotation removed for {criterion.name}")
        score = assessment.score if grounded else min(assessment.score, 40)
        missing = criterion.required and (score < 50 or not grounded)
        if missing:
            required_gaps.append(criterion.name)
        item = assessment.model_copy(
            update={
                "criterion_id": criterion.criterion_id,
                "criterion": criterion.name,
                "score": score,
                "evidence": grounded,
                "required": criterion.required,
                "weight": criterion.weight,
                "required_missing": missing,
                "gaps": assessment.gaps
                or ([] if grounded else ["No verifiable evidence found in the CV"]),
            }
        )
        evidence.append(item)
        weighted += score * criterion.weight / 100

    overall = max(0, min(100, round(weighted)))
    recommendation = (
        "Required requirement missing"
        if required_gaps
        else "Strong evidence match"
        if overall >= 75
        else "Recruiter review recommended"
        if overall >= 50
        else "Limited evidence match"
    )
    confidence_values = [item.confidence for item in evidence]
    confidence = (
        "low"
        if "low" in confidence_values or len(evidence) != len(criteria)
        else "medium"
        if "medium" in confidence_values
        else "high"
    )
    return CandidateRanking(
        overall_score=overall,
        recommendation=recommendation,
        evidence=evidence,
        uncertainty=list(dict.fromkeys(uncertainty)),
        required_gaps=required_gaps,
        confidence=confidence,
        scoring_method=scoring_method,
    )


def deterministic_rank(criteria: list[Criterion], cv_text: str) -> CandidateRanking:
    return calculate_ranking(criteria, deterministic_assessments(criteria, cv_text), cv_text)


def default_ranking_criteria(title: str, job_description: str = "") -> list[Criterion]:
    """Return a role-aware, editable rubric when an AI provider is not configured."""
    normalized = f"{title}\n{job_description}".strip().casefold()
    if any(term in normalized for term in ("software", "developer", "engineer", "devops")):
        return [
            Criterion(name="Core technical skills", description="Evidence of the languages, platforms, and tools central to the role", weight=30, required=True),
            Criterion(name="Relevant delivery experience", description="Evidence of delivering comparable systems or products in a relevant environment", weight=25, required=True),
            Criterion(name="Technical problem solving", description="Examples of diagnosing constraints and implementing maintainable solutions", weight=20),
            Criterion(name="Measurable outcomes", description="Documented improvements to reliability, performance, quality, cost, or delivery", weight=15),
            Criterion(name="Team collaboration", description="Evidence of code review, documentation, mentoring, or cross-functional delivery", weight=10),
        ]
    if any(term in normalized for term in ("data", "analyst", "analytics", "scientist", "business intelligence")):
        return [
            Criterion(name="Analytical tools", description="Evidence of using the data, query, visualization, or statistical tools required by the role", weight=30, required=True),
            Criterion(name="Relevant analysis experience", description="Evidence of solving comparable business or research questions with data", weight=25, required=True),
            Criterion(name="Data quality and reasoning", description="Examples of validation, sound methodology, and clearly stated assumptions", weight=20),
            Criterion(name="Business impact", description="Measurable outcomes influenced by the candidate's analysis", weight=15),
            Criterion(name="Stakeholder communication", description="Evidence of presenting findings and recommendations to decision makers", weight=10),
        ]
    if any(term in normalized for term in ("recruit", "talent", "human resources", "hr ")):
        return [
            Criterion(name="Relevant recruitment experience", description="Evidence of hiring for comparable roles, functions, or markets", weight=30, required=True),
            Criterion(name="Sourcing and assessment", description="Evidence of structured sourcing, screening, and job-related candidate assessment", weight=25, required=True),
            Criterion(name="Hiring outcomes", description="Measurable evidence such as hiring volume, time-to-fill, quality, or conversion improvements", weight=20),
            Criterion(name="Stakeholder partnership", description="Evidence of partnering with hiring managers and managing expectations", weight=15),
            Criterion(name="Process and compliance", description="Evidence of accurate records, consistent processes, and fair hiring practices", weight=10),
        ]
    if any(term in normalized for term in ("sales", "account executive", "business development")):
        return [
            Criterion(name="Relevant sales experience", description="Evidence of selling comparable products or services to the relevant customer segment", weight=25, required=True),
            Criterion(name="Revenue performance", description="Verifiable quota attainment, revenue, growth, retention, or pipeline outcomes", weight=30, required=True),
            Criterion(name="Pipeline management", description="Evidence of prospecting, qualification, forecasting, and disciplined CRM use", weight=20),
            Criterion(name="Customer engagement", description="Evidence of discovery, negotiation, presentation, and relationship management", weight=15),
            Criterion(name="Cross-functional execution", description="Evidence of working with product, marketing, operations, or customer success", weight=10),
        ]
    return [
        Criterion(name="Relevant experience", description=f"Evidence of responsibilities comparable to the {title.strip()} role", weight=30, required=True),
        Criterion(name="Role-specific capabilities", description="Evidence of the core tools, knowledge, or methods needed to perform the role", weight=25, required=True),
        Criterion(name="Demonstrated results", description="Specific and measurable outcomes from relevant work", weight=20),
        Criterion(name="Problem solving", description="Examples of addressing relevant challenges with sound judgment", weight=15),
        Criterion(name="Collaboration and communication", description="Evidence of effective delivery with relevant stakeholders or teams", weight=10),
    ]


def save_ranking(
    db: Session,
    application: Application,
    ranking: CandidateRanking,
    model: str,
    *,
    document_id: uuid.UUID | None = None,
    job_version_id: uuid.UUID | None = None,
    criteria_hash: str = "",
    fallback_used: bool = False,
) -> RankingRun:
    run = RankingRun(
        application_id=application.id,
        document_id=document_id,
        job_version_id=job_version_id,
        model=model,
        prompt_version="v2",
        status="completed",
        criteria_hash=criteria_hash,
        scoring_method=ranking.scoring_method,
        fallback_used=fallback_used,
        overall_score=ranking.overall_score,
        recommendation=ranking.recommendation,
        evidence=[item.model_dump() for item in ranking.evidence],
        uncertainty=ranking.uncertainty,
    )
    application.score = ranking.overall_score
    application.recommendation = (
        f"Fallback review required — {ranking.recommendation}"
        if fallback_used
        else ranking.recommendation
    )
    application.ranking_status = "needs_review" if fallback_used else "completed"
    application.required_gaps = ranking.required_gaps
    application.ranking_confidence = ranking.confidence
    db.add(run)
    return run
