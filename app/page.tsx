"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { api, upload } from "./lib/api";

type Criterion = { criterion_id?: string; name: string; description: string; weight: number; required: boolean };
type Application = { id: string; job_id: string; job_title: string; candidate_id: string; candidate_name: string; candidate_email: string | null; candidate_headline: string; stage: string; score: number | null; recommendation: string; ranking_status: string; required_gaps: string[]; ranking_confidence: string; created_at: string };
type Job = { id: string; title: string; department: string; location: string; employment_type: string; description: string; hiring_manager: string; status: string; application_count: number; criteria: Criterion[]; created_at: string };
type Candidate = { id: string; full_name: string; email: string | null; phone: string; location: string; headline: string; source: string; profile: Record<string, unknown>; created_at: string };
type Interview = { id: string; application_id: string; candidate_name: string; job_title: string; scheduled_at: string; duration_minutes: number; interview_type: string; meeting_url: string; participants: string[]; questions: { question: string; competency: string }[]; notes: string; summary: Record<string, unknown>; status: string };
type Message = { id: string; application_id: string; candidate_name: string; candidate_email: string | null; subject: string; body: string; status: string; approved_at: string | null; sent_at: string | null; created_at: string };
type Dashboard = { active_candidates: number; open_jobs: number; interviews_today: number; average_time_to_hire_days: number; stage_counts: Record<string, number>; top_applications: Application[]; upcoming_interviews: Interview[] };
type Batch = { id: string; job_id: string; status: string; total_files: number; completed_files: number; failed_files: number; created_at: string; items: { id: string; application_id: string | null; document_id: string | null; filename: string; status: string; error: string }[] };
type RankingDetail = { application_id: string; overall_score: number; recommendation: string; evidence: { criterion_id: string; criterion: string; score: number; evidence: string[]; gaps: string[]; confidence: string; required: boolean; weight: number; required_missing: boolean }[]; uncertainty: string[]; required_gaps: string[]; confidence: string; scoring_method: string; model: string; prompt_version: string; status: string; created_at: string };
type Runner = <T>(label: string, task: () => Promise<T>) => Promise<T | undefined>;

const nav = ["Overview", "Jobs", "Candidates", "Interviews", "Messages"];
const stages = ["applied", "screening", "interview", "offer", "hired", "rejected"];
const colors = ["coral", "blue", "violet", "green"];
const initialCriteria: Criterion[] = [
  { name: "Relevant experience", description: "Evidence of comparable responsibilities", weight: 35, required: true },
  { name: "Core skills", description: "Role-specific tools and capabilities", weight: 30, required: true },
  { name: "Results", description: "Evidence of measurable outcomes", weight: 20, required: false },
  { name: "Collaboration", description: "Cross-functional communication", weight: 15, required: false },
];

