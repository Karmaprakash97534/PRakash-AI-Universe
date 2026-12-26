import { useMemo, useState } from 'react';

const labs = [
  { name: 'Cybersecurity foundations', group: 'Foundations', level: 'Beginner', description: 'Understand assets, threats, vulnerabilities, risk, defense in depth and responsible disclosure.', task: 'Explain confidentiality, integrity, availability, threat versus vulnerability, risk assessment and responsible disclosure. Give a small home-lab asset inventory exercise.' },
  { name: 'Linux security basics', group: 'System defense', level: 'Beginner', description: 'Review users, groups, permissions, updates, services and audit logs on a system you own.', task: 'Create a defensive Linux hardening checklist covering least privilege, updates, SSH key hygiene, firewall defaults, service review and log monitoring. Include safe read-only commands.' },
  { name: 'Nmap in an authorized lab', group: 'Network defense', level: 'Intermediate', description: 'Learn host discovery and service inventory only on localhost or a deliberately vulnerable lab network you control.', task: 'Teach Nmap concepts using localhost or an explicitly owned isolated lab target only. Explain what host discovery and service inventory mean, how to interpret results defensively, and why written authorization and scope are required. Do not provide stealth, evasion, exploitation or public-target scanning instructions.' },
  { name: 'Wireshark traffic analysis', group: 'Network defense', level: 'Intermediate', description: 'Inspect a sample capture or your own lab traffic to understand DNS, TCP, TLS and HTTP metadata.', task: 'Teach Wireshark using a sample capture or traffic generated on the learner’s own device. Explain display filters for DNS, TCP handshakes and TLS metadata, privacy precautions, and a troubleshooting exercise.' },
  { name: 'Burp Suite Community', group: 'Web security', level: 'Intermediate', description: 'Learn proxy concepts and inspect requests in a deliberately vulnerable local training app.', task: 'Explain Burp Proxy, HTTP history, Repeater and request/response anatomy using a local intentionally vulnerable training application. Keep testing in scope and avoid instructions for attacking real services.' },
  { name: 'OWASP Top 10', group: 'Web security', level: 'Beginner', description: 'Recognize common web application risk categories and practical prevention controls.', task: 'Explain the current OWASP Top 10 concepts at a high level, with defensive coding examples, validation strategies and a secure code review checklist. Avoid exploit payloads.' },
  { name: 'Secure Java & Spring Boot', group: 'Application security', level: 'Intermediate', description: 'Apply secure defaults to authentication, authorization, validation, secrets and error handling.', task: 'Create a Java Spring Boot secure coding checklist covering validation, parameterized persistence, authorization checks, password hashing concepts, secret management, safe logging, dependency updates and security tests.' },
  { name: 'Web security testing plan', group: 'Application security', level: 'Intermediate', description: 'Build a permission-based test plan for an application you own or are authorized to assess.', task: 'Generate a safe web application security test plan with scope, authorization, test accounts, backup, non-destructive checks, evidence handling, severity triage and remediation verification.' },
  { name: 'Incident response basics', group: 'Blue team', level: 'Beginner', description: 'Practice preparation, identification, containment, recovery and lessons learned.', task: 'Create a tabletop incident response exercise for a fictional compromised test account. Include evidence preservation, escalation, containment, recovery and a post-incident review.' },
  { name: 'Vulnerability management', group: 'Blue team', level: 'Intermediate', description: 'Prioritize findings by exposure, impact, exploitability and business context.', task: 'Teach a defensive vulnerability management workflow: asset inventory, approved scanning, validation, risk-based prioritization, remediation owner, retest and reporting.' }
];

export default function CybersecurityLab() {
  const [search, setSearch] = useState('');
  const [group, setGroup] = useState('All');
  const [selected, setSelected] = useState(labs[0].name);
  const [provider, setProvider] = useState('ollama');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string[]>([]);
  const groups = ['All', ...Array.from(new Set(labs.map(item => item.group)))];
  const filtered = useMemo(() => labs.filter(item => (group === 'All' || item.group === group) && (item.name + item.group + item.description).toLowerCase().includes(search.toLowerCase())), [group, search]);
  const current = labs.find(item => item.name === selected) ?? labs[0];

  async function teach() {
    if (busy) return;
    const prompt = 'Act as a defensive cybersecurity instructor. Teach this topic for a beginner: ' + current.name + '. ' + current.task + ' Provide concepts, prerequisites, explicit authorization and scope checks, safe step-by-step lab, expected observations, defensive interpretation, remediation, cleanup and five interview questions with answers. Never claim commands were run. Do not provide instructions for unauthorized access, stealth, credential theft, persistence, malware or exploitation of real targets.';
    setBusy(true); setError(''); setResult('Preparing your defensive security learning guide…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) { setError(err instanceof Error ? err.message : 'Unexpected request error.'); setResult(''); }
    finally { setBusy(false); }
  }

  return <section className="cyber-lab panel" id="cybersecurity-lab">
    <div className="section-head"><div><span className="eyebrow">DEFENSIVE SECURITY ACADEMY</span><h2>Cybersecurity Learning Lab</h2><p className="muted">Learn security fundamentals, web defense, network analysis and incident response in authorized labs.</p></div><span className="free-pill">SAFE LEARN MODE</span></div>
    <div className="aws-progress"><div><b>{done.length} / {labs.length}</b><small> topics completed</small></div><div className="aws-progress-track"><span style={{ width: (done.length / labs.length * 100) + '%' }}/></div></div>
    <div className="aws-toolbar"><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search OWASP, Wireshark, Linux security…"/><select value={group} onChange={e => setGroup(e.target.value)}>{groups.map(item => <option key={item}>{item}</option>)}</select></div>
    <div className="aws-layout"><div className="aws-service-list">{filtered.map(item => <button type="button" key={item.name} className={'aws-service' + (selected === item.name ? ' selected' : '')} onClick={() => { setSelected(item.name); setResult(''); setError(''); }}><span><b>{item.name}</b><small>{item.group} · {item.level}</small></span><span>{done.includes(item.name) ? '✓' : '›'}</span></button>)}{filtered.length === 0 && <p className="muted">No matching topic found.</p>}</div>
      <div className="aws-detail"><div className="aws-detail-head"><div><span className="eyebrow">{current.group.toUpperCase()} · {current.level.toUpperCase()}</span><h3>{current.name}</h3></div><button className="clear-tasks" onClick={() => setDone(old => old.includes(current.name) ? old.filter(x => x !== current.name) : [...old, current.name])}>{done.includes(current.name) ? 'Completed ✓' : 'Mark complete'}</button></div><p>{current.description}</p><div className="aws-exercise"><b>Safe learning exercise</b><p>{current.task}</p></div><label className="editor-field aws-provider"><span>AI provider</span><select value={provider} onChange={e => setProvider(e.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label><div className="aws-actions"><button className="export-button" onClick={teach} disabled={busy}>{busy ? 'Preparing…' : 'Generate safe learning guide ↗'}</button></div>{error && <p className="code-error" role="alert">{error}</p>}{result && <div className="code-result"><div className="panel-head"><b>Defensive learning guide</b><button className="clear-tasks" onClick={() => navigator.clipboard?.writeText(result)}>Copy guide</button></div><pre>{result}</pre></div>}</div>
    </div><p className="aws-disclaimer">Use tools only on systems you own or have explicit permission to test. Keep practice isolated, non-destructive and within the written scope. This module is a learning guide, not a scanner or penetration-testing engine.</p>
  </section>;
}
