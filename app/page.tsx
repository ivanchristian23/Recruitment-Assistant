"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { api, upload } from "./lib/api";

type Application = { id:string; job_id:string; job_title:string; candidate_id:string; candidate_name:string; candidate_email:string; candidate_headline:string; stage:string; score:number|null; recommendation:string; created_at:string };
type Job = { id:string; title:string; department:string; location:string; employment_type:string; description:string; hiring_manager:string; status:string; application_count:number; criteria:{name:string;description:string;weight:number;required:boolean}[]; created_at:string };
type Candidate = { id:string; full_name:string; email:string; phone:string; location:string; headline:string; source:string; profile:Record<string, unknown>; created_at:string };
type Interview = { id:string; application_id:string; candidate_name:string; job_title:string; scheduled_at:string; duration_minutes:number; interview_type:string; meeting_url:string; participants:string[]; questions:{question:string;competency:string}[]; notes:string; summary:Record<string, unknown>; status:string };
type Message = { id:string; application_id:string; candidate_name:string; candidate_email:string; subject:string; body:string; status:string; approved_at:string|null; sent_at:string|null; created_at:string };
type Dashboard = { active_candidates:number; open_jobs:number; interviews_today:number; average_time_to_hire_days:number; stage_counts:Record<string,number>; top_applications:Application[]; upcoming_interviews:Interview[] };

const nav = ["Overview", "Jobs", "Candidates", "Interviews", "Messages"];
const stages = ["applied", "screening", "interview", "offer", "hired", "rejected"];
const colors = ["coral", "blue", "violet", "green"];

const fallbackApplications: Application[] = [
  {id:"demo-1",job_id:"",job_title:"Senior Product Designer",candidate_id:"",candidate_name:"Maya Chen",candidate_email:"maya@example.com",candidate_headline:"B2B SaaS product designer",stage:"interview",score:94,recommendation:"Strong role alignment",created_at:new Date().toISOString()},
  {id:"demo-2",job_id:"",job_title:"Senior Product Designer",candidate_id:"",candidate_name:"Omar Haddad",candidate_email:"omar@example.com",candidate_headline:"0→1 product designer",stage:"screening",score:89,recommendation:"Recruiter review",created_at:new Date().toISOString()},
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
        api<Dashboard>("/dashboard"), api<Job[]>("/jobs"), api<Candidate[]>("/candidates"),
        api<Application[]>("/applications"), api<Interview[]>("/interviews"), api<Message[]>("/messages"),
      ]);
      setDashboard(d); setJobs(j); setCandidates(c); setApplications(a); setInterviews(i); setMessages(m); setApiOnline(true);
    } catch {
      setApiOnline(false); setApplications((current) => current.length ? current : fallbackApplications);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => void refresh(), 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);

  async function action(label:string, task:()=>Promise<unknown>) {
    setBusy(label); setNotice("");
    try { await task(); setNotice(`${label} completed`); await refresh(); }
    catch (error) { setNotice(error instanceof Error ? error.message : "Something went wrong"); }
    finally { setBusy(""); }
  }

  const summary = dashboard ?? { active_candidates:applications.length || 128, open_jobs:jobs.filter(j=>j.status==="open").length || 8, interviews_today:interviews.length || 6, average_time_to_hire_days:18, stage_counts:{}, top_applications:applications, upcoming_interviews:interviews };

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">A</span><span>Atlas Recruit</span></div>
        <nav aria-label="Main navigation">{nav.map(item => <button key={item} className={activeNav===item?"nav-item active":"nav-item"} onClick={()=>setActiveNav(item)}><span className="nav-icon">{item[0]}</span>{item}{item==="Messages"&&messages.filter(m=>m.status==="draft").length>0&&<span className="badge">{messages.filter(m=>m.status==="draft").length}</span>}</button>)}</nav>
        <div className="sidebar-foot">
          <div className="system-status"><i className={apiOnline?"online":"offline"}/><span><strong>{apiOnline?"System connected":"Preview mode"}</strong><small>{apiOnline?"PostgreSQL API online":"Start Docker to enable writes"}</small></span></div>
          <div className="profile"><span className="avatar dark">IA</span><span><strong>Ivan A.</strong><small>Recruitment lead</small></span></div>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar"><div><p className="eyebrow">Recruitment workspace</p><h1>{activeNav}</h1><p>{subtitle(activeNav)}</p></div><div className="top-actions"><span className={apiOnline?"connection live":"connection"}>{apiOnline?"Live data":"Demo data"}</span><button className="primary" onClick={()=>setActiveNav("Jobs")}>＋ Create job</button></div></header>
        {notice && <div className="notice" role="status">{notice}<button onClick={()=>setNotice("")}>×</button></div>}
        {activeNav==="Overview" && <Overview dashboard={summary} applications={applications} interviews={interviews}/>}
        {activeNav==="Jobs" && <JobsView jobs={jobs} busy={busy} run={action}/>}
        {activeNav==="Candidates" && <CandidatesView candidates={candidates} jobs={jobs} applications={applications} busy={busy} run={action}/>}
        {activeNav==="Interviews" && <InterviewsView interviews={interviews} applications={applications} busy={busy} run={action}/>}
        {activeNav==="Messages" && <MessagesView messages={messages} applications={applications} busy={busy} run={action}/>}
      </section>
    </main>
  );
}