export default function Home() {
  const [activeNav, setActiveNav] = useState("Overview");
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [apiOnline, setApiOnline] = useState(true);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [d, j, c, a, i, m] = await Promise.all([
        api<Dashboard>("/dashboard"),
        api<Job[]>("/jobs"),
        api<Candidate[]>("/candidates"),
        api<Application[]>("/applications?sort=-score"),
        api<Interview[]>("/interviews"),
        api<Message[]>("/messages"),
      ]);
      setDashboard(d);
      setJobs(j);
      setCandidates(c);
      setApplications(a);
      setInterviews(i);
      setMessages(m);
      setApiOnline(true);
    } catch {
      setApiOnline(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);

  useEffect(() => {
    const processing = applications.some((item) =>
      ["queued", "parsing", "ranking"].includes(item.ranking_status),
    );
    if (!processing) return;
    const timer = window.setInterval(() => void refresh(), 2000);
    return () => window.clearInterval(timer);
  }, [applications, refresh]);

  async function action<T>(label: string, task: () => Promise<T>): Promise<T | undefined> {
    setBusy(label);
    setNotice("");
    try {
      const result = await task();
      setNotice(`${label} completed`);
      await refresh();
      return result;
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Something went wrong");
    } finally {
      setBusy("");
    }
  }

  const summary = dashboard ?? {
    active_candidates: applications.length,
    open_jobs: jobs.filter((job) => job.status === "open").length,
    interviews_today: interviews.length,
    average_time_to_hire_days: 0,
    stage_counts: {},
    top_applications: applications,
    upcoming_interviews: interviews,
  };

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">A</span><span>Atlas Recruit</span></div>
        <nav aria-label="Main navigation">
          {nav.map((item) => (
            <button key={item} className={activeNav === item ? "nav-item active" : "nav-item"} onClick={() => setActiveNav(item)}>
              <span className="nav-icon">{item[0]}</span>{item}
              {item === "Messages" && messages.some((message) => message.status === "draft") && <span className="badge">{messages.filter((message) => message.status === "draft").length}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="system-status"><i className={apiOnline ? "online" : "offline"} /><span><strong>{apiOnline ? "System connected" : "API unavailable"}</strong><small>{apiOnline ? "Recruitment data is live" : "Start the backend services"}</small></span></div>
          <div className="profile"><span className="avatar dark">IA</span><span><strong>Ivan A.</strong><small>Recruitment lead</small></span></div>
        </div>
      </aside>
      <section className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">Recruitment workspace</p><h1>{activeNav}</h1><p>{subtitle(activeNav)}</p></div>
          <div className="top-actions"><span className={apiOnline ? "connection live" : "connection"}>{apiOnline ? "Live data" : "Offline"}</span><button className="primary" onClick={() => setActiveNav("Candidates")}>Upload CVs</button></div>
        </header>
        {notice && <div className="notice" role="status">{notice}<button onClick={() => setNotice("")}>×</button></div>}
        {activeNav === "Overview" && <Overview dashboard={summary} applications={applications} interviews={interviews} />}
        {activeNav === "Jobs" && <JobsView jobs={jobs} busy={busy} run={action} />}
        {activeNav === "Candidates" && <CandidatesView candidates={candidates} jobs={jobs} applications={applications} busy={busy} run={action} />}
        {activeNav === "Interviews" && <InterviewsView interviews={interviews} applications={applications} busy={busy} run={action} />}
        {activeNav === "Messages" && <MessagesView messages={messages} applications={applications} busy={busy} run={action} />}
      </section>
    </main>
  );
}

function subtitle(view: string) {
  return ({
    Overview: "Your team’s hiring activity and evidence-based recommendations.",
    Jobs: "Create roles and approve transparent weighted criteria.",
    Candidates: "Upload CV batches, monitor processing, and review ranked evidence.",
    Interviews: "Plan structured interviews and turn notes into summaries.",
    Messages: "Draft, approve, and track candidate communication.",
  } as Record<string, string>)[view];
}

function initials(name: string) {
  return name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase();
}

function Overview({ dashboard, applications, interviews }: { dashboard: Dashboard; applications: Application[]; interviews: Interview[] }) {
  const shown = applications.length ? applications : dashboard.top_applications;
  return <>
    <section className="stats-grid">
      <Stat icon="C" value={dashboard.active_candidates} label="Active candidates" note="Across open roles" tone="" />
      <Stat icon="J" value={dashboard.open_jobs} label="Open positions" note="Recruiting now" tone="mint" />
      <Stat icon="R" value={applications.filter((item) => item.ranking_status === "completed").length} label="Ranked CVs" note="Evidence verified" tone="lilac" />
      <Stat icon="I" value={dashboard.interviews_today} label="Interviews today" note="Human-led decisions" tone="amber" />
    </section>
    <section className="content-grid">
      <article className="panel"><div className="panel-head"><div><h2>Top evidence matches</h2><p>Sorted against approved job criteria</p></div><span className="ai-label">✦ Decision support</span></div><div className="candidate-list">{shown.slice(0, 8).map((item, index) => <div className="candidate-row" key={item.id}><span className={`avatar ${colors[index % colors.length]}`}>{initials(item.candidate_name)}</span><span className="candidate-main"><strong>{item.candidate_name}</strong><small>{item.job_title} · {item.recommendation || item.ranking_status}</small></span>{item.required_gaps.length > 0 && <span className="risk-chip">Required gap</span>}<span className="score"><strong>{item.score ?? "—"}</strong><small>match</small></span></div>)}</div></article>
      <article className="panel schedule-panel"><div className="panel-head"><div><h2>Upcoming interviews</h2><p>Next team conversations</p></div></div><div className="timeline">{interviews.slice(0, 5).map((item, index) => <div key={item.id}><time>{new Date(item.scheduled_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</time><i /><span><strong>{item.candidate_name}</strong><small>{item.interview_type} · {item.duration_minutes} min</small></span><span className={`avatar ${colors[index % colors.length]}`}>{initials(item.candidate_name)}</span></div>)}</div></article>
    </section>
    <section className="panel governance"><div><span className="ai-label">Human-led AI</span><h2>A match score is evidence, not a hiring decision</h2><p>The server calculates every percentage from approved weights. Recruiters can inspect quotations, gaps, confidence, model version, and scoring history before deciding.</p></div><div className="governance-points"><span>✓ Protected fields redacted</span><span>✓ Required gaps stay visible</span><span>✓ Human approval remains mandatory</span></div></section>
  </>;
}

function Stat({ icon, value, label, note, tone }: { icon: string; value: string | number; label: string; note: string; tone: string }) {
  return <article className="stat-card"><div className="stat-head"><span className={`mini-icon ${tone}`}>{icon}</span></div><strong>{value}</strong><p>{label}</p><small>{note}</small></article>;
}

function JobsView({ jobs, busy, run }: { jobs: Job[]; busy: string; run: Runner }) {
  const [generated, setGenerated] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [criteriaNote, setCriteriaNote] = useState("");
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [editedDescription, setEditedDescription] = useState("");
  const [criteria, setCriteria] = useState<Criterion[]>(initialCriteria);
  const totalWeight = criteria.reduce((sum, item) => sum + item.weight, 0);
  function updateCriterion(index: number, patch: Partial<Criterion>) {
    setCriteria((current) => current.map((item, position) => position === index ? { ...item, ...patch } : item));
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const result = await run("Job creation", () => api<Job>("/jobs", { method: "POST", body: JSON.stringify({ title: data.get("title"), department: data.get("department"), location: data.get("location"), employment_type: "full-time", description: data.get("description"), hiring_manager: data.get("manager"), status: "open", criteria }) }));
    if (result) {
      form.reset();
      setJobTitle("");
      setJobDescription("");
      setCriteriaNote("");
      setCriteria(initialCriteria);
    }
  }
  async function generateCriteria() {
    const title = jobTitle.trim();
    const description = jobDescription.trim();
    if (title.length < 2 || description.length < 20) return;
    await run("Ranking criteria generation", async () => {
      const result = await api<{ criteria: Criterion[]; rationale: string }>("/ai/ranking-criteria", {
        method: "POST",
        body: JSON.stringify({ title, job_description: description }),
      });
      setCriteria(result.criteria);
      setCriteriaNote(result.rationale || "AI-generated draft. Review and edit before saving.");
      return result;
    });
  }
  function startDescriptionEdit(job: Job) {
    setEditingJob(job);
    setEditedDescription(job.description);
  }
  async function saveDescription(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingJob || editedDescription.trim().length < 20) return;
    const result = await run("Job description update", () => api<Job>(`/jobs/${editingJob.id}`, {
      method: "PATCH",
      body: JSON.stringify({ description: editedDescription.trim() }),
    }));
    if (result) {
      setEditingJob(null);
      setEditedDescription("");
    }
  }
  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run("Job description generation", async () => {
      const result = await api<{ summary: string; responsibilities: string[]; required_qualifications: string[]; inclusive_closing: string }>("/ai/job-description", { method: "POST", body: JSON.stringify({ title: data.get("jd_title"), department: data.get("jd_department"), location: data.get("jd_location"), employment_type: "full-time", outcomes: String(data.get("outcomes")).split("\n").filter(Boolean), skills: String(data.get("skills")).split(",").map((value) => value.trim()).filter(Boolean) }) });
      setGenerated(`${result.summary}\n\nResponsibilities\n• ${result.responsibilities.join("\n• ")}\n\nRequirements\n• ${result.required_qualifications.join("\n• ")}\n\n${result.inclusive_closing}`);
      return result;
    });
  }
  return <section className="management-grid">
    <article className="panel job-builder"><div className="panel-head"><div><h2>Create a job and scoring rubric</h2><p>Approve each job-related requirement before ranking.</p></div><span className={totalWeight === 100 ? "weight-total valid" : "weight-total"}>{totalWeight}%</span></div>
      <form className="form-stack" onSubmit={submit}><label>Job title<input name="title" required value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} /></label><div className="form-row"><Field name="department" label="Department" /><Field name="location" label="Location" /></div><Field name="manager" label="Hiring manager" /><label>Job description<textarea name="description" rows={4} required value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} /></label>
        <div className="criteria-editor"><div className="criteria-title"><strong>Approved ranking criteria</strong><div className="criteria-actions"><button type="button" disabled={!!busy || jobTitle.trim().length < 2 || jobDescription.trim().length < 20} onClick={() => void generateCriteria()}>✦ Generate from job details</button><button type="button" onClick={() => setCriteria((current) => [...current, { name: "", description: "", weight: 0, required: false }])}>+ Add criterion</button></div></div>
          {criteriaNote && <p className="criteria-note">{criteriaNote} All criteria remain editable and require recruiter approval.</p>}
          {criteria.map((criterion, index) => <div className="criterion-editor" key={index}><input aria-label={`Criterion ${index + 1} name`} value={criterion.name} onChange={(event) => updateCriterion(index, { name: event.target.value })} placeholder="Requirement" /><input aria-label={`Criterion ${index + 1} description`} value={criterion.description} onChange={(event) => updateCriterion(index, { description: event.target.value })} placeholder="Expected evidence" /><input aria-label={`Criterion ${index + 1} weight`} type="number" min="0" max="100" value={criterion.weight} onChange={(event) => updateCriterion(index, { weight: Number(event.target.value) })} /><label className="required-check"><input type="checkbox" checked={criterion.required} onChange={(event) => updateCriterion(index, { required: event.target.checked })} />Required</label><button type="button" aria-label={`Remove ${criterion.name}`} onClick={() => setCriteria((current) => current.filter((_, position) => position !== index))}>×</button></div>)}
        </div><button className="primary" disabled={!!busy || totalWeight !== 100 || criteria.some((item) => !item.name.trim())}>Create open job</button></form>
    </article>
    <article className="panel"><div className="panel-head"><div><h2>Job-description generator</h2><p>Generate a draft, then approve its rubric yourself.</p></div></div><form className="form-stack" onSubmit={generate}><Field name="jd_title" label="Job title" required /><div className="form-row"><Field name="jd_department" label="Department" /><Field name="jd_location" label="Location" /></div><label>Success outcomes<textarea name="outcomes" rows={3} placeholder="Launch the onboarding flow&#10;Improve conversion by 10%" /></label><Field name="skills" label="Skills (comma separated)" /><button disabled={!!busy}>✦ Generate description</button>{generated && <textarea className="generated" value={generated} onChange={(event) => setGenerated(event.target.value)} rows={11} />}</form></article>
    <article className="panel wide"><div className="panel-head"><div><h2>Open roles</h2><p>{jobs.length} roles with versioned scoring criteria</p></div></div>{editingJob && <form className="job-edit-form" onSubmit={saveDescription}><div><strong>Edit {editingJob.title}</strong><small>Saving creates a new auditable job version without changing its approved criteria.</small></div><label>Job description<textarea rows={6} required minLength={20} value={editedDescription} onChange={(event) => setEditedDescription(event.target.value)} /></label><div><button type="button" onClick={() => setEditingJob(null)}>Cancel</button><button className="primary" disabled={!!busy || editedDescription.trim().length < 20}>Save description</button></div></form>}<div className="data-table">{jobs.map((job) => <div className="data-row" key={job.id}><span><strong>{job.title}</strong><small>{job.department} · {job.location}</small></span><span>{job.criteria.length} criteria</span><span>{job.application_count} candidates</span><span className="job-row-actions"><span className={`stage ${job.status}`}>{job.status}</span><button type="button" onClick={() => startDescriptionEdit(job)}>Edit description</button></span></div>)}</div></article>
  </section>;
}

function CandidatesView({ candidates, jobs, applications, busy, run }: { candidates: Candidate[]; jobs: Job[]; applications: Application[]; busy: string; run: Runner }) {
  const [selected, setSelected] = useState("");
  const [selectedJob, setSelectedJob] = useState("");
  const [stage, setStage] = useState("all");
  const [minimum, setMinimum] = useState(0);
  const [gapsOnly, setGapsOnly] = useState(false);
  const [batch, setBatch] = useState<Batch | null>(null);
  const [detail, setDetail] = useState<RankingDetail | null>(null);
  const filtered = useMemo(() => applications
    .filter((item) => !selectedJob || item.job_id === selectedJob)
    .filter((item) => stage === "all" || item.stage === stage)
    .filter((item) => (item.score ?? 0) >= minimum)
    .filter((item) => !gapsOnly || item.required_gaps.length > 0)
    .sort((left, right) => (right.score ?? -1) - (left.score ?? -1)), [applications, gapsOnly, minimum, selectedJob, stage]);

  useEffect(() => {
    if (!batch || ["completed", "completed_with_errors"].includes(batch.status)) return;
    const timer = window.setInterval(async () => {
      const next = await api<Batch>(`/cv-batches/${batch.id}`).catch(() => null);
      if (next) setBatch(next);
    }, 1500);
    return () => window.clearInterval(timer);
  }, [batch]);

  useEffect(() => {
    const application = applications.find((item) => item.id === selected);
    if (!application || !["completed", "needs_review"].includes(application.ranking_status) || selected.startsWith("demo")) {
      return;
    }
    void api<RankingDetail>(`/applications/${selected}/ranking`).then(setDetail).catch(() => setDetail(null));
  }, [applications, selected]);

  async function bulkUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const jobId = String(data.get("job"));
    const input = form.elements.namedItem("cvs") as HTMLInputElement;
    if (!jobId || !input.files?.length) return;
    const body = new FormData();
    Array.from(input.files).forEach((file) => body.append("files", file));
    const result = await run("CV batch upload", () => upload<Batch>(`/jobs/${jobId}/cv-batches`, body));
    if (result) {
      setBatch(result);
      setSelectedJob(jobId);
      form.reset();
    }
  }
  async function addCandidate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const result = await run("Candidate creation", () => api<Candidate>("/candidates", { method: "POST", body: JSON.stringify({ full_name: data.get("name"), email: data.get("email") || null, headline: data.get("headline"), location: data.get("location"), source: "direct" }) }));
    if (result) form.reset();
  }
  async function addApplication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run("Application creation", () => api<Application>("/applications", { method: "POST", body: JSON.stringify({ candidate_id: data.get("candidate"), job_id: data.get("job"), stage: "applied" }) }));
  }

  const batchProgress = batch ? Math.round(((batch.completed_files + batch.failed_files) / Math.max(batch.total_files, 1)) * 100) : 0;
  return <>
    <section className="panel bulk-panel">
      <div className="bulk-copy"><span className="ai-label">Start here</span><h2>Rank a batch of CVs for one job</h2><p>Select a role and upload up to 200 PDF or DOCX files. Parsing, OCR, safety checks, and ranking continue in the background.</p></div>
      <form className="bulk-form" onSubmit={bulkUpload}><Select name="job" label="Job to match" items={jobs.map((job) => [job.id, job.title])} /><label>CV files<input name="cvs" type="file" accept=".pdf,.docx" multiple required /></label><button className="primary" disabled={!!busy || !jobs.length}>Upload and rank CVs</button></form>
      {batch && <div className="batch-progress" role="status"><div><strong>{batch.status.replaceAll("_", " ")}</strong><span>{batch.completed_files} ranked · {batch.failed_files} failed · {batch.total_files} total</span></div><div className="progress-track"><i style={{ width: `${batchProgress}%` }} /></div>{batch.failed_files > 0 && <button onClick={() => void run("Retry failed CVs", () => api<Batch>(`/cv-batches/${batch.id}/retry`, { method: "POST" }).then((result) => { setBatch(result); return result; }))}>Retry failed</button>}</div>}
    </section>
    <section className="management-grid compact-tools">
      <article className="panel"><h2>Add a candidate manually</h2><form className="form-stack" onSubmit={addCandidate}><Field name="name" label="Full name" required /><Field name="email" label="Email (optional)" type="email" /><Field name="headline" label="Professional headline" /><Field name="location" label="Location" /><button disabled={!!busy}>Add candidate</button></form></article>
      <article className="panel"><h2>Add an existing candidate to a job</h2><form className="form-stack" onSubmit={addApplication}><Select name="candidate" label="Candidate" items={candidates.map((candidate) => [candidate.id, candidate.full_name])} /><Select name="job" label="Job" items={jobs.map((job) => [job.id, job.title])} /><button disabled={!!busy}>Create application</button></form></article>
    </section>
    <section className="ranking-layout">
      <article className="panel pipeline-panel"><div className="panel-head"><div><h2>Ranked candidates</h2><p>{filtered.length} results · match score is decision support</p></div><div className="result-controls"><select aria-label="Filter by job" value={selectedJob} onChange={(event) => setSelectedJob(event.target.value)}><option value="">All jobs</option>{jobs.map((job) => <option key={job.id} value={job.id}>{job.title}</option>)}</select><select aria-label="Filter by stage" value={stage} onChange={(event) => setStage(event.target.value)}><option value="all">All stages</option>{stages.map((value) => <option key={value}>{value}</option>)}</select><label>Minimum score <input type="number" min="0" max="100" value={minimum} onChange={(event) => setMinimum(Number(event.target.value))} /></label><label className="required-check"><input type="checkbox" checked={gapsOnly} onChange={(event) => setGapsOnly(event.target.checked)} />Required gaps</label></div></div>
        <div className="candidate-list">{filtered.map((item, index) => <button className={selected === item.id ? "candidate-row selected" : "candidate-row"} key={item.id} onClick={() => { setSelected(item.id); setDetail(null); }}><span className={`avatar ${colors[index % colors.length]}`}>{initials(item.candidate_name)}</span><span className="candidate-main"><strong>{item.candidate_name}</strong><small>{item.job_title} · {item.recommendation || item.ranking_status.replaceAll("_", " ")}</small></span>{item.required_gaps.length > 0 && <span className="risk-chip">{item.required_gaps.length} required gap{item.required_gaps.length === 1 ? "" : "s"}</span>}<span className={`status-dot ${item.ranking_status}`} title={item.ranking_status} /><span className="score"><strong>{item.score ?? "—"}</strong><small>match</small></span></button>)}</div>
      </article>
      <aside className="panel evidence-panel">{detail ? <><div className="evidence-summary"><span className="score-orb">{detail.overall_score}</span><div><span className="ai-label">Evidence match</span><h2>{detail.recommendation}</h2><p>{detail.confidence} confidence · {detail.scoring_method}</p></div></div>{detail.required_gaps.length > 0 && <div className="required-warning"><strong>Required evidence missing</strong><span>{detail.required_gaps.join(", ")}</span></div>}<div className="criterion-list">{detail.evidence.map((item) => <article key={item.criterion_id || item.criterion}><header><span><strong>{item.criterion}</strong><small>{item.weight}% weight · {item.confidence} confidence</small></span><b>{item.score}</b></header><div className="criterion-meter"><i style={{ width: `${item.score}%` }} /></div>{item.evidence.map((quote, index) => <blockquote key={index}>“{quote}”</blockquote>)}{item.gaps.map((gap, index) => <p className="gap" key={index}>{gap}</p>)}</article>)}</div>{detail.uncertainty.length > 0 && <details><summary>Uncertainty and review notes</summary><ul>{detail.uncertainty.map((item) => <li key={item}>{item}</li>)}</ul></details>}<small className="model-note">Model: {detail.model} · Prompt {detail.prompt_version}</small></> : <div className="empty-evidence"><span>↗</span><h2>Select a ranked candidate</h2><p>Review criterion scores, exact CV evidence, missing requirements, confidence, and scoring metadata here.</p></div>}</aside>
    </section>
  </>;
}

