import { useState } from 'react';

type TaskStatus = 'Queued' | 'Running' | 'Completed' | 'Failed';
type TaskItem = { id: number; prompt: string; status: TaskStatus; answer: string };

export default function TaskCenter() {
  const [draft, setDraft] = useState('');
  const [provider, setProvider] = useState('ollama');
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [busy, setBusy] = useState(false);

  async function runTasks() {
    const prompts = draft.split('\\n').map(value => value.trim()).filter(Boolean).slice(0, 10);
    if (!prompts.length || busy) return;
    const batch = prompts.map((prompt, index) => ({
      id: Date.now() + index,
      prompt,
      status: 'Queued' as TaskStatus,
      answer: ''
    }));
    setTasks(current => [...batch, ...current].slice(0, 30));
    setDraft('');
    setBusy(true);
    setTasks(current => current.map(task => batch.some(item => item.id === task.id) ? { ...task, status: 'Running' } : task));

    await Promise.all(batch.map(async task => {
      try {
        const response = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: task.prompt, provider, compare: false })
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.message || data.error || 'Provider request failed.');
        setTasks(current => current.map(item => item.id === task.id
          ? { ...item, status: 'Completed', answer: data.answer ?? data.message ?? 'No text response.' }
          : item));
      } catch (error) {
        setTasks(current => current.map(item => item.id === task.id
          ? { ...item, status: 'Failed', answer: error instanceof Error ? error.message : 'Unexpected task error.' }
          : item));
      }
    }));
    setBusy(false);
  }

  return <section className="task-center panel" id="task-center">
    <div className="section-head"><div><span className="eyebrow">PARALLEL WORKSPACE</span><h2>Task Center</h2><p className="muted">Run up to 10 independent AI tasks together.</p></div><span className="free-pill">MULTI-TASK</span></div>
    <div className="task-compose">
      <label className="editor-field"><span>AI provider</span><select value={provider} onChange={event => setProvider(event.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label>
      <label className="editor-field"><span>Tasks (one prompt per line)</span><textarea value={draft} onChange={event => setDraft(event.target.value)} placeholder={'Explain Java interfaces with an example\\nCreate 5 Selenium test cases for login\\nReview this REST API design'} rows={5} disabled={busy}/></label>
      <div className="task-actions"><small>Up to 10 prompts per batch · Results are saved in this page until you refresh.</small><button className="export-button" onClick={runTasks} disabled={busy || !draft.trim()}>{busy ? 'Running tasks…' : 'Run tasks in parallel ↗'}</button></div>
    </div>
    <div className="task-list">
      {tasks.length === 0 ? <p className="editor-note">Your task results will appear here. Try separate prompts for coding, explanations, and test-case generation.</p> : tasks.map(task => <article className="task-item" key={task.id}><div className="task-title"><b>{task.prompt}</b><span className={'task-status ' + task.status.toLowerCase()}>{task.status}</span></div>{task.answer && <p>{task.answer}</p>}</article>)}
    </div>
  </section>;
}
