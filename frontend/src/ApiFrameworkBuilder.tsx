import { useState } from 'react';

const frameworks = [
  { value: 'REST Assured + Java + TestNG', label: 'REST Assured + Java + TestNG' },
  { value: 'Playwright API + TypeScript', label: 'Playwright API + TypeScript' },
  { value: 'Pytest + Python + requests', label: 'Pytest + Python + requests' },
  { value: 'Postman collection (JSON)', label: 'Postman collection (JSON)' },
  { value: 'Cypress API + JavaScript', label: 'Cypress API + JavaScript' }
];
const authOptions = ['No authentication', 'Bearer token (use placeholder)', 'Basic authentication (use placeholder)', 'API key header (use placeholder)', 'OAuth 2.0 (document flow only)'];
const methods = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'];

export default function ApiFrameworkBuilder() {
  const [provider, setProvider] = useState('ollama');
  const [framework, setFramework] = useState(frameworks[0].value);
  const [baseUrl, setBaseUrl] = useState('https://api.example.com');
  const [endpoints, setEndpoints] = useState('GET /api/users\nPOST /api/users\nGET /api/users/{id}\nPUT /api/users/{id}\nDELETE /api/users/{id}');
  const [auth, setAuth] = useState(authOptions[1]);
  const [requirements, setRequirements] = useState('Positive and negative scenarios, status code checks, response schema validation, required-field validation, boundary values, reusable setup, environment configuration and readable reports.');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function generate() {
    if (!baseUrl.trim() || !endpoints.trim() || busy) return;
    const prompt = [
      'Act as a senior API test automation engineer. Generate a safe, maintainable API automation framework scaffold and test plan.',
      'Only target the API host and endpoints explicitly supplied by the user. Assume the user owns the API or has written permission to test it. Do not suggest scanning, load testing, destructive actions against production, bypassing authentication, or credential attacks.',
      'Framework: ' + framework,
      'Base URL: ' + baseUrl.trim(),
      'Endpoint definitions (method and path):\n' + endpoints.trim(),
      'Authentication approach: ' + auth + '. Use placeholders and environment variables only; never invent or expose real secrets.',
      'Requirements: ' + requirements.trim(),
      'Return: 1) assumptions and safe scope, 2) project folder tree, 3) dependencies and setup, 4) configuration using environment variables, 5) reusable API client/fixtures, 6) representative tests for every supplied endpoint including positive, negative, validation and boundary cases where appropriate, 7) assertions for status, headers and response body/schema, 8) command to run tests, 9) CI workflow example, 10) reporting and maintenance guidance.',
      'For Postman, provide a valid collection JSON with variables and placeholder tokens. For code frameworks, include key source files with paths and code blocks. Do not claim requests were executed or the target was tested. Clearly flag destructive endpoints such as DELETE and use isolated test data.'
    ].join('\n\n');
    setBusy(true); setError(''); setResult('Designing API tests and automation framework…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unexpected request error.'); setResult('');
    } finally { setBusy(false); }
  }

  return <section className="api-builder panel" id="api-framework-builder">
    <div className="section-head"><div><span className="eyebrow">QUALITY ENGINEERING WORKBENCH</span><h2>API Testing & Automation Builder</h2><p className="muted">Create API test plans, reusable framework scaffolds, sample assertions and CI templates.</p></div><span className="free-pill">AI-POWERED</span></div>
    <div className="api-compose">
      <div className="code-options">
        <label className="editor-field"><span>AI provider</span><select value={provider} onChange={e => setProvider(e.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
        <label className="editor-field"><span>Framework</span><select value={framework} onChange={e => setFramework(e.target.value)} disabled={busy}>{frameworks.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
        <label className="editor-field"><span>Authentication</span><select value={auth} onChange={e => setAuth(e.target.value)} disabled={busy}>{authOptions.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
      </div>
      <label className="editor-field"><span>Authorized API base URL</span><input value={baseUrl} onChange={e => setBaseUrl(e.target.value)} disabled={busy} placeholder="https://api.your-domain.test"/></label>
      <label className="editor-field"><span>Endpoints (one per line: METHOD /path)</span><textarea rows={6} value={endpoints} onChange={e => setEndpoints(e.target.value)} disabled={busy} placeholder={'GET /api/items\nPOST /api/items\nGET /api/items/{id}'}/></label>
      <label className="editor-field"><span>Test requirements</span><textarea rows={3} value={requirements} onChange={e => setRequirements(e.target.value)} disabled={busy}/></label>
      <div className="code-actions"><small>Scaffold generation only: no API requests are sent to the URL. Use test environments and authorized data.</small><button className="export-button" onClick={generate} disabled={busy || !baseUrl.trim() || !endpoints.trim()}>{busy ? 'Generating…' : 'Build API framework ↗'}</button></div>
    </div>
    {error && <p className="code-error" role="alert">{error}</p>}
    {result && <div className="code-result"><div className="panel-head"><b>API framework scaffold</b><button className="clear-tasks" type="button" onClick={() => navigator.clipboard?.writeText(result)}>Copy scaffold</button></div><pre>{result}</pre></div>}
    <p className="safety">Use only APIs you own or are explicitly authorized to test. Keep tokens in environment variables and never commit secrets.</p>
  </section>;
}