function InterviewsView({ interviews, applications, busy, run }: { interviews: Interview[]; applications: Application[]; busy: string; run: Runner }) {
  const [notes, setNotes] = useState<Record<string, string>>({});
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run("Interview scheduling", () => api("/interviews", { method: "POST", body: JSON.stringify({ application_id: data.get("application"), scheduled_at: new Date(String(data.get("date"))).toISOString(), duration_minutes: 45, interview_type: data.get("type"), participants: [String(data.get("participant"))].filter(Boolean) }) }));
  }
  return <section className="management-grid"><article className="panel"><h2>Schedule interview</h2><form className="form-stack" onSubmit={create}><Select name="application" label="Candidate and role" items={applications.map((item) => [item.id, `${item.candidate_name} — ${item.job_title}`])} /><Field name="date" label="Date and time" type="datetime-local" required /><Field name="type" label="Interview type" value="structured" /><Field name="participant" label="Interviewer email" type="email" /><button className="primary" disabled={!!busy}>Schedule</button></form></article><article className="panel wide interview-list"><div className="panel-head"><div><h2>Interview workspace</h2><p>Questions and summaries remain attached to the application</p></div></div>{interviews.map((item) => <div className="interview-card" key={item.id}><div className="interview-title"><span className="avatar coral">{initials(item.candidate_name)}</span><span><strong>{item.candidate_name}</strong><small>{item.job_title} · {new Date(item.scheduled_at).toLocaleString()}</small></span><span className={`stage ${item.status}`}>{item.status}</span></div><div className="interview-actions"><button disabled={!!busy} onClick={() => void run("Question generation", () => api(`/interviews/${item.id}/questions?count=6`, { method: "POST" }))}>✦ Generate questions</button></div>{item.questions.length > 0 && <ol className="question-list">{item.questions.map((question, index) => <li key={index}><strong>{question.competency}</strong>{question.question}</li>)}</ol>}<label>Interview notes<textarea rows={4} value={notes[item.id] ?? item.notes} onChange={(event) => setNotes({ ...notes, [item.id]: event.target.value })} /></label><button className="primary" disabled={!!busy || (notes[item.id] ?? item.notes).length < 20} onClick={() => void run("Interview summary", () => api(`/interviews/${item.id}/summary`, { method: "POST", body: JSON.stringify({ notes: notes[item.id] ?? item.notes }) }))}>Create summary</button>{Object.keys(item.summary).length > 0 && <div className="summary-box"><strong>AI summary</strong><p>{String(item.summary.overview ?? "")}</p><small>{String(item.summary.recommendation ?? "")}</small></div>}</div>)}</article></section>;
}

