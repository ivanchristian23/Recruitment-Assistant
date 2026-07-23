# Atlas Recruit architecture

## Technology decisions

| Area | Choice | Why |
| --- | --- | --- |
| Web app | Next.js 16, React 19, TypeScript, Tailwind CSS | Fast recruiter UI, strong typing, accessible component ecosystem, and easy API integration. |
| API | Python 3.12, FastAPI, Pydantic | Best fit for document/AI tooling, typed contracts, async I/O, and automatic OpenAPI docs. |
| AI orchestration | LangChain v1 agents on LangGraph runtime | Structured outputs, tool calls, retries, and explicit task-specific agents. |
| Model | `gemini-2.5-flash-lite` through `langchain-google-genai` | Low latency and cost for extraction, classification, drafting, and structured output. |
| Tracing | Langfuse | Traces agent/model calls, latency, token usage, prompt versions, feedback, and evaluations. |
| Primary data | PostgreSQL 16 | Reliable relational model and audit history for candidates, jobs, interviews, stages, and messages. |
| Semantic search | pgvector, added only when needed | Keeps early operations simple; useful later for talent-pool search, not required for scoring. |
| CV storage | S3-compatible object storage or Google Cloud Storage | Encrypted blob storage with short-lived signed URLs; database stores metadata only. |
| Jobs | Celery + Redis | CV parsing, ranking, summaries, and bulk communication drafts should run outside request threads. |
| Authentication | Company OIDC/SSO; RBAC in the API | Recruiter, hiring-manager, interviewer, and administrator roles with server-side authorization. |
| Email/calendar | Microsoft Graph or Google Workspace adapters | One provider-neutral application interface, with an approval step before any message is sent. |
| Deployment | Frontend CDN/edge; API and workers on Cloud Run | Fits Gemini/Google environments, autoscaling, private networking, and workload identity. |

## Implemented runtime topology

The local Docker stack mirrors the production service boundaries: `web`, `api`, `worker`, PostgreSQL, Redis, and MinIO. API replicas are stateless. PostgreSQL is the source of truth, Redis carries transient work, and documents are addressed by object-storage keys rather than filesystem paths. This makes a move to managed Cloud SQL/AlloyDB, Memorystore, and Google Cloud Storage an infrastructure change rather than an application rewrite.

CV parsing and batch ranking are queued through Celery and use late acknowledgements plus low worker prefetch so a failed worker can safely retry work. Document and ranking tasks use separate queues. Batch records retain per-file state and support retrying failed items.

The schema indexes tenant, status, stage, job, candidate, interview time, and audit actions. Every query entering through the recruitment API is scoped by `organization_id`. Production should additionally enable PostgreSQL row-level security and inject the verified organization from OIDC claims at transaction start.

## System shape

```mermaid
flowchart LR
  U["Recruiter / interviewer"] --> W["Next.js web app"]
  W --> A["FastAPI application API"]
  A --> P[("PostgreSQL")]
  A --> O[("Object storage")]
  A --> R[("Redis queue")]
  R --> K["Celery workers"]
  K --> L["LangChain task agents"]
  L --> G["Gemini 2.5 Flash-Lite"]
  L --> F["Langfuse traces and evals"]
  A --> C["Email / calendar adapter"]
```

## Agent boundaries

Use small, named agents behind deterministic workflows—not one autonomous “recruiter” agent.

1. **CV extraction agent** converts already-extracted PDF/DOCX text to a typed candidate profile. Deterministic parsers extract the text first.
2. **Ranking agent** assesses only recruiter-approved, job-related criteria. It cannot provide the final percentage. The service verifies quotations, computes the weighted total, flags required gaps, and retains evidence per criterion.
3. **Interview agent** creates structured questions, follow-ups, and expected evidence from the role and candidate gaps.
4. **Job-description agent** drafts inclusive, outcome-based descriptions from approved inputs.
5. **Communication agent** drafts messages. It has no send tool; a human approves and a separate service sends.
6. **Summary agent** converts transcripts or interviewer notes into evidence by competency, decisions, and follow-ups. It never invents missing feedback.

Each workflow has a schema-validated output, timeout, retry limit, prompt version, and Langfuse trace. Status changes, rejection, offers, and outbound messages remain ordinary application actions with audit logs and human authorization.

## Core domain model

- `organizations`, `users`, `roles`, `user_roles`
- `jobs`, `job_criteria`, `job_versions`
- `candidates`, `candidate_documents`, `candidate_profiles`
- `applications`, `application_stage_events`
- `ranking_runs`, `criterion_scores`, `human_overrides`
- `interviews`, `interview_participants`, `interview_notes`, `interview_summaries`
- `message_drafts`, `message_approvals`, `message_deliveries`
- `audit_events`, `consents`, `retention_policies`

Every business record carries `organization_id`; enforce tenant isolation in queries and preferably PostgreSQL row-level security.

## CV ingestion workflow

1. Browser requests an upload URL and sends the file directly to object storage.
2. API validates owner, extension, MIME type, size, malware-scan status, and checksum.
3. Worker extracts PDF/DOCX text; Tesseract OCR runs only for PDF pages without sufficient embedded text.
4. Contact and protected fields are redacted from ranking input. Raw documents remain encrypted with restricted access.
5. Extraction agent produces a validated profile with source-page references and confidence.
6. Ranking workflow compares that profile with an immutable version of approved job criteria.
7. The model returns criterion assessments; the server validates criteria and evidence before calculating the weighted match score.
8. Recruiter reviews evidence and can override the recommendation with a reason.

## Tracing and evaluation

Send redacted IDs—not CVs, emails, phone numbers, or full transcripts—in Langfuse trace metadata. Disable or redact prompt/input capture for sensitive production workflows unless the organization has approved the data-processing terms and region. Track:

- schema-valid output rate, hallucination/evidence-grounding rate, latency, tokens, and cost;
- ranking agreement and override rate by criterion, never by protected trait;
- question quality and duplicate rate;
- message edit distance and approval rate;
- summary factuality against the transcript/notes.

Build a de-identified evaluation dataset before changing prompts or models. Require offline evaluation and a canary release for every prompt/model version.

## Security and hiring safeguards

- Treat AI ranking as decision support, not an automated employment decision.
- Remove name, photo, age, address, nationality, marital/family information, and other protected or proxy attributes from ranking context.
- Keep the exact job criteria version, model, prompt, evidence, score, override, and actor in an immutable audit trail.
- Require recruiter approval for rejection, stage changes, offers, and external communication.
- Encrypt transit and storage; use short-lived signed URLs, least-privilege service accounts, SSO/MFA, tenant isolation, and configurable deletion/retention.
- Run a jurisdiction-specific legal and bias review before production use.

## Scaling milestones

1. **Up to ~25 recruiters:** one API container, two workers, managed PostgreSQL, managed Redis, and object storage. Add daily backups and point-in-time recovery.
2. **Multiple departments/regions:** horizontally scale API replicas, split Celery queues, introduce tenant rate limits, connection pooling through PgBouncer, and read replicas for analytics.
3. **High-volume hiring:** event outbox from PostgreSQL, idempotent consumers, batch Gemini requests, per-tenant budgets, partitioned audit/stage-event tables, and a warehouse replica for reporting.
4. **Enterprise integrations:** provider adapters for ATS/HRIS, Microsoft Graph/Google Workspace, SCIM provisioning, customer-managed encryption keys, regional data residency, and immutable audit export.

Do not introduce microservices merely for team boundaries. Extract a service only when it needs an independent scaling profile, security boundary, or deployment cadence. The first likely extractions are document processing and outbound communications.