function subtitle(view:string) { return ({Overview:"Your team’s hiring activity and priorities.",Jobs:"Create roles and define transparent ranking criteria.",Candidates:"Upload CVs, rank evidence, and move candidates through the pipeline.",Interviews:"Plan structured interviews and turn notes into summaries.",Messages:"Draft, approve, and track candidate communication."} as Record<string,string>)[view]; }
function initials(name:string) { return name.split(" ").map(part=>part[0]).join("").slice(0,2).toUpperCase(); }

function Overview({dashboard,applications,interviews}:{dashboard:Dashboard;applications:Application[];interviews:Interview[]}) {
  const shown = applications.length?applications:dashboard.top_applications;
  return <>
    <section className="stats-grid">
      <Stat icon="C" value={dashboard.active_candidates} label="Active candidates" note="Across all open roles" tone=""/>
      <Stat icon="J" value={dashboard.open_jobs} label="Open positions" note="Recruiting now" tone="mint"/>
      <Stat icon="I" value={dashboard.interviews_today} label="Interviews today" note="Structured interviews" tone="lilac"/>
      <Stat icon="T" value={`${dashboard.average_time_to_hire_days}d`} label="Average time to hire" note="Target: 21 days" tone="amber"/>
    </section>
    <section className="content-grid">
      <article className="panel"><div className="panel-head"><div><h2>Top candidates</h2><p>Ranked against approved job criteria</p></div><span className="ai-label">✦ Evidence based</span></div><div className="candidate-list">{shown.slice(0,6).map((a,index)=><div className="candidate-row" key={a.id}><span className={`avatar ${colors[index%colors.length]}`}>{initials(a.candidate_name)}</span><span className="candidate-main"><strong>{a.candidate_name}</strong><small>{a.candidate_headline||a.job_title}</small></span><span className={`stage ${a.stage}`}>{a.stage}</span><span className="score"><strong>{a.score??"—"}</strong><small>match</small></span></div>)}</div></article>
      <article className="panel schedule-panel"><div className="panel-head"><div><h2>Upcoming interviews</h2><p>Next team conversations</p></div></div><div className="timeline">{(interviews.length?interviews:dashboard.upcoming_interviews).slice(0,5).map((i,index)=><div key={i.id}><time>{new Date(i.scheduled_at).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</time><i/><span><strong>{i.candidate_name}</strong><small>{i.interview_type} · {i.duration_minutes} min</small></span><span className={`avatar ${colors[index%colors.length]}`}>{initials(i.candidate_name)}</span></div>)}</div></article>
    </section>
    <section className="panel governance"><div><span className="ai-label">Human-led AI</span><h2>Every recommendation stays reviewable</h2><p>Scores retain criterion-level evidence, uncertainty, the model version, and recruiter overrides. Messages require approval before sending.</p></div><div className="governance-points"><span>✓ Protected attributes excluded</span><span>✓ Full audit history</span><span>✓ Human approval gates</span></div></section>
  </>;
}

function Stat({icon,value,label,note,tone}:{icon:string;value:string|number;label:string;note:string;tone:string}) { return <article className="stat-card"><div className="stat-head"><span className={`mini-icon ${tone}`}>{icon}</span></div><strong>{value}</strong><p>{label}</p><small>{note}</small></article>; }

function JobsView({jobs,busy,run}:{jobs:Job[];busy:string;run:(l:string,t:()=>Promise<unknown>)=>void}) {
  const [generated,setGenerated]=useState("");
  async function submit(event:FormEvent<HTMLFormElement>) { event.preventDefault(); const data=new FormData(event.currentTarget); await run("Job creation",()=>api("/jobs",{method:"POST",body:JSON.stringify({title:data.get("title"),department:data.get("department"),location:data.get("location"),employment_type:"full-time",description:data.get("description"),hiring_manager:data.get("manager"),status:"open",criteria:[{name:"Relevant experience",description:"Evidence of comparable responsibilities",weight:35,required:true},{name:"Core skills",description:"Job-specific skills",weight:30,required:true},{name:"Results",description:"Evidence of measurable outcomes",weight:20,required:false},{name:"Collaboration",description:"Cross-functional communication",weight:15,required:false}]})})); event.currentTarget.reset(); }
  async function generate(event:FormEvent<HTMLFormElement>) { event.preventDefault(); const d=new FormData(event.currentTarget); await run("Job description generation",async()=>{const result=await api<{title:string;summary:string;responsibilities:string[];required_qualifications:string[];inclusive_closing:string}>("/ai/job-description",{method:"POST",body:JSON.stringify({title:d.get("jd_title"),department:d.get("jd_department"),location:d.get("jd_location"),employment_type:"full-time",outcomes:String(d.get("outcomes")).split("\n").filter(Boolean),skills:String(d.get("skills")).split(",").map(x=>x.trim()).filter(Boolean)})});setGenerated(`${result.summary}\n\nResponsibilities\n• ${result.responsibilities.join("\n• ")}\n\nRequirements\n• ${result.required_qualifications.join("\n• ")}\n\n${result.inclusive_closing}`)}); }
  return <section className="management-grid"><article className="panel"><div className="panel-head"><div><h2>Create a job</h2><p>Starts with auditable criteria totaling 100%</p></div></div><form className="form-stack" onSubmit={submit}><Field name="title" label="Job title" required/><div className="form-row"><Field name="department" label="Department"/><Field name="location" label="Location"/></div><Field name="manager" label="Hiring manager"/><label>Role summary<textarea name="description" rows={4}/></label><button className="primary" disabled={!!busy}>Create open job</button></form></article><article className="panel"><div className="panel-head"><div><h2>Job-description generator</h2><p>Gemini when configured; safe template fallback otherwise</p></div></div><form className="form-stack" onSubmit={generate}><Field name="jd_title" label="Job title" required/><div className="form-row"><Field name="jd_department" label="Department"/><Field name="jd_location" label="Location"/></div><label>Success outcomes<textarea name="outcomes" rows={3} placeholder="Launch the new onboarding flow&#10;Improve conversion by 10%"/></label><Field name="skills" label="Skills (comma separated)"/><button disabled={!!busy}>✦ Generate description</button>{generated&&<textarea className="generated" value={generated} onChange={e=>setGenerated(e.target.value)} rows={10}/>}</form></article><article className="panel wide"><div className="panel-head"><div><h2>Open roles</h2><p>{jobs.length} roles in the workspace</p></div></div><div className="data-table">{jobs.map(job=><div className="data-row" key={job.id}><span><strong>{job.title}</strong><small>{job.department} · {job.location}</small></span><span>{job.criteria.length} criteria</span><span>{job.application_count} candidates</span><span className={`stage ${job.status}`}>{job.status}</span></div>)}</div></article></section>;
}

function CandidatesView({candidates,jobs,applications,busy,run}:{candidates:Candidate[];jobs:Job[];applications:Application[];busy:string;run:(l:string,t:()=>Promise<unknown>)=>void}) {
  const [selected,setSelected]=useState(""); const [stage,setStage]=useState("all");
  const filtered=useMemo(()=>applications.filter(a=>stage==="all"||a.stage===stage),[applications,stage]);
  async function addCandidate(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);await run("Candidate creation",()=>api("/candidates",{method:"POST",body:JSON.stringify({full_name:d.get("name"),email:d.get("email"),headline:d.get("headline"),location:d.get("location"),source:"direct"})}));e.currentTarget.reset();}
  async function addApplication(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);await run("Application creation",()=>api("/applications",{method:"POST",body:JSON.stringify({candidate_id:d.get("candidate"),job_id:d.get("job"),stage:"applied"})}));}
  async function cvUpload(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);const candidate=String(d.get("candidate"));const file=d.get("cv");if(!(file instanceof File))return;const body=new FormData();body.append("file",file);await run("CV upload and parsing",()=>upload(`/candidates/${candidate}/cv`,body));e.currentTarget.reset();}
  return <><section className="management-grid three"><article className="panel"><h2>Add candidate</h2><form className="form-stack" onSubmit={addCandidate}><Field name="name" label="Full name" required/><Field name="email" label="Email" type="email" required/><Field name="headline" label="Professional headline"/><Field name="location" label="Location"/><button className="primary" disabled={!!busy}>Add candidate</button></form></article><article className="panel"><h2>Upload and parse CV</h2><form className="form-stack" onSubmit={cvUpload}><Select name="candidate" label="Candidate" items={candidates.map(c=>[c.id,c.full_name])}/><label>CV file<input name="cv" type="file" accept=".pdf,.docx" required/></label><button disabled={!!busy}>Upload PDF or DOCX</button></form></article><article className="panel"><h2>Add to a job</h2><form className="form-stack" onSubmit={addApplication}><Select name="candidate" label="Candidate" items={candidates.map(c=>[c.id,c.full_name])}/><Select name="job" label="Job" items={jobs.map(j=>[j.id,j.title])}/><button disabled={!!busy}>Create application</button></form></article></section><section className="panel pipeline-panel"><div className="panel-head"><div><h2>Candidate pipeline</h2><p>Move, rank, and review candidates</p></div><div className="filters">{["all",...stages].map(s=><button key={s} onClick={()=>setStage(s)} className={stage===s?"filter active":"filter"}>{s}</button>)}</div></div><div className="candidate-list">{filtered.map((a,index)=><div className={selected===a.id?"candidate-row selected":"candidate-row"} key={a.id} onClick={()=>setSelected(a.id)}><span className={`avatar ${colors[index%colors.length]}`}>{initials(a.candidate_name)}</span><span className="candidate-main"><strong>{a.candidate_name}</strong><small>{a.job_title} · {a.recommendation||"Not ranked"}</small></span><select value={a.stage} aria-label={`Stage for ${a.candidate_name}`} onChange={e=>void run("Stage update",()=>api(`/applications/${a.id}/stage`,{method:"PATCH",body:JSON.stringify({stage:e.target.value,note:"Updated from recruiter dashboard"})}))}>{stages.map(s=><option key={s}>{s}</option>)}</select><button className="rank-button" disabled={!!busy||a.id.startsWith("demo")} onClick={e=>{e.stopPropagation();void run("Candidate ranking",()=>api(`/applications/${a.id}/rank`,{method:"POST"}))}}>✦ Rank</button><span className="score"><strong>{a.score??"—"}</strong><small>match</small></span></div>)}</div></section></>;
}

