import { useMemo, useState } from 'react';

const tracks = [
  { name: 'Linux fundamentals', group: 'Linux', level: 'Beginner', description: 'Navigate files, users, permissions, processes, packages and logs.', task: 'Create a command cheat sheet for pwd, ls, cd, find, grep, chmod, chown, ps, top, systemctl and journalctl. Explain safe practice examples.' },
  { name: 'Shell scripting', group: 'Linux', level: 'Intermediate', description: 'Automate repeatable administration tasks with Bash.', task: 'Write a defensive Bash script that checks disk usage, reports a threshold warning and logs its result. Explain quoting and error handling.' },
  { name: 'Linux networking', group: 'Linux', level: 'Intermediate', description: 'Understand IP addresses, DNS, ports, routes, SSH and firewall basics.', task: 'Create a troubleshooting checklist for a server that cannot reach an application endpoint. Include ip, ss, dig, curl and traceroute.' },
  { name: 'Git & GitHub', group: 'DevOps', level: 'Beginner', description: 'Track source changes, collaborate and manage branches and pull requests.', task: 'Teach a safe feature-branch workflow with clone, status, add, commit, push, pull request and conflict resolution.' },
  { name: 'Docker', group: 'DevOps', level: 'Beginner', description: 'Package applications and dependencies into portable containers.', task: 'Create a Dockerfile learning example for a Java Spring Boot app, explain multi-stage builds, non-root users and image size.' },
  { name: 'Kubernetes', group: 'DevOps', level: 'Advanced', description: 'Deploy and operate containerized applications using declarative resources.', task: 'Explain a Deployment, Pod, Service, ConfigMap, Secret and readiness/liveness probes with a safe local-lab exercise.' },
  { name: 'CI/CD pipelines', group: 'DevOps', level: 'Intermediate', description: 'Automate build, test, quality checks and release workflows.', task: 'Design a GitHub Actions pipeline for Maven tests, build artifacts and a gated deployment stage.' },
  { name: 'Jenkins', group: 'DevOps', level: 'Intermediate', description: 'Automate software delivery using pipelines and build agents.', task: 'Write a declarative Jenkinsfile outline for checkout, Maven test, package and artifact archiving.' },
  { name: 'Terraform', group: 'Infrastructure as Code', level: 'Advanced', description: 'Provision infrastructure from version-controlled declarative configuration.', task: 'Explain Terraform init, fmt, validate, plan and apply, state safety and destroy in a disposable lab.' },
  { name: 'Ansible', group: 'Infrastructure as Code', level: 'Intermediate', description: 'Automate configuration and repeatable server setup.', task: 'Create a simple Ansible playbook outline to install and configure Nginx on a test VM.' },
  { name: 'Prometheus & Grafana', group: 'Observability', level: 'Intermediate', description: 'Collect metrics and visualize service health and performance.', task: 'Design a dashboard for request rate, latency, error ratio, CPU and memory with alert thresholds.' },
  { name: 'Nginx', group: 'Networking', level: 'Beginner', description: 'Use a web server and reverse proxy for application traffic.', task: 'Explain a reverse-proxy configuration concept for a frontend and Spring Boot API, including TLS considerations.' }
];

export default function DevOpsLinux() {
  const [search, setSearch] = useState('');
  const [group, setGroup] = useState('All');
  const [selected, setSelected] = useState(tracks[0].name);
  const [provider, setProvider] = useState('ollama');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string[]>([]);
  const groups = ['All', ...Array.from(new Set(tracks.map(item => item.group)))];
  const filtered = useMemo(() => tracks.filter(item => (group === 'All' || item.group === group) && (item.name + item.group + item.description).toLowerCase().includes(search.toLowerCase())), [group, search]);
  const current = tracks.find(item => item.name === selected) ?? tracks[0];

  async function teach() {
    if (busy) return;
    const prompt = 'Act as a patient DevOps instructor. Teach this topic for a beginner: ' + current.name + '. ' + current.task + ' Provide concepts, prerequisites, safe step-by-step lab, commands or configuration examples, expected output, troubleshooting, cleanup and five interview questions with answers. Never claim commands were run.';
    setBusy(true); setError(''); setResult('Preparing your learning guide…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) { setError(err instanceof Error ? err.message : 'Unexpected request error.'); setResult(''); }
    finally { setBusy(false); }
  }

  return <section className="devops-learning panel" id="devops-learning">
    <div className="section-head"><div><span className="eyebrow">ENGINEERING SKILLS LAB</span><h2>DevOps & Linux Academy</h2><p className="muted">Learn command-line foundations, containers, CI/CD, infrastructure automation and observability.</p></div><span className="free-pill">LEARN MODE</span></div>
    <div className="aws-progress"><div><b>{done.length} / {tracks.length}</b><small> topics completed</small></div><div className="aws-progress-track"><span style={{ width: (done.length / tracks.length * 100) + '%' }}/></div></div>
    <div className="aws-toolbar"><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search Docker, Linux, Git, Terraform…"/><select value={group} onChange={e => setGroup(e.target.value)}>{groups.map(item => <option key={item}>{item}</option>)}</select></div>
    <div className="aws-layout"><div className="aws-service-list">{filtered.map(item => <button type="button" key={item.name} className={'aws-service' + (selected === item.name ? ' selected' : '')} onClick={() => { setSelected(item.name); setResult(''); setError(''); }}><span><b>{item.name}</b><small>{item.group} · {item.level}</small></span><span>{done.includes(item.name) ? '✓' : '›'}</span></button>)}{filtered.length === 0 && <p className="muted">No matching topic found.</p>}</div>
      <div className="aws-detail"><div className="aws-detail-head"><div><span className="eyebrow">{current.group.toUpperCase()} · {current.level.toUpperCase()}</span><h3>{current.name}</h3></div><button className="clear-tasks" onClick={() => setDone(old => old.includes(current.name) ? old.filter(x => x !== current.name) : [...old, current.name])}>{done.includes(current.name) ? 'Completed ✓' : 'Mark complete'}</button></div><p>{current.description}</p><div className="aws-exercise"><b>Learning outcome</b><p>{current.task}</p></div><label className="editor-field aws-provider"><span>AI provider</span><select value={provider} onChange={e => setProvider(e.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label><div className="aws-actions"><button className="export-button" onClick={teach} disabled={busy}>{busy ? 'Preparing…' : 'Generate learning guide ↗'}</button></div>{error && <p className="code-error" role="alert">{error}</p>}{result && <div className="code-result"><div className="panel-head"><b>Learning guide</b><button className="clear-tasks" onClick={() => navigator.clipboard?.writeText(result)}>Copy guide</button></div><pre>{result}</pre></div>}</div>
    </div><p className="aws-disclaimer">Learning mode only. Run commands only in your own local environment or authorized lab. Cloud and hosting services may incur charges.</p>
  </section>;
}
