import { useEffect, useMemo, useState } from 'react';

type ResearchEntry = {
  id: number;
  createdAt: string;
  role: string;
  companyType: string;
  workflow: string;
  pain: string;
  frequency: string;
  currentTools: string;
  willingness: string;
  notes: string;
};
const STORAGE_KEY = 'prakash-ai-customer-research';
const MAX_ENTRIES = 50;

function readEntries(): ResearchEntry[] {
  try {
    const value = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '[]');
    if (!Array.isArray(value)) return [];
    return value.filter((item): item is ResearchEntry => item && typeof item.id === 'number'
      && typeof item.createdAt === 'string' && typeof item.role === 'string'
      && typeof item.companyType === 'string' && typeof item.workflow === 'string'
      && typeof item.pain === 'string' && typeof item.frequency === 'string'
      && typeof item.currentTools === 'string' && typeof item.willingness === 'string'
      && typeof item.notes === 'string').slice(0, MAX_ENTRIES);
  } catch { return []; }
}

const emptyForm = {
  role: 'Software tester / QA',
  companyType: 'Small software company / agency',
  workflow: '',
  pain: '',
  frequency: 'Daily',
  currentTools: '',
  willingness: 'Maybe — wants to see a demo',
  notes: ''
};

export default function CustomerResearch() {
  const [entries, setEntries] = useState<ResearchEntry[]>(readEntries);
  const [form, setForm] = useState(emptyForm);
  const [notice, setNotice] = useState('');
  const [storageAvailable, setStorageAvailable] = useState(true);

  useEffect(() => {
    try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(entries.slice(0, MAX_ENTRIES))); }
    catch { setStorageAvailable(false); }
  }, [entries]);

  const repeatedPainPoints = useMemo(() => {
    const counts = new Map<string, number>();
    entries.forEach(entry => {
      const key = entry.pain.trim().toLowerCase();
      if (key) counts.set(key, (counts.get(key) || 0) + 1);
    });
    return [...counts.entries()].filter(([, count]) => count > 1).sort((a, b) => b[1] - a[1]).slice(0, 3);
  }, [entries]);

  function saveEntry(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form.workflow.trim() || !form.pain.trim()) {
      setNotice('Please record the current workflow and the biggest problem before saving.');
      return;
    }
    const entry: ResearchEntry = { ...form, id: Date.now(), createdAt: new Date().toISOString() };
    setEntries(current => [entry, ...current].slice(0, MAX_ENTRIES));
    setForm(emptyForm);
    setNotice('Interview note saved in this browser only. Export a backup before changing devices.');
  }

  function exportEntries() {
    const blob = new Blob([JSON.stringify({ app: 'PRakash AI Universe', type: 'customer-research', exportedAt: new Date().toISOString(), entries }, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a'); link.href = url; link.download = 'prakash-ai-customer-research.json'; link.click(); URL.revokeObjectURL(url);
    setNotice('Research notes exported as JSON.');
  }

  function exportCsv() {
    const columns: (keyof ResearchEntry)[] = ['createdAt', 'role', 'companyType', 'workflow', 'pain', 'frequency', 'currentTools', 'willingness', 'notes'];
    const quote = (value: string | number) => '"' + String(value).replace(/"/g, '""') + '"';
    const rows = [columns.join(','), ...entries.map(entry => columns.map(column => quote(entry[column])).join(','))];
    const blob = new Blob(['\uFEFF' + rows.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a'); link.href = url; link.download = 'prakash-ai-customer-research.csv'; link.click(); URL.revokeObjectURL(url);
    setNotice('Research notes exported as CSV.');
  }

  function deleteEntry(id: number) {
    setEntries(current => current.filter(entry => entry.id !== id));
    setNotice('Interview note deleted from this browser.');
  }

  function clearEntries() {
    if (!window.confirm('Delete all customer research notes saved in this browser? Export a backup first if needed.')) return;
    setEntries([]);
    setNotice('All local research notes deleted.');
  }

  return <section className="customer-research panel" id="customer-research">
    <div className="section-head"><div><span className="eyebrow">STARTUP VALIDATION</span><h2>Customer Research Hub</h2><p className="muted">Capture discovery interviews and look for repeated problems before building more features.</p></div><span className="free-pill">LOCAL NOTEBOOK</span></div>
    <div className="research-notice" role="note"><b>Privacy and storage:</b> Notes stay in this browser's local storage. They are not sent to the founder or synced to a server. Do not enter names, phone numbers, passwords, API keys, customer code or confidential company information. Ask permission before recording feedback.</div>
    <form className="research-form" onSubmit={saveEntry}>
      <div className="research-fields">
        <label className="editor-field"><span>Person's role</span><select value={form.role} onChange={event => setForm(current => ({ ...current, role: event.target.value }))}><option>Software tester / QA</option><option>Software developer</option><option>Founder / business owner</option><option>Freelancer / consultant</option><option>Engineering manager</option><option>Other</option></select></label>
        <label className="editor-field"><span>Organization type</span><select value={form.companyType} onChange={event => setForm(current => ({ ...current, companyType: event.target.value }))}><option>Small software company / agency</option><option>Startup / product team</option><option>Freelancer</option><option>Non-technical small business</option><option>Student / learner</option><option>Other</option></select></label>
        <label className="editor-field"><span>How do they do this work today? *</span><textarea rows={3} value={form.workflow} onChange={event => setForm(current => ({ ...current, workflow: event.target.value }))} placeholder="Example: writes test cases in spreadsheets and runs API checks manually."/></label>
        <label className="editor-field"><span>Biggest time-consuming problem *</span><textarea rows={3} value={form.pain} onChange={event => setForm(current => ({ ...current, pain: event.target.value }))} placeholder="Capture their words; avoid adding your own assumptions."/></label>
        <label className="editor-field"><span>How often does this happen?</span><select value={form.frequency} onChange={event => setForm(current => ({ ...current, frequency: event.target.value }))}><option>Daily</option><option>Several times a week</option><option>Weekly</option><option>Monthly</option><option>Rarely</option></select></label>
        <label className="editor-field"><span>Tools they currently use</span><input value={form.currentTools} onChange={event => setForm(current => ({ ...current, currentTools: event.target.value }))} placeholder="Example: Jira, Postman, Selenium, Excel"/></label>
        <label className="editor-field"><span>Would they try a prototype?</span><select value={form.willingness} onChange={event => setForm(current => ({ ...current, willingness: event.target.value }))}><option>Yes — agrees to test</option><option>Maybe — wants to see a demo</option><option>No — not interested</option><option>Already uses another solution</option></select></label>
        <label className="editor-field"><span>Other notes (no sensitive data)</span><textarea rows={3} value={form.notes} onChange={event => setForm(current => ({ ...current, notes: event.target.value }))} placeholder="Objections, requested features, next step…"/></label>
      </div>
      <div className="research-actions"><small>* Required fields. Save only after the conversation and with permission.</small><button className="export-button" type="submit">Save interview note</button></div>
    </form>
    {notice && <p className="editor-message" role="status">{notice}</p>}
    {!storageAvailable && <p className="research-warning" role="alert">Browser storage is unavailable. Notes may not persist after this page closes.</p>}
    <div className="research-summary">
      <article><small>INTERVIEWS LOGGED</small><b>{entries.length} / {MAX_ENTRIES}</b></article>
      <article><small>AGREED TO TEST</small><b>{entries.filter(entry => entry.willingness.startsWith('Yes')).length}</b></article>
      <article><small>REPEATED PAIN POINTS</small><b>{repeatedPainPoints.length}</b></article>
    </div>
    {repeatedPainPoints.length > 0 && <div className="research-repeats"><b>Repeated pain points to investigate</b>{repeatedPainPoints.map(([pain, count]) => <p key={pain}>{count} mentions · {pain}</p>)}</div>}
    <div className="research-actions research-export"><span className="muted">{entries.length} notes stored locally · Maximum 50</span><div><button type="button" className="clear-tasks" onClick={exportEntries} disabled={!entries.length}>Export JSON</button><button type="button" className="clear-tasks" onClick={exportCsv} disabled={!entries.length}>Export CSV</button><button type="button" className="clear-tasks" onClick={clearEntries} disabled={!entries.length}>Clear all</button></div></div>
    <div className="research-list">{entries.map(entry => <article className="research-entry" key={entry.id}><div className="research-entry-head"><b>{entry.role} · {entry.companyType}</b><small>{new Date(entry.createdAt).toLocaleDateString()}</small></div><p><strong>Workflow:</strong> {entry.workflow}</p><p><strong>Main problem:</strong> {entry.pain}</p><p><strong>Frequency:</strong> {entry.frequency} · <strong>Prototype:</strong> {entry.willingness}</p>{entry.currentTools && <p><strong>Tools:</strong> {entry.currentTools}</p>}{entry.notes && <p><strong>Notes:</strong> {entry.notes}</p>}<button type="button" className="clear-tasks" onClick={() => deleteEntry(entry.id)}>Delete note</button></article>)}</div>
    {!entries.length && <p className="muted">No interviews recorded yet. Start with one short conversation; do not pitch before understanding the problem.</p>}
  </section>;
}
