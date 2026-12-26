import { useState } from 'react';

const languages = ['Java', 'Python', 'JavaScript', 'TypeScript', 'C', 'C++', 'C#', 'Go', 'Rust', 'PHP', 'Ruby', 'Kotlin', 'Swift', 'Dart', 'R', 'Scala', 'Elixir', 'Clojure', 'Haskell', 'Lua', 'Perl', 'SQL', 'PL/SQL', 'GraphQL', 'HTML', 'CSS', 'Shell (Bash)', 'PowerShell', 'Solidity', 'YAML', 'JSON'];
const actions = [
  { value: 'generate', label: 'Generate code' },
  { value: 'explain', label: 'Explain code' },
  { value: 'debug', label: 'Debug code' },
  { value: 'tests', label: 'Create tests' }
];

export default function CodeAssistant() {
  const [provider, setProvider] = useState('ollama');
  const [language, setLanguage] = useState('Java');
  const [action, setAction] = useState('generate');
  const [request, setRequest] = useState('');
  const [source, setSource] = useState('');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function run() {
    if (!request.trim() || busy) return;
    const task = actions.find(item => item.value === action)?.label ?? 'Generate code';
    const prompt = [
      'Act as a careful senior software engineer.',
      'Programming language or format: ' + language + '.',
      'Task: ' + task + '.',
      'User request: ' + request.trim(),
      source.trim() ? 'Source code to work with:\n' + source.trim() : '',
      'Give a clear, practical answer. For code, include complete runnable examples where possible, explain assumptions, and mention how to run or test it. Never claim code was executed unless it actually was.'
    ].filter(Boolean).join('\n\n');
    setBusy(true); setError(''); setResult('Working on your coding request…');
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: prompt, provider, compare: false })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unexpected request error.';
      setError(message); setResult('');
    } finally {
      setBusy(false);
    }
  }

  return <section className="code-assistant panel" id="code-assistant">
    <div className="section-head"><div><span className="eyebrow">DEVELOPER WORKBENCH</span><h2>AI Code Assistant</h2><p className="muted">Generate · Explain · Debug · Test across 30+ languages and formats.</p></div><span className="free-pill">PROVIDER-POWERED</span></div>
    <div className="code-compose">
      <div className="code-options">
        <label className="editor-field"><span>AI provider</span><select value={provider} onChange={event => setProvider(event.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option><option value="github-copilot">GitHub Copilot (official SDK)</option></select></label>
        <label className="editor-field"><span>Language</span><select value={language} onChange={event => setLanguage(event.target.value)} disabled={busy}>{languages.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
        <label className="editor-field"><span>Action</span><select value={action} onChange={event => setAction(event.target.value)} disabled={busy}>{actions.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
      </div>
      <label className="editor-field"><span>What should the assistant do?</span><textarea rows={3} value={request} onChange={event => setRequest(event.target.value)} placeholder="Example: Create a Spring Boot REST API for employee CRUD with validation and exception handling." disabled={busy}/></label>
      <label className="editor-field"><span>Code input (optional for explain, debug and tests)</span><textarea className="code-input" rows={7} value={source} onChange={event => setSource(event.target.value)} placeholder="Paste your code here…" disabled={busy}/></label>
      <div className="code-actions"><small>Uses your configured AI provider. Review and test generated code before production use.</small><button className="export-button" onClick={run} disabled={busy || !request.trim()}>{busy ? 'Working…' : 'Run code assistant ↗'}</button></div>
    </div>
    {error && <p className="code-error" role="alert">{error}</p>}
    {result && <div className="code-result"><div className="panel-head"><b>Assistant result</b><button className="clear-tasks" type="button" onClick={() => navigator.clipboard?.writeText(result)}>Copy result</button></div><pre>{result}</pre></div>}
  </section>;
}
