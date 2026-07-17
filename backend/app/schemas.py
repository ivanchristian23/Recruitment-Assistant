import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class CandidateStage(StrEnum):
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    HIRED = "hired"
    REJECTED = "rejected"


class Criterion(BaseModel):
    name: str
    description: str = ""
    weight: int = Field(ge=0, le=100)
    required: bool = False


class CandidateEvidence(BaseModel):
    criterion: str
    score: int = Field(ge=0, le=100)
    evidence: list[str]
    gaps: list[str] = []


class CandidateRanking(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    recommendation: str
    evidence: list[CandidateEvidence]
    uncertainty: list[str]


class InterviewQuestion(BaseModel):
    question: str
    competency: str
    why_ask: str
    strong_signal: str
    follow_up: str


class InterviewQuestionSet(BaseModel):
    questions: list[InterviewQuestion] = Field(min_length=3, max_length=12)


class InterviewSummary(BaseModel):
    overview: str
    competency_evidence: list[dict[str, Any]]
    strengths: list[str]
    concerns: list[str]
    follow_ups: list[str]
    recommendation: str


class MessageContent(BaseModel):
    subject: str
    body: str


class JobDescriptionRequest(BaseModel):
    title: str
    department: str
    location: str
    employment_type: str
    outcomes: list[str]
    skills: list[str]
    tone: str = "clear and inclusive"


class JobDescription(BaseModel):
    title: str
    summary: str
    responsibilities: list[str]
    required_qualifications: list[str]
    preferred_qualifications: list[str]
    inclusive_closing: str


class InterviewQuestionRequest(BaseModel):
    job_title: str
    criteria: list[Criterion]
    candidate_summary: str
    count: int = Field(default=6, ge=3, le=12)


class RankingRequest(BaseModel):
    criteria: list[Criterion]
    candidate_cv: str


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    department: str = ""
    location: str = ""
    employment_type: str = "full-time"
    description: str = ""
    hiring_manager: str = ""
    status: str = "draft"
    criteria: list[Criterion]


class JobUpdate(BaseModel):
    title: str | None = None
    department: str | None = None
    location: str | None = None
    employment_type: str | None = None
    description: str | None = None
    hiring_manager: str | None = None
    status: str | None = None


class JobView(JobCreate):
    id: uuid.UUID
    created_at: datetime
    application_count: int = 0


class CandidateCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=180)
    email: EmailStr
    phone: str = ""
    location: str = ""
    headline: str = ""
    source: str = "direct"


class CandidateView(CandidateCreate):
    id: uuid.UUID
    profile: dict[str, Any] = {}
    created_at: datetime


class ApplicationCreate(BaseModel):
    job_id: uuid.UUID
    candidate_id: uuid.UUID
    stage: CandidateStage = CandidateStage.APPLIED


class ApplicationView(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    candidate_id: uuid.UUID
    candidate_name: str
    candidate_email: str
    candidate_headline: str
    stage: str
    score: int | None
    recommendation: str
    created_at: datetime


class StageUpdate(BaseModel):
    stage: CandidateStage
    note: str = ""


class DocumentView(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    status: str
    parse_error: str
    created_at: datetime


class InterviewCreate(BaseModel):
    application_id: uuid.UUID
    scheduled_at: datetime
    duration_minutes: int = Field(default=45, ge=15, le=240)
    interview_type: str = "structured"
    meeting_url: str = ""
    participants: list[str] = []


class InterviewUpdate(BaseModel):
    notes: str | None = None
    status: str | None = None


class InterviewView(InterviewCreate):
    id: uuid.UUID
    candidate_name: str
    job_title: str
    questions: list[dict[str, Any]]
    notes: str
    summary: dict[str, Any]
    status: str


class InterviewSummaryRequest(BaseModel):
    notes: str = Field(min_length=20)


class MessageDraftCreate(BaseModel):
    application_id: uuid.UUID
    purpose: str = "interview invitation"
    tone: str = "professional and warm"
    subject: str | None = None
    body: str | None = None


class MessageDraftView(BaseModel):
    id: uuid.UUID
    application_id: uuid.UUID
    candidate_name: str
    candidate_email: str
    subject: str
    body: str
    status: str
    approved_at: datetime | None
    sent_at: datetime | None
    created_at: datetime


class DashboardView(BaseModel):
    active_candidates: int
    open_jobs: int
    interviews_today: int
    average_time_to_hire_days: int
    stage_counts: dict[str, int]
    top_applications: list[ApplicationView]
    upcoming_interviews: list[InterviewView]