function InterviewsView({interviews,applications,busy,run}:{interviews:Interview[];applications:Application[];busy:string;run:(l:string,t:()=>Promise<unknown>)=>void}) {
  const [notes,setNotes]=useState<Record<string,string>>({});
  async function create(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);await run("Interview scheduling",()=>api("/interviews",{method:"POST",body:JSON.stringify({application_id:d.get("application"),scheduled_at:new Date(String(d.get("date"))).toISOString(),duration_minutes:45,interview_type:d.get("type"),participants:[String(d.get("participant"))].filter(Boolean)})}));e.currentTarget.reset();}
  return <section className="management-grid"><article className="panel"><h2>Schedule interview</h2><form className="form-stack" onSubmit={create}><Select name="application" label="Candidate and role" items={applications.map(a=>[a.id,`${a.candidate_name} — ${a.job_title}`])}/><Field name="date" label="Date and time" type="datetime-local" required/><Field name="type" label="Interview type" value="structured"/><Field name="participant" label="Interviewer email" type="email"/><button className="primary" disabled={!!busy}>Schedule</button></form></article><article className="panel wide interview-list"><div className="panel-head"><div><h2>Interview workspace</h2><p>Questions and summaries remain attached to the application</p></div></div>{interviews.map(i=><div className="interview-card" key={i.id}><div className="interview-title"><span className="avatar coral">{initials(i.candidate_name)}</span><span><strong>{i.candidate_name}</strong><small>{i.job_title} · {new Date(i.scheduled_at).toLocaleString()}</small></span><span className={`stage ${i.status}`}>{i.status}</span></div><div className="interview-actions"><button disabled={!!busy} onClick={()=>void run("Question generation",()=>api(`/interviews/${i.id}/questions?count=6`,{method:"POST"}))}>✦ Generate questions</button></div>{i.questions.length>0&&<ol className="question-list">{i.questions.map((q,index)=><li key={index}><strong>{q.competency}</strong>{q.question}</li>)}</ol>}<label>Interview notes<textarea rows={4} value={notes[i.id]??i.notes} onChange={e=>setNotes({...notes,[i.id]:e.target.value})} placeholder="Capture evidence, examples, concerns, and follow-ups…"/></label><button className="primary" disabled={!!busy||(notes[i.id]??i.notes).length<20} onClick={()=>void run("Interview summary",()=>api(`/interviews/${i.id}/summary`,{method:"POST",body:JSON.stringify({notes:notes[i.id]??i.notes})}))}>Create summary</button>{Object.keys(i.summary).length>0&&<div className="summary-box"><strong>AI summary</strong><p>{String(i.summary.overview??"")}</p><small>{String(i.summary.recommendation??"")}</small></div>}</div>)}</article></section>;
}

