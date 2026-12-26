import { useState } from 'react';

const stacks = [
  { value: 'Java + Spring Boot', label: 'Java + Spring Boot' },
  { value: 'Python + FastAPI', label: 'Python + FastAPI' },
  { value: 'Python + Django', label: 'Python + Django' },
  { value: 'React + Node.js + Express', label: 'React + Node.js + Express' },
  { value: 'React + Spring Boot', label: 'React + Spring Boot' },
  { value: 'Angular + Spring Boot', label: 'Angular + Spring Boot' },
  { value: 'Python automation project', label: 'Python automation project' }
];
const types = ['REST API', 'Full-stack web application', 'Microservices', 'CLI application', 'Automation / testing framework'];
const templates = [
  { name: 'Employee Management', stack: 'Java + Spring Boot', type: 'REST API', features: 'CRUD, validation, pagination, exception handling, MySQL, Swagger, unit tests' },
  { name: 'AI Document Assistant', stack: 'Python + FastAPI', type: 'REST API', features: 'document upload, text extraction, question answering interface, input validation, tests' },
  { name: 'E-commerce Starter', stack: 'React + Spring Boot', type: 'Full-stack web application', features: 'product catalogue, cart, order workflow, REST APIs, database, role-based access' },
  { name: 'API Automation Framework', stack: 'Python automation project', type: 'Automation / testing framework', features: 'reusable API client, positive and negative tests, environment config, HTML report, CI workflow' }
];

export default function ProjectGenerator() {
  const [provider, setProvider] = useState('ollama');
  const [name, setName] = useState('Employee Management System');
  const [stack, setStack] = useState(stacks[0].value);
  const [type, setType] = useState(types[0]);
  const [features, setFeatures] = useState('CRUD, validation, database integration, logging, unit tests, API documentation');
  const [extra, setExtra] = useState('Include README, .gitignore, environment example, Dockerfile and clear local run instructions.');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  function useTemplate(template: typeof templates[number]) {
    setName(template.name); setStack(template.stack); setType(template.type); setFeatures(template.features);
    setResult(''); setError('');
  }

  async function generate() {
    if (!name.trim() || !features.trim() || busy) return;
    const prompt = [
      'Act as a senior software architect and practical starter-project generator.',
      'Create a detailed, beginner-friendly project scaffold specification. Do not claim files were created or code was executed.',
      'Project name: ' + name.trim(),
      'Technology stack: ' + stack,
      'Project type: ' + type,
      'Required features: ' + features.trim(),
      'Additional requirements: ' + extra.trim(),
      'Return these sections in order: 1) project overview and assumptions, 2) architecture and request/data flow, 3) complete folder tree, 4) key starter files with relative paths and code blocks, 5) dependencies and versions (use stable compatible versions; flag uncertainty), 6) database schema/API routes where relevant, 7) tests and sample test cases, 8) setup and run commands, 9) security and configuration checklist, 10) next implementation steps.',
      'Keep the first implementation minimal but coherent. Use environment variables for secrets, safe input validation, error handling, and tests. Never include real credentials. For a testing framework, include sample tests and explain how to run them. If the answer is too long, prioritize a complete runnable vertical slice and clearly list remaining files.'
    ].join('\n\n');
    setBusy(true); setError(''); setResult('Generating project architecture and starter scaffold…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unexpected request error.'); setResult('');
    } finally { setBusy(false); }
  }

  return <section className="project-generator panel" id="project-generator">
    <div className="section-head"><div><span className="eyebrow">BUILD YOUR NEXT IDEA</span><h2>Java & Python AI Project Generator</h2><p className="muted">Describe an app and get an architecture, folder tree, starter code, tests and run instructions.</p></div><span className="free-pill">AI SCAFFOLD</span></div>
    <div className="template-row"><span>Quick-start templates</span>{templates.map(template => <button key={template.name} className="clear-tasks" type="button" onClick={() => useTemplate(template)} disabled={busy}>{template.name}</button>)}</div>
    <div className="project-compose">
      <div className="code-options">
        <label className="editor-field"><span>AI provider</span><select value={provider} onChange={e => setProvider(e.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
        <label className="editor-field"><span>Technology stack</span><select value={stack} onChange={e => setStack(e.target.value)} disabled={busy}>{stacks.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
        <label className="editor-field"><span>Project type</span><select value={type} onChange={e => setType(e.target.value)} disabled={busy}>{types.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
      </div>
      <label className="editor-field"><span>Project name</span><input value={name} onChange={e => setName(e.target.value)} disabled={busy} placeholder="My project"/></label>
      <label className="editor-field"><span>Features and requirements</span><textarea rows={4} value={features} onChange={e => setFeatures(e.target.value)} disabled={busy} placeholder="Describe what your application should do…"/></label>
      <label className="editor-field"><span>Additional instructions</span><textarea rows={2} value={extra} onChange={e => setExtra(e.target.value)} disabled={busy}/></label>
      <div className="code-actions"><small>Uses your configured AI provider. Output is a scaffold plan and code text; it does not create repository files automatically.</small><button className="export-button" onClick={generate} disabled={busy || !name.trim() || !features.trim()}>{busy ? 'Generating…' : 'Generate project ↗'}</button></div>
    </div>
    {error && <p className="code-error" role="alert">{error}</p>}
    {result && <div className="code-result"><div className="panel-head"><b>Project scaffold</b><button className="clear-tasks" type="button" onClick={() => navigator.clipboard?.writeText(result)}>Copy scaffold</button></div><pre>{result}</pre></div>}
  </section>;
}
