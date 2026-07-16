from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from .ai import interview_agent, job_description_agent, ranking_agent, run_structured
from .config import Settings, get_settings
from .schemas import (
    CandidateRanking,
    InterviewQuestionRequest,
    InterviewQuestionSet,
    JobDescription,
    JobDescriptionRequest,
    RankingRequest,
)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "X-User-Id"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    def actor(x_user_id: str | None = Header(default=None)) -> str:
        # Replace with verified OIDC/JWT claims before production.
        if settings.environment != "development" and not x_user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return x_user_id or "local-recruiter"

    @app.post(f"{settings.api_prefix}/ai/rank", response_model=CandidateRanking)
    async def rank_candidate(request: RankingRequest, user_id: str = Depends(actor)):
        if sum(item.weight for item in request.criteria) != 100:
            raise HTTPException(422, "Criterion weights must total 100")
        prompt = f"Approved criteria:\n{request.criteria}\n\nCandidate CV:\n{request.candidate_cv}"
        return await run_structured(ranking_agent(), prompt, user_id=user_id, session_id=str(uuid4()))

    @app.post(f"{settings.api_prefix}/ai/interview-questions", response_model=InterviewQuestionSet)
    async def generate_questions(request: InterviewQuestionRequest, user_id: str = Depends(actor)):
        prompt = (
            f"Role: {request.job_title}\nCriteria: {request.criteria}\n"
            f"Candidate evidence summary: {request.candidate_summary}\n"
            f"Generate exactly {request.count} questions."
        )
        return await run_structured(interview_agent(), prompt, user_id=user_id, session_id=str(uuid4()))

    @app.post(f"{settings.api_prefix}/ai/job-description", response_model=JobDescription)
    async def generate_job_description(request: JobDescriptionRequest, user_id: str = Depends(actor)):
        return await run_structured(
            job_description_agent(),
            request.model_dump_json(),
            user_id=user_id,
            session_id=str(uuid4()),
        )

    return app


app = create_app()