function MessagesView({messages,applications,busy,run}:{messages:Message[];applications:Application[];busy:string;run:(l:string,t:()=>Promise<unknown>)=>void}) {
  async function draft(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);await run("Message draft",()=>api("/messages",{method:"POST",body:JSON.stringify({application_id:d.get("application"),purpose:d.get("purpose"),tone:"professional and warm"})}));}
  return <section className="management-grid"><article className="panel"><h2>Draft candidate message</h2><p className="helper">AI can draft, but it cannot send. A recruiter must approve every message.</p><form className="form-stack" onSubmit={draft}><Select name="application" label="Candidate" items={applications.map(a=>[a.id,`${a.candidate_name} — ${a.job_title}`])}/><Select name="purpose" label="Purpose" items={[["interview invitation","Interview invitation"],["application update","Application update"],["request for availability","Request availability"],["rejection with respectful feedback","Rejection"]]}/><button disabled={!!busy}>✦ Draft message</button></form></article><article className="panel wide"><div className="panel-head"><div><h2>Approval queue</h2><p>{messages.filter(m=>m.status==="draft").length} awaiting approval</p></div></div><div className="message-list">{messages.map(m=><article className="message-card" key={m.id}><div><span className="avatar blue">{initials(m.candidate_name)}</span><span><strong>{m.candidate_name}</strong><small>{m.candidate_email}</small></span><span className={`stage ${m.status}`}>{m.status}</span></div><h3>{m.subject}</h3><p>{m.body}</p><footer>{m.status==="draft"&&<button className="primary" disabled={!!busy} onClick={()=>void run("Message approval",()=>api(`/messages/${m.id}/approve`,{method:"POST"}))}>Approve</button>}{m.status==="approved"&&<button className="primary" disabled={!!busy} onClick={()=>void run("Simulated send",()=>api(`/messages/${m.id}/send`,{method:"POST"}))}>Send (development)</button>}<small>{m.status==="sent"?`Sent ${new Date(m.sent_at!).toLocaleString()}`:"Human approval required"}</small></footer></article>)}</div></article></section>;
}

function Field({name,label,type="text",required=false,value}:{name:string;label:string;type?:string;required?:boolean;value?:string}) { return <label>{label}<input name={name} type={type} required={required} defaultValue={value}/></label>; }
function Select({name,label,items}:{name:string;label:string;items:string[][]}) { return <label>{label}<select name={name} required><option value="">Select…</option>{items.map(([value,text])=><option value={value} key={value}>{text}</option>)}</select></label>; }
