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

For production, set `REQUIRE_MALWARE_SCAN=true` and provide `CLAMD_HOST`. Without that flag, an unavailable scanner is recorded rather than blocking local development.

Local MinIO runs without a KMS, so leave `OBJECT_STORAGE_SERVER_SIDE_ENCRYPTION` blank and protect the Ubuntu data disk with host/volume encryption. Set it to `AES256` only after configuring MinIO KMS/SSE; otherwise MinIO rejects CV uploads that request server-side encryption.

## Implemented workflows

- Generate title-and-description-aware ranking criteria with AI, edit the proposed evidence and weights, then create or update jobs only after recruiter approval; every approved rubric is versioned.
- Edit an existing job description without replacing its approved criteria; each description change creates an auditable job version.
- Upload up to 200 PDF/DOCX CVs to one job, store them in MinIO, and monitor per-file progress.
- Validate file signatures, optionally scan with ClamAV, and OCR scanned PDF pages with Tesseract.
- Add candidates to jobs, update stages, and retain stage history.
- Rank asynchronously against approved criteria. The model assesses criteria; the server verifies evidence and calculates the weighted percentage.
- Review required gaps, criterion scores, quotations, confidence, uncertainty, fallback use, model, prompt, and job version.
- Schedule interviews, generate structured questions, capture notes, and create summaries.
- Generate job descriptions and candidate messages.
- Require human approval before a message can move to the simulated development sender.
- Show live dashboard counts, candidate ranking, interviews, pipeline filters, and message approval state.
- Record audit events for sensitive recruiter actions.

## Bulk CV ranking

1. Enter a job title and job description, select **Generate from job details**, review or edit the proposed criteria, and ensure the weights total 100% before creating the job.
2. Open **Candidates**, select the job, and upload the CV files.
3. Celery processes parsing/OCR and ranking on background queues.
4. The UI reports batch progress and sorts completed candidates by match score.
5. Select a candidate to inspect evidence, gaps, confidence, and scoring metadata.

The percentage is an evidence match against the approved rubric, not a prediction of job performance or an automated hiring decision.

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

