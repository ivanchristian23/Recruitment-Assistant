# Delivery roadmap

## Phase 1 — useful MVP (6–8 weeks)

- SSO and recruiter/admin roles
- Jobs, criteria, candidate records, status pipeline, and audit events
- PDF/DOCX CV upload, malware scanning, text extraction, structured profile
- Evidence-based candidate ranking with human override
- Interview-question and job-description generation
- Langfuse tracing with PII redaction and a small evaluation dataset
- Dashboard, search, filters, and basic reporting

## Phase 2 — collaboration (3–5 weeks)

- Interview scheduling and scorecards
- Transcript/notes ingestion and interview summaries
- Email templates, approval queue, delivery tracking, and unsubscribe handling
- Hiring-manager/interviewer views and notifications

## Phase 3 — scale and governance (3–5 weeks)

- Talent-pool semantic search with pgvector
- HRIS/ATS connectors, calendar sync, retention automation
- Bias monitoring, prompt/model release gates, cost budgets, incident playbooks
- Analytics for funnel conversion, aging, time-to-hire, and source quality

## MVP acceptance gates

- 95%+ schema-valid AI outputs on the evaluation set
- Every score includes quoted evidence or an explicit “not found” result
- No protected attributes enter the ranking prompt in red-team tests
- No message can send and no candidate stage can change without an authorized human action
- All reads/writes are tenant-scoped and every sensitive mutation creates an audit event

