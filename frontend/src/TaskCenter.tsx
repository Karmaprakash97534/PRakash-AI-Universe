import { useEffect, useRef, useState } from 'react';

type TaskStatus = 'Queued' | 'Running' | 'Completed' | 'Failed' | 'Cancelled';
type TaskItem = { id: number; prompt: string; status: TaskStatus; answer: string; provider: string; createdAt: string };
const HISTORY_KEY = 'prakash-ai-task-history';
const MAX_HISTORY = 30;

function readHistory(): TaskItem[] {
  try {
    const value = JSON.parse(window.localStorage.getItem(HISTORY_KEY) || '[]');
    if (!Array.isArray(value)) return [];
    return value.filter((item): item is TaskItem => item && typeof item.id === 'number'
      && typeof item.prompt === 'string' && ['Queued', 'Running', 'Completed', 'Failed', 'Cancelled'].includes(item.status)
      && typeof item.answer === 'string' && typeof item.provider === 'string' && typeof item.createdAt === 'string')
      .map(item => item.status === 'Running' || item.status === 'Queued' ? { ...item, status: 'Failed' as TaskStatus, answer: 'The page was refreshed before this task finished. Retry it to run again.' } : item)
      .slice(0, MAX_HISTORY);
  } catch { return []; }
}

export default function TaskCenter() {
  const [draft, setDraft] = useState('');
  const [provider, setProvider] = useState('ollama');
  const [tasks, setTasks] = useState<TaskItem[]>(readHistory);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [filter, setFilter] = useState<'All' | TaskStatus>('All');
  const [batchProgress, setBatchProgress] = useState({ total: 0, finished: 0 });
  const controllers = useRef(new Map<number, AbortController>());
  const pausedRef = useRef(false);
  const batchCancelledRef = useRef(false);
  const batchIdsRef = useRef<Set<number>>(new Set());
  const resumeWaiters = useRef<Array<() => void>>([]);
  const [paused, setPaused] = useState(false);
  const progressPercent = batchProgress.total ? Math.round(batchProgress.finished / batchProgress.total * 100) : 0;
  const visibleTasks = tasks.filter(task => filter === 'All' || task.status === filter);

  useEffect(() => {
    try { window.localStorage.setItem(HISTORY_KEY, JSON.stringify(tasks.slice(0, MAX_HISTORY))); }
    catch { setNotice('Browser storage is unavailable; task history will not persist after refresh.'); }
  }, [tasks]);

  async function requestAnswer(prompt: string, selectedProvider: string, signal?: AbortSignal): Promise<string> {
    const response = await fetch('/api/chat', {
      method: 'POST',
      signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: prompt, provider: selectedProvider, compare: false })
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.message || data.error || 'Provider request failed.');
    return data.answer ?? data.message ?? 'No text response.';
  }

  function pauseBatch() {
    pausedRef.current = true;
    setPaused(true);
    setNotice('Batch paused. Running requests will finish; queued tasks will wait.');
  }

  function resumeBatch() {
    pausedRef.current = false;
    setPaused(false);
    resumeWaiters.current.splice(0).forEach(resolve => resolve());
    setNotice('Batch resumed.');
  }

  async function waitWhilePaused() {
    while (pausedRef.current && !batchCancelledRef.current) await new Promise<void>(resolve => resumeWaiters.current.push(resolve));
  }

  function cancelBatch() {
    batchCancelledRef.current = true;
    pausedRef.current = false;
    setPaused(false);
    resumeWaiters.current.splice(0).forEach(resolve => resolve());
    controllers.current.forEach(controller => controller.abort());
    const queuedIds = new Set(tasks.filter(task => batchIdsRef.current.has(task.id) && task.status === 'Queued').map(task => task.id));
    setTasks(current => current.map(task => queuedIds.has(task.id)
      ? { ...task, status: 'Cancelled', answer: 'Task cancelled as part of the batch.' }
      : task));
    if (queuedIds.size) setBatchProgress(current => ({ ...current, finished: Math.min(current.total, current.finished + queuedIds.size) }));
    setNotice('Batch cancellation requested. Active requests are stopping; queued tasks were cancelled.');
  }

  async function runTasks() {
    const prompts = draft.split(/\r?\n/).map(value => value.trim()).filter(Boolean).slice(0, 10);
    if (!prompts.length || busy) return;
    const now = Date.now();
    const batch = prompts.map((prompt, index): TaskItem => ({
      id: now + index, prompt, status: 'Queued', answer: '', provider, createdAt: new Date().toISOString()
    }));
    setTasks(current => [...batch, ...current].slice(0, MAX_HISTORY));
    setDraft('');
    setNotice('');
    setBusy(true);
    batchCancelledRef.current = false;
    batchIdsRef.current = new Set(batch.map(task => task.id));
    pausedRef.current = false;
    setPaused(false);
    setBatchProgress({ total: batch.length, finished: 0 });
    let nextIndex = 0;
    async function worker() {
      while (!batchCancelledRef.current && nextIndex < batch.length) {
        await waitWhilePaused();
        if (batchCancelledRef.current || nextIndex >= batch.length) break;
        const task = batch[nextIndex++];
        const controller = new AbortController();
        controllers.current.set(task.id, controller);
        setTasks(current => current.map(item => item.id === task.id ? { ...item, status: 'Running' } : item));
        try {
          const answer = await requestAnswer(task.prompt, task.provider, controller.signal);
          setTasks(current => current.map(item => item.id === task.id ? { ...item, status: 'Completed', answer } : item));
        } catch (error) {
          setTasks(current => current.map(item => item.id === task.id
            ? { ...item, status: controller.signal.aborted ? 'Cancelled' : 'Failed', answer: controller.signal.aborted ? 'Task cancelled by user.' : error instanceof Error ? error.message : 'Unexpected task error.' }
            : item));
        } finally {
          controllers.current.delete(task.id);
          setBatchProgress(current => ({ ...current, finished: Math.min(current.total, current.finished + 1) }));
        }
      }
    }
    await Promise.all(Array.from({ length: Math.min(3, batch.length) }, () => worker()));
    pausedRef.current = false;
    setPaused(false);
    batchIdsRef.current.clear();
    setBusy(false);
  }

  async function retryTask(task: TaskItem) {
    if (busy) return;
    setBusy(true);
    batchCancelledRef.current = false;
    batchIdsRef.current = new Set([task.id]);
    setBatchProgress({ total: 1, finished: 0 });
    const controller = new AbortController();
    controllers.current.set(task.id, controller);
    setTasks(current => current.map(item => item.id === task.id ? { ...item, status: 'Running', answer: '' } : item));
    try {
      const answer = await requestAnswer(task.prompt, task.provider, controller.signal);
      setTasks(current => current.map(item => item.id === task.id ? { ...item, status: 'Completed', answer } : item));
    } catch (error) {
      setTasks(current => current.map(item => item.id === task.id
        ? { ...item, status: controller.signal.aborted ? 'Cancelled' : 'Failed', answer: controller.signal.aborted ? 'Task cancelled by user.' : error instanceof Error ? error.message : 'Unexpected task error.' }
        : item));
    } finally {
      controllers.current.delete(task.id);
      setBatchProgress({ total: 1, finished: 1 });
      batchIdsRef.current.clear();
      setBusy(false);
    }
  }

  function cancelTask(task: TaskItem) {
    controllers.current.get(task.id)?.abort();
    setNotice('Cancellation requested for the selected task.');
  }

  function exportHistory() {
    const rows = tasks.map(task => ({ id: task.id, createdAt: task.createdAt, provider: task.provider, status: task.status, prompt: task.prompt, answer: task.answer }));
    const blob = new Blob([JSON.stringify({ app: 'PRakash AI Universe', exportedAt: new Date().toISOString(), tasks: rows }, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a'); link.href = url; link.download = 'prakash-ai-task-history.json'; link.click(); URL.revokeObjectURL(url);
    setNotice('Task history exported as JSON.');
  }

  function exportCsv() {
    const columns = ['id', 'createdAt', 'provider', 'status', 'prompt', 'answer'] as const;
    const quote = (value: string | number) => `"${String(value).replace(/"/g, '""')}"`;
    const rows = [columns.join(','), ...tasks.map(task => columns.map(column => quote(task[column])).join(','))];
    const blob = new Blob([`\uFEFF${rows.join('\r\n')}`], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a'); link.href = url; link.download = 'prakash-ai-task-history.csv'; link.click(); URL.revokeObjectURL(url);
    setNotice('Task history exported as CSV.');
  }

  async function importHistory(file?: File) {
    if (!file) return;
    try {
      if (file.size > 1024 * 1024) throw new Error('Backup file must be 1 MB or smaller.');
      const parsed = JSON.parse(await file.text());
      if (parsed?.app !== 'PRakash AI Universe' || !Array.isArray(parsed.tasks)) throw new Error('This is not a valid PRakash AI Universe task backup.');
      const imported: TaskItem[] = parsed.tasks.filter((item: unknown): item is TaskItem => {
        if (!item || typeof item !== 'object') return false;
        const task = item as Partial<TaskItem>;
        return typeof task.id === 'number' && typeof task.prompt === 'string'
          && ['Queued', 'Running', 'Completed', 'Failed', 'Cancelled'].includes(task.status || '')
          && typeof task.answer === 'string' && typeof task.provider === 'string' && typeof task.createdAt === 'string';
      }).map((task: TaskItem) => task.status === 'Running' || task.status === 'Queued'
        ? { ...task, status: 'Failed' as TaskStatus, answer: 'Imported from backup; retry this task to run it again.' }
        : task);
      if (!imported.length) throw new Error('No valid tasks were found in this backup.');
      setTasks(current => [...imported, ...current.filter(existing => !imported.some(item => item.id === existing.id))].slice(0, MAX_HISTORY));
      setNotice(`Imported ${Math.min(imported.length, MAX_HISTORY)} task records. Latest 30 are retained.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Could not import this backup.');
    }
  }

  function copyResult(answer: string) {
    void navigator.clipboard?.writeText(answer).then(() => setNotice('Result copied.')).catch(() => setNotice('Could not copy automatically; select the result text to copy.'));
  }

  return <section className="task-center panel" id="task-center">
    <div className="section-head"><div><span className="eyebrow">PARALLEL WORKSPACE</span><h2>Task Center</h2><p className="muted">Submit up to 10 prompts; 3 run at once and the rest wait in the queue.</p></div><span className="free-pill">MULTI-TASK</span></div>
    <div className="task-compose">
      <label className="editor-field"><span>AI provider</span><select value={provider} onChange={event => setProvider(event.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
      <label className="editor-field"><span>Tasks (one prompt per line)</span><textarea value={draft} onChange={event => setDraft(event.target.value)} placeholder={'Explain Java interfaces with an example\nCreate 5 Selenium test cases for login\nReview this REST API design'} rows={5} disabled={busy}/></label>
      <div className="task-actions"><small>Up to 10 prompts per batch · Maximum 3 active requests · History saved in this browser (30 items).</small><div><label className="clear-tasks task-import-label">Import JSON<input type="file" accept="application/json,.json" onChange={event => { void importHistory(event.target.files?.[0]); event.currentTarget.value = ''; }} disabled={busy} /></label> <button className="clear-tasks" type="button" onClick={exportHistory} disabled={tasks.length === 0}>Export JSON</button> <button className="clear-tasks" type="button" onClick={exportCsv} disabled={tasks.length === 0}>Export CSV</button> <button className="clear-tasks" type="button" onClick={() => { setTasks([]); setNotice('Task history cleared from this browser.'); }} disabled={busy || tasks.length === 0}>Clear history</button> {busy && <><button className="clear-tasks" type="button" onClick={paused ? resumeBatch : pauseBatch}>{paused ? 'Resume batch' : 'Pause batch'}</button><button className="clear-tasks" type="button" onClick={cancelBatch}>Cancel batch</button></>} <button className="export-button" onClick={runTasks} disabled={busy || !draft.trim()}>{busy ? paused ? 'Batch paused' : 'Running tasks…' : 'Run task batch ↗'}</button></div></div>
    </div>
    {notice && <p className="task-notice" role="status">{notice}</p>}
    {batchProgress.total > 0 && <div className="task-progress" aria-live="polite"><div className="task-progress-label"><span>{busy ? 'Batch progress' : 'Last batch'}</span><b>{batchProgress.finished}/{batchProgress.total} · {progressPercent}%</b></div><progress value={batchProgress.finished} max={batchProgress.total} aria-label="Task batch progress" /></div>}
    <div className="task-summary"><span>{tasks.length} saved</span><span>{tasks.filter(task => task.status === 'Completed').length} completed</span><span>{tasks.filter(task => task.status === 'Failed').length} failed</span><span>{tasks.filter(task => task.status === 'Cancelled').length} cancelled</span></div>
    <div className="task-filters" role="group" aria-label="Filter tasks">{(['All', 'Queued', 'Running', 'Completed', 'Failed', 'Cancelled'] as const).map(value => <button type="button" key={value} className={filter === value ? 'task-filter active' : 'task-filter'} onClick={() => setFilter(value)}>{value} ({value === 'All' ? tasks.length : tasks.filter(task => task.status === value).length})</button>)}</div>
    <div className="task-list">
      {tasks.length === 0 ? <p className="editor-note">Your task results will appear here. Try separate prompts for coding, explanations, and test-case generation.</p> : visibleTasks.length === 0 ? <p className="editor-note">No tasks in this status.</p> : visibleTasks.map(task => <article className="task-item" key={task.id}><div className="task-title"><b>{task.prompt}</b><span className={'task-status ' + task.status.toLowerCase()}>{task.status}</span></div><div className="task-meta"><span>{task.provider} · {new Date(task.createdAt).toLocaleString()}</span><div>{(task.status === 'Failed' || task.status === 'Cancelled') && <button type="button" className="task-mini-action" onClick={() => retryTask(task)} disabled={busy}>Retry</button>} {task.status === 'Running' && <button type="button" className="task-mini-action" onClick={() => cancelTask(task)}>Cancel</button>} {task.answer && task.status === 'Completed' && <button type="button" className="task-mini-action" onClick={() => copyResult(task.answer)}>Copy result</button>} <button type="button" className="task-mini-action" onClick={() => setTasks(current => current.filter(item => item.id !== task.id))} disabled={busy}>Remove</button></div></div>{task.answer && <p>{task.answer}</p>}</article>)}
    </div>
    <p className="task-storage-note">History is stored only in this browser on this device. Tasks do not continue running after you close or refresh the page.</p>
  </section>;
}
