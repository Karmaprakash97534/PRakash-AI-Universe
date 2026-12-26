import { useState } from 'react';

const testTypes = ['Functional testing', 'Regression testing', 'Smoke testing', 'Sanity testing', 'Negative testing', 'Boundary value analysis', 'API testing', 'UI testing'];
const outputs = [
  { value: 'manual', label: 'Manual test cases' },
  { value: 'selenium', label: 'Selenium Java automation' },
  { value: 'bug', label: 'Bug report' },
  { value: 'checklist', label: 'Test checklist' },
  { value: 'all', label: 'Complete QA pack' }
];

export default function TestingAssistant() {
  const [provider, setProvider] = useState('ollama');
  const [testType, setTestType] = useState('Functional testing');
  const [output, setOutput] = useState('manual');
  const [feature, setFeature] = useState('');
  const [details, setDetails] = useState('');
  const [result, setResult] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function generate() {
    if (!feature.trim() || busy) return;
    const format = outputs.find(item => item.value === output)?.label ?? 'Manual test cases';
    const prompt = [
      'Act as a senior QA engineer and produce practical, reviewable QA artifacts.',
      'Application feature: ' + feature.trim(),
      'Testing focus: ' + testType + '.',
      'Requested output: ' + format + '.',
      details.trim() ? 'Requirements, acceptance criteria, URL or additional context:\\n' + details.trim() : '',
      'For manual test cases use a table with Test Case ID, scenario, preconditions, steps, test data, expected result and priority. Include positive, negative and boundary scenarios where relevant.',
      'For Selenium Java automation provide maintainable Java code, Selenium WebDriver, clear locators/placeholders, waits, assertions and setup assumptions. Do not invent real application locators or claim the code was executed.',
      'For bug reports include title, environment, preconditions, reproducible steps, actual result, expected result, severity and priority. State assumptions and missing information explicitly.'
    ].filter(Boolean).join('\\n\\n');
    setBusy(true); setError(''); setResult('Generating QA artifacts…');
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
      setError(err instanceof Error ? err.message : 'Unexpected request error.');
      setResult('');
    } finally { setBusy(false); }
  }

  return <section className="testing-assistant panel" id="testing-assistant">
    <div className="section-head"><div><span className="eyebrow">QUALITY ENGINEERING WORKBENCH</span><h2>Manual Testing & Selenium Assistant</h2><p className="muted">Create test scenarios, QA checklists, bug reports and Selenium Java starter code.</p></div><span className="free-pill">AI POWERED</span></div>
    <div className="test-compose">
      <div className="test-options">
        <label className="editor-field"><span>AI provider</span><select value={provider} onChange={event => setProvider(event.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
        <label className="editor-field"><span>Testing type</span><select value={testType} onChange={event => setTestType(event.target.value)} disabled={busy}>{testTypes.map(item => <option key={item}>{item}</option>)}</select></label>
        <label className="editor-field"><span>Generate</span><select value={output} onChange={event => setOutput(event.target.value)} disabled={busy}>{outputs.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
      </div>
      <label className="editor-field"><span>Application feature / user flow</span><input value={feature} onChange={event => setFeature(event.target.value)} placeholder="Example: E-commerce login, add to cart and checkout" disabled={busy}/></label>
      <label className="editor-field"><span>Requirements and extra details (optional)</span><textarea rows={5} value={details} onChange={event => setDetails(event.target.value)} placeholder="Add acceptance criteria, test URL, sample data, API details or existing defects…" disabled={busy}/></label>
      <div className="test-actions"><small>Generated cases are drafts. Validate requirements and selectors against your application before use.</small><button className="export-button" onClick={generate} disabled={busy || !feature.trim()}>{busy ? 'Generating…' : 'Generate QA pack ↗'}</button></div>
    </div>
    {error && <p className="code-error" role="alert">{error}</p>}
    {result && <div className="code-result"><div className="panel-head"><b>QA assistant result</b><button className="clear-tasks" type="button" onClick={() => navigator.clipboard?.writeText(result)}>Copy result</button></div><pre>{result}</pre></div>}
  </section>;
}
