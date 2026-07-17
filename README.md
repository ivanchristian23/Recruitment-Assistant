# Atlas Recruit

Atlas Recruit is a working recruitment-team MVP for job setup, CV processing, evidence-based candidate ranking, pipeline tracking, structured interviews, interview summaries, job-description drafting, and candidate communication with human approval.

## Run the full stack with Docker

1. Copy `.env.example` to `.env`.
2. Add `GOOGLE_API_KEY` and Langfuse keys when AI generation and tracing are required. The application has deterministic/template fallbacks without them.
3. Start Docker Desktop.
4. Run:

   ```sh
   docker compose up --build
   ```

Open:

- Recruiter app: `http://localhost:3000`
- API documentation: `http://localhost:8000/docs`
- MinIO console: `http://localhost:9001`
- PostgreSQL: `localhost:5432` (`atlas` database and user)

The API applies the Alembic migration automatically. On first use it creates a local organization, recruiter, example job, candidates, applications, and interviews. Set `SEED_DEMO_DATA=false` for an empty workspace.

Stop containers with `docker compose down`. Add `-v` only when you intentionally want to delete PostgreSQL, Redis, and CV-storage volumes.

## Implemented workflows

- Create and update jobs with criteria whose weights must total 100%.
- Create candidates, upload PDF/DOCX CVs, store them in MinIO, and parse them in Celery workers.
- Add candidates to jobs, update stages, and retain stage history.
- Rank applications against the approved criteria, storing evidence, uncertainty, model, prompt version, and overall score.
- Schedule interviews, generate structured questions, capture notes, and create summaries.
- Generate job descriptions and candidate messages.
- Require human approval before a message can move to the simulated development sender.
- Show live dashboard counts, candidate ranking, interviews, pipeline filters, and message approval state.
- Record audit events for sensitive recruiter actions.

## Services

| Service | Responsibility | Scaling model |
| --- | --- | --- |
| `web` | Next.js recruiter workspace | Stateless replicas behind a CDN/load balancer |
| `api` | FastAPI business API and authorization boundary | Stateless horizontal replicas |
| `worker` | CV parsing and background AI jobs | Scale by queue depth; separate queues by workload later |
| `postgres` | Recruitment system of record and audit history | Managed PostgreSQL in production, backups and read replicas |
| `redis` | Celery broker and transient task state | Managed Redis with persistence/HA in production |
| `minio` | Local S3-compatible CV storage | Replace with S3 or Google Cloud Storage in production |

## Production work still required

The local development identity is intentionally simple. Before using real candidate data, integrate company OIDC/SSO, enforce organization membership and RBAC, configure encrypted managed object storage, malware scanning, secrets management, backups, retention/deletion policies, and a real Microsoft Graph or Google Workspace sender. Complete a jurisdiction-specific privacy, employment-law, and bias review.

See [the architecture](docs/ARCHITECTURE.md) and [delivery roadmap](docs/ROADMAP.md).

