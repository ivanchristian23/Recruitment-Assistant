from enum import StrEnum

from pydantic import BaseModel, Field


class CandidateStage(StrEnum):
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    HIRED = "hired"
    REJECTED = "rejected"


class Criterion(BaseModel):
    name: str
    description: str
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

