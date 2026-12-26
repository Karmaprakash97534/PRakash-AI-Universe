import { useState } from 'react';

const actions = [
  { value: 'review', label: 'ATS resume review' },
  { value: 'tailor', label: 'Tailor resume to job description' },
  { value: 'interview', label: 'Generate interview questions' },
  { value: 'mock', label: 'Mock interview practice' },
  { value: 'pitch', label: 'Create project explanation' }
];

export default function CareerCoach() {
  const [provider, setProvider] = useState('ollama');
  const [action, setAction] = useState('review');
  const [role, setRole] = useState('Junior Java Developer / Software Tester');
  const [experience, setExperience] = useState('Fresher / project experience');
  const [skills, setSkills] = useState('Java, Spring Boot, REST APIs, SQL, Selenium WebDriver, TestNG, Playwright, Postman, Manual Testing, Automation Testing, Git');
  const [resume, setResume] = useState('');
  const [job, setJob] = useState('');
  const [project, setProject] = useState('');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function run() {
    if (busy) return;
    if (action !== 'interview' && action !== 'mock' && !resume.trim() && !project.trim()) {
      setError('Add resume content or a project description to continue.'); return;
    }
    const actionLabel = actions.find(item => item.value === action)?.label ?? 'Career coaching';
    const prompt = [
      'Act as an ethical, practical career coach for software development and QA roles.',
      'Task: ' + actionLabel,
      'Target role: ' + role,
      'Experience level: ' + experience,
      'Skills: ' + skills,
      resume.trim() ? 'Resume content supplied by user:\n' + resume.trim() : '',
      job.trim() ? 'Target job description:\n' + job.trim() : '',
      project.trim() ? 'Project details:\n' + project.trim() : '',
      'Give truthful, ATS-friendly guidance. Never invent employers, dates, degrees, certifications, production experience, metrics, or skills. Clearly label suggested wording and placeholders. Preserve the user-provided experience level. For interview practice, give concise sample answers and follow-up questions suitable for the stated level. For resume tailoring, map requirements to evidence and identify gaps rather than fabricating matches. Protect personal data and do not request passwords or identity numbers.'
    ].filter(Boolean).join('\n\n');
    setBusy(true); setError(''); setResult('Preparing your career practice…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unexpected request error.'); setResult('');
    } finally { setBusy(false); }
  }

  return <section className="career-coach panel" id="career-coach">
    <div className="section-head"><div><span className="eyebrow">CAREER DEVELOPMENT STUDIO</span><h2>AI Resume & Interview Coach</h2><p className="muted">Improve your resume, practise interviews and explain projects with honest, role-focused guidance.</p></div><span className="free-pill">AI CAREER TOOL</span></div>
    <div className="career-compose">
      <div className="code-options">
        <label className="editor-field"><span>AI provider</span><select value={provider} onChange={e => setProvider(e.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
        <label className="editor-field"><span>Career task</span><select value={action} onChange={e => setAction(e.target.value)} disabled={busy}>{actions.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
        <label className="editor-field"><span>Experience level</span><select value={experience} onChange={e => setExperience(e.target.value)} disabled={busy}><option>Fresher / project experience</option><option>1–2 years experience</option><option>2–3 years experience</option><option>Experienced professional</option></select></label>
      </div>
      <label className="editor-field"><span>Target role</span><input value={role} onChange={e => setRole(e.target.value)} disabled={busy}/></label>
      <label className="editor-field"><span>Skills (only skills you can discuss)</span><textarea rows={2} value={skills} onChange={e => setSkills(e.target.value)} disabled={busy}/></label>
      <label className="editor-field"><span>Resume text (remove phone, email and sensitive details before pasting)</span><textarea rows={6} value={resume} onChange={e => setResume(e.target.value)} disabled={busy} placeholder="Paste resume summary, skills and project experience…"/></label>
      <label className="editor-field"><span>Job description (optional)</span><textarea rows={4} value={job} onChange={e => setJob(e.target.value)} disabled={busy} placeholder="Paste the target role requirements…"/></label>
      <label className="editor-field"><span>Project details (optional)</span><textarea rows={3} value={project} onChange={e => setProject(e.target.value)} disabled={busy} placeholder="Describe your Java, Spring Boot or QA project…"/></label>
      <div className="code-actions"><small>AI-generated coaching is a draft. Verify every claim before using it in applications or interviews.</small><button className="export-button" onClick={run} disabled={busy}>{busy ? 'Preparing…' : 'Start career coach ↗'}</button></div>
    </div>
    {error && <p className="code-error" role="alert">{error}</p>}
    {result && <div className="code-result"><div className="panel-head"><b>Career coach result</b><button className="clear-tasks" type="button" onClick={() => navigator.clipboard?.writeText(result)}>Copy result</button></div><pre>{result}</pre></div>}
  </section>;
}
