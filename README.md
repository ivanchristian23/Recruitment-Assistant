# Atlas Recruit

AI-assisted recruitment software for CV processing, evidence-based candidate ranking, interview preparation, communication drafts, pipeline tracking, job-description creation, and interview summaries.

The current repository contains:

- a responsive recruiter dashboard prototype in the root Next.js app;
- a FastAPI/LangChain/Gemini/Langfuse backend foundation in `backend/`;
- the production architecture and safety boundaries in `docs/ARCHITECTURE.md`;
- an incremental delivery plan in `docs/ROADMAP.md`.

## Local setup

1. Copy `.env.example` to `.env` and add the Google and Langfuse keys.
2. Start PostgreSQL and Redis with `docker compose up -d`.
3. Run the web app with `npm run dev`.
4. In `backend/`, create a Python 3.12 virtual environment, install `.[dev]`, and run `uvicorn app.main:app --reload`.

Do not use real candidate data until authentication, tenant isolation, encrypted object storage, malware scanning, retention, audit logging, and Langfuse PII redaction are configured.