function MessagesView({ messages, applications, busy, run }: { messages: Message[]; applications: Application[]; busy: string; run: Runner }) {
  async function draft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run("Message draft", () => api("/messages", { method: "POST", body: JSON.stringify({ application_id: data.get("application"), purpose: data.get("purpose"), tone: "professional and warm" }) }));
  }
  return <section className="management-grid"><article className="panel"><h2>Draft candidate message</h2><p className="helper">AI can draft, but it cannot send. A recruiter must approve every message.</p><form className="form-stack" onSubmit={draft}><Select name="application" label="Candidate" items={applications.filter((item) => item.candidate_email).map((item) => [item.id, `${item.candidate_name} — ${item.job_title}`])} /><Select name="purpose" label="Purpose" items={[["interview invitation", "Interview invitation"], ["application update", "Application update"], ["request for availability", "Request availability"], ["rejection with respectful feedback", "Rejection"]]} /><button disabled={!!busy}>✦ Draft message</button></form></article><article className="panel wide"><div className="panel-head"><div><h2>Approval queue</h2><p>{messages.filter((message) => message.status === "draft").length} awaiting approval</p></div></div><div className="message-list">{messages.map((message) => <article className="message-card" key={message.id}><div><span className="avatar blue">{initials(message.candidate_name)}</span><span><strong>{message.candidate_name}</strong><small>{message.candidate_email || "Email needed"}</small></span><span className={`stage ${message.status}`}>{message.status}</span></div><h3>{message.subject}</h3><p>{message.body}</p><footer>{message.status === "draft" && <button className="primary" disabled={!!busy} onClick={() => void run("Message approval", () => api(`/messages/${message.id}/approve`, { method: "POST" }))}>Approve</button>}{message.status === "approved" && <button className="primary" disabled={!!busy} onClick={() => void run("Simulated send", () => api(`/messages/${message.id}/send`, { method: "POST" }))}>Send (development)</button>}<small>{message.status === "sent" ? `Sent ${new Date(message.sent_at!).toLocaleString()}` : "Human approval required"}</small></footer></article>)}</div></article></section>;
}

function Field({ name, label, type = "text", required = false, value }: { name: string; label: string; type?: string; required?: boolean; value?: string }) {
  return <label>{label}<input name={name} type={type} required={required} defaultValue={value} /></label>;
}

function Select({ name, label, items }: { name: string; label: string; items: string[][] }) {
  return <label>{label}<select name={name} required><option value="">Select…</option>{items.map(([value, text]) => <option value={value} key={value}>{text}</option>)}</select></label>;
}
