"use client";

import { useMemo, useState } from "react";

type Candidate = {
  name: string;
  role: string;
  score: number;
  stage: "Review" | "Interview" | "Offer";
  initials: string;
  tone: string;
  strengths: string[];
  risk: string;
};

const candidates: Candidate[] = [
  {
    name: "Maya Chen",
    role: "Senior Product Designer",
    score: 94,
    stage: "Interview",
    initials: "MC",
    tone: "coral",
    strengths: ["Design systems", "B2B SaaS", "User research"],
    risk: "Limited fintech experience",
  },
  {
    name: "Omar Haddad",
    role: "Senior Product Designer",
    score: 89,
    stage: "Review",
    initials: "OH",
    tone: "blue",
    strengths: ["0→1 products", "Team leadership", "Prototyping"],
    risk: "Portfolio lacks recent metrics",
  },
  {
    name: "Sofia Martins",
    role: "Senior Product Designer",
    score: 86,
    stage: "Offer",
    initials: "SM",
    tone: "violet",
    strengths: ["Fintech", "Mobile UX", "Accessibility"],
    risk: "Compensation above band",
  },
  {
    name: "Daniel Kim",
    role: "Senior Product Designer",
    score: 82,
    stage: "Review",
    initials: "DK",
    tone: "green",
    strengths: ["Enterprise UX", "Analytics", "Workshops"],
    risk: "Two short recent tenures",
  },
];

const nav = ["Overview", "Jobs", "Candidates", "Interviews", "Messages"];

export default function Home() {
  const [activeNav, setActiveNav] = useState("Overview");
  const [stage, setStage] = useState("All");
  const [selected, setSelected] = useState(candidates[0]);
  const [uploading, setUploading] = useState(false);

  const filtered = useMemo(
    () => candidates.filter((candidate) => stage === "All" || candidate.stage === stage),
    [stage],
  );

  function simulateUpload() {
    setUploading(true);
    window.setTimeout(() => setUploading(false), 1300);
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">A</span><span>Atlas Recruit</span></div>
        <nav aria-label="Main navigation">
          {nav.map((item) => (
            <button key={item} className={activeNav === item ? "nav-item active" : "nav-item"} onClick={() => setActiveNav(item)}>
              <span className="nav-icon" aria-hidden="true">{item.slice(0, 1)}</span>{item}
              {item === "Messages" && <span className="badge">3</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className="usage"><div><span>AI usage</span><strong>72%</strong></div><div className="meter"><i /></div><small>7,240 of 10,000 runs</small></div>
          <button className="profile"><span className="avatar dark">IA</span><span><strong>Ivan A.</strong><small>Recruitment lead</small></span><span>•••</span></button>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div><p className="eyebrow">Friday, 17 July</p><h1>Good morning, Ivan</h1><p>Here’s what needs your attention today.</p></div>
          <div className="top-actions"><button className="icon-button" aria-label="Notifications">●</button><button className="primary">＋ Create job</button></div>
        </header>

        <section className="stats-grid" aria-label="Recruitment summary">
          <article className="stat-card accent"><div className="stat-head"><span className="mini-icon">C</span><span className="trend">+12%</span></div><strong>128</strong><p>Active candidates</p><small>15 added this week</small></article>
          <article className="stat-card"><div className="stat-head"><span className="mini-icon mint">J</span><span className="trend">+2</span></div><strong>8</strong><p>Open positions</p><small>Across 5 departments</small></article>
          <article className="stat-card"><div className="stat-head"><span className="mini-icon lilac">I</span><span className="trend neutral">Today</span></div><strong>6</strong><p>Interviews scheduled</p><small>Next at 10:30 AM</small></article>
          <article className="stat-card"><div className="stat-head"><span className="mini-icon amber">T</span><span className="trend">−3 days</span></div><strong>18d</strong><p>Average time to hire</p><small>Team target: 21 days</small></article>
        </section>

        <section className="content-grid">
          <article className="panel candidates-panel">
            <div className="panel-head"><div><h2>Top candidates</h2><p>AI-ranked for Senior Product Designer</p></div><button className="text-button">View all →</button></div>
            <div className="filters" role="group" aria-label="Candidate stage">
              {["All", "Review", "Interview", "Offer"].map((item) => <button key={item} onClick={() => setStage(item)} className={stage === item ? "filter active" : "filter"}>{item}</button>)}
            </div>
            <div className="candidate-list">
              {filtered.map((candidate) => (
                <button key={candidate.name} onClick={() => setSelected(candidate)} className={selected.name === candidate.name ? "candidate-row selected" : "candidate-row"}>
                  <span className={`avatar ${candidate.tone}`}>{candidate.initials}</span>
                  <span className="candidate-main"><strong>{candidate.name}</strong><small>{candidate.role}</small></span>
                  <span className={`stage ${candidate.stage.toLowerCase()}`}>{candidate.stage}</span>
                  <span className="score"><strong>{candidate.score}</strong><small>match</small></span>
                </button>
              ))}
            </div>
          </article>

          <aside className="panel insight-panel">
            <div className="panel-head"><div><span className="ai-label">✦ AI candidate brief</span><h2>{selected.name}</h2></div><span className="score-ring">{selected.score}</span></div>
            <p className="summary">Strong alignment with the role’s core requirements. Evidence is drawn from the candidate’s CV and the approved job criteria.</p>
            <div className="insight-block"><h3>Key strengths</h3><div className="tag-list">{selected.strengths.map((item) => <span key={item}>{item}</span>)}</div></div>
            <div className="risk"><span>!</span><div><strong>Review point</strong><p>{selected.risk}</p></div></div>
            <div className="insight-actions"><button>Generate questions</button><button className="primary">Open profile</button></div>
            <small className="explain">Ranking is assistive. A recruiter makes every hiring decision.</small>
          </aside>
        </section>

        <section className="bottom-grid">
          <article className="panel quick-panel">
            <div className="panel-head"><div><h2>AI workspace</h2><p>Move repetitive work forward</p></div><span className="ai-label">✦ Gemini</span></div>
            <div className="quick-grid">
              <button onClick={simulateUpload}><span className="quick-icon coral">↥</span><span><strong>{uploading ? "Parsing CV…" : "Upload CV"}</strong><small>PDF or DOCX</small></span></button>
              <button><span className="quick-icon blue">✎</span><span><strong>Draft job description</strong><small>From role requirements</small></span></button>
              <button><span className="quick-icon green">?</span><span><strong>Interview questions</strong><small>Tailored to a candidate</small></span></button>
              <button><span className="quick-icon violet">✉</span><span><strong>Candidate message</strong><small>Human approval required</small></span></button>
            </div>
          </article>
          <article className="panel schedule-panel">
            <div className="panel-head"><div><h2>Today’s interviews</h2><p>6 scheduled</p></div><button className="text-button">Calendar →</button></div>
            <div className="timeline">
              <div><time>10:30</time><i /><span><strong>Maya Chen</strong><small>Portfolio review · 45 min</small></span><span className="avatar coral">MC</span></div>
              <div><time>13:00</time><i /><span><strong>Leo Williams</strong><small>Technical interview · 60 min</small></span><span className="avatar blue">LW</span></div>
              <div><time>15:30</time><i /><span><strong>Noura Ali</strong><small>Hiring manager · 45 min</small></span><span className="avatar green">NA</span></div>
            </div>
          </article>
        </section>
      </section>
    </main>
  );
}
