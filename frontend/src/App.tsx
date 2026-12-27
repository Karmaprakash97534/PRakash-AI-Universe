import { useEffect, useRef, useState } from 'react';
import VideoEditor from './VideoEditor';
import TaskCenter from './TaskCenter';
import CodeAssistant from './CodeAssistant';
import TestingAssistant from './TestingAssistant';
import AwsLearning from './AwsLearning';
import DevOpsLinux from './DevOpsLinux';
import CybersecurityLab from './CybersecurityLab';
import ProjectGenerator from './ProjectGenerator';
import ApiFrameworkBuilder from './ApiFrameworkBuilder';
import CareerCoach from './CareerCoach';
import CopilotSetup from './CopilotSetup';
import CustomerResearch from './CustomerResearch';

const groups = {
  'Programming': 'Java · Python · JavaScript · TypeScript · C · C++ · C# · Go · Rust · PHP · Ruby · Kotlin · Swift · Dart · R · Scala · Elixir · Clojure · Haskell · Lua · Perl · SQL · PL/SQL · GraphQL · HTML · CSS · Bash · PowerShell · Solidity · YAML · JSON',
  'Frontend & Backend': 'React · Angular · Vue · Next.js · Node.js · Express · Spring Boot · Django · Flask · FastAPI · .NET · Laravel',
  'DevOps': 'Git · GitHub · GitLab · Docker · Kubernetes · Jenkins · GitHub Actions · Terraform · Ansible · Prometheus · Grafana · Maven · Gradle',
  'AWS & Cloud': 'EC2 · S3 · IAM · VPC · Lambda · RDS · DynamoDB · CloudWatch · ECS · EKS · Route 53 · API Gateway · Azure · Google Cloud',
  'QA & Testing': 'Selenium · Playwright · Cypress · Appium · JUnit · TestNG · Mockito · JMeter · k6 · REST Assured · Postman · Cucumber · Jira · OWASP ZAP',
  'Linux': 'Ubuntu · Debian · Fedora · Kali Linux · RHEL · Shell · SSH · systemd · Networking · Permissions · Logs',
  'Cybersecurity': 'Nmap · Wireshark · Burp Suite Community · OWASP Top 10 · Metasploit lab · Nikto · Gobuster · Threat modeling · Secure coding'
};

type WindowPreferences = { x: number; y: number; minimized: boolean; maximized: boolean; closed: boolean; width: number | null; height: number | null };
const defaultWindowPreferences: WindowPreferences = { x: 0, y: 0, minimized: false, maximized: false, closed: false, width: null, height: null };

function readWindowPreferences(title: string): WindowPreferences {
  try {
    const raw = window.localStorage.getItem('prakash-ai-window:' + title);
    if (!raw) return defaultWindowPreferences;
    const parsed = JSON.parse(raw) as Partial<WindowPreferences>;
    return {
      x: Number.isFinite(parsed.x) ? Number(parsed.x) : 0,
      y: Number.isFinite(parsed.y) ? Number(parsed.y) : 0,
      minimized: Boolean(parsed.minimized),
      maximized: Boolean(parsed.maximized),
      closed: Boolean(parsed.closed),
      width: Number.isFinite(parsed.width) && Number(parsed.width) >= 280 ? Number(parsed.width) : null,
      height: Number.isFinite(parsed.height) && Number(parsed.height) >= 170 ? Number(parsed.height) : null
    };
  } catch { return defaultWindowPreferences; }
}

function WindowFrame({ title, children }: { title: string; children: React.ReactNode }) {
  const [prefs, setPrefs] = useState<WindowPreferences>(() => readWindowPreferences(title));
  const [dragging, setDragging] = useState(false);
  const frameRef = useRef<HTMLElement | null>(null);
  const dragStart = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const { x, y, minimized, maximized, closed, width, height } = prefs;

  useEffect(() => {
    try { window.localStorage.setItem('prakash-ai-window:' + title, JSON.stringify(prefs)); } catch { /* Storage may be disabled; workspace still works for this visit. */ }
  }, [title, prefs]);

  useEffect(() => {
    const openWindow = (event: Event) => {
      if ((event as CustomEvent<string>).detail === title) setPrefs(current => ({ ...current, closed: false, minimized: false }));
    };
    const controlWindows = (event: Event) => {
      const action = (event as CustomEvent<'restore' | 'minimize'>).detail;
      if (action === 'restore') setPrefs(current => ({ ...current, closed: false, minimized: false }));
      if (action === 'minimize') setPrefs(current => ({ ...current, minimized: true, closed: false }));
    };
    window.addEventListener('prakash-open-window', openWindow);
    window.addEventListener('prakash-control-windows', controlWindows);
    return () => {
      window.removeEventListener('prakash-open-window', openWindow);
      window.removeEventListener('prakash-control-windows', controlWindows);
    };
  }, [title]);

  useEffect(() => {
    const element = frameRef.current;
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(entries => {
      const rect = entries[0]?.contentRect;
      if (!rect || rect.width < 280 || rect.height < 170 || maximized || minimized || closed) return;
      setPrefs(current => {
        const nextWidth = Math.round(rect.width);
        const nextHeight = Math.round(rect.height);
        if (current.width === nextWidth && current.height === nextHeight) return current;
        return { ...current, width: nextWidth, height: nextHeight };
      });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [maximized, minimized, closed]);

  const update = (patch: Partial<WindowPreferences>) => setPrefs(current => ({ ...current, ...patch }));
  return <section ref={frameRef} className={'workspace-window' + (maximized ? ' is-maximized' : '') + (minimized || closed ? ' is-collapsed' : '') + (dragging ? ' is-dragging' : '')}
    style={{ transform: 'translate(' + x + 'px, ' + y + 'px)', ...(maximized ? {} : { width: width ? width + 'px' : undefined, height: height ? height + 'px' : undefined }) }}>
    <div className="window-chrome"
      onPointerDown={event => { if ((event.target as HTMLElement).closest('button')) return; dragStart.current = { x: event.clientX, y: event.clientY, left: x, top: y }; setDragging(true); event.currentTarget.setPointerCapture(event.pointerId); }}
      onPointerMove={event => { if (!dragStart.current) return; update({ x: dragStart.current.left + event.clientX - dragStart.current.x, y: dragStart.current.top + event.clientY - dragStart.current.y }); }}
      onPointerUp={event => { dragStart.current = null; setDragging(false); if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }}
      onPointerCancel={() => { dragStart.current = null; setDragging(false); }}>
      <div className="window-caption"><span className="window-indicator" />{title}<span className="drag-hint">DRAG TO MOVE</span></div>
      <div className="window-controls">
        <button type="button" aria-label={minimized ? 'Restore ' + title : 'Minimize ' + title} title={minimized ? 'Restore' : 'Minimize'} onClick={() => update({ minimized: !minimized, closed: false })}>−</button>
        <button type="button" aria-label={maximized ? 'Restore size of ' + title : 'Maximize ' + title} title={maximized ? 'Restore size' : 'Maximize'} onClick={() => update({ maximized: !maximized, minimized: false, closed: false })}>□</button>
        <button type="button" aria-label={closed ? 'Reopen ' + title : 'Close ' + title} title={closed ? 'Reopen' : 'Close'} onClick={() => update({ closed: !closed, minimized: false, maximized: false })}>{closed ? '↗' : '×'}</button>
      </div>
    </div>
    <div className={'window-content' + (closed || minimized ? ' window-content-hidden' : '')}>{children}</div>
    {(closed || minimized) && <div className="window-restore"><span>{closed ? 'Window closed' : 'Window minimized'}</span><button type="button" onClick={() => update({ closed: false, minimized: false })}>Restore window</button></div>}
  </section>;
}

export default function App() {
  const [prompt, setPrompt] = useState('');
  const [provider, setProvider] = useState('ollama');
  const [answer, setAnswer] = useState('Your AI workspace is ready. Choose a configured provider and send a prompt.');
  const [busy, setBusy] = useState(false);
  const [compare, setCompare] = useState(false);
  const [error, setError] = useState('');
  const [toolSearch, setToolSearch] = useState('');
  const [launcherSearch, setLauncherSearch] = useState('');
  const launcherSearchRef = useRef<HTMLInputElement | null>(null);
  const controlAllWindows = (action: 'restore' | 'minimize') => window.dispatchEvent(new CustomEvent('prakash-control-windows', { detail: action }));
  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const editing = !!target?.closest('input, textarea, select, [contenteditable="true"]');
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !editing) {
        event.preventDefault(); launcherSearchRef.current?.focus(); launcherSearchRef.current?.select();
      }
      if (event.altKey && event.shiftKey && event.key.toLowerCase() === 'o') {
        event.preventDefault(); controlAllWindows('restore');
      }
      if (event.altKey && event.shiftKey && event.key.toLowerCase() === 'm') {
        event.preventDefault(); controlAllWindows('minimize');
      }
    };
    window.addEventListener('keydown', onShortcut);
    return () => window.removeEventListener('keydown', onShortcut);
  }, []);
  const [activeWorkspace, setActiveWorkspace] = useState(() => { try { return window.localStorage.getItem('prakash-ai-active-workspace') || 'All'; } catch { return 'All'; } });
  const [customGroups, setCustomGroups] = useState<string[]>(() => { try { return JSON.parse(window.localStorage.getItem('prakash-ai-custom-groups') || '[]'); } catch { return []; } });
  const [toolGroups, setToolGroups] = useState<Record<string, string>>(() => { try { return JSON.parse(window.localStorage.getItem('prakash-ai-tool-groups') || '{}'); } catch { return {}; } });
  const [newGroupName, setNewGroupName] = useState('');
  const [settingsMessage, setSettingsMessage] = useState('');
  const settingsFileRef = useRef<HTMLInputElement | null>(null);
  const renameWorkspaceGroup = (oldName: string) => {
    const nextName = window.prompt('Rename workspace group', oldName)?.trim();
    if (!nextName || nextName === oldName || ['All','AI','Development','Testing','Cloud & DevOps','Creative'].includes(nextName) || customGroups.some(group => group !== oldName && group.toLowerCase() === nextName.toLowerCase())) return;
    setCustomGroups(current => current.map(group => group === oldName ? nextName : group));
    setToolGroups(current => Object.fromEntries(Object.entries(current).map(([tool, group]) => [tool, group === oldName ? nextName : group])));
    if (activeWorkspace === oldName) setActiveWorkspace(nextName);
  };
  const deleteWorkspaceGroup = (name: string) => {
    if (!window.confirm('Delete "' + name + '"? Tool assignments in this group will be cleared.')) return;
    setCustomGroups(current => current.filter(group => group !== name));
    setToolGroups(current => Object.fromEntries(Object.entries(current).filter(([, group]) => group !== name)));
    if (activeWorkspace === name) setActiveWorkspace('All');
  };
  const exportWorkspaceSettings = () => {
    const keys = ['prakash-ai-active-workspace','prakash-ai-custom-groups','prakash-ai-tool-groups','prakash-ai-favorites','prakash-ai-recent','prakash-ai-layout'];
    const settings: Record<string, string> = {};
    keys.forEach(key => { const value = window.localStorage.getItem(key); if (value !== null) settings[key] = value; });
    Object.keys(window.localStorage).filter(key => key.startsWith('prakash-ai-window:')).forEach(key => { const value = window.localStorage.getItem(key); if (value !== null) settings[key] = value; });
    const blob = new Blob([JSON.stringify({ app: 'PRakash AI Universe', version: 1, exportedAt: new Date().toISOString(), settings }, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = url; link.download = 'prakash-ai-workspace-settings.json'; link.click(); URL.revokeObjectURL(url);
    setSettingsMessage('Workspace settings exported.');
  };
  const importWorkspaceSettings = async (file?: File) => {
    if (!file) return;
    if (file.size > 1024 * 1024) { setSettingsMessage('Import file is too large (1 MB maximum).'); return; }
    try {
      const parsed = JSON.parse(await file.text()) as { app?: string; version?: number; settings?: Record<string, unknown> };
      if (parsed.app !== 'PRakash AI Universe' || parsed.version !== 1 || !parsed.settings || typeof parsed.settings !== 'object' || Array.isArray(parsed.settings)) throw new Error('This is not a supported workspace backup.');
      const allowed = new Set(['prakash-ai-active-workspace','prakash-ai-custom-groups','prakash-ai-tool-groups','prakash-ai-favorites','prakash-ai-recent','prakash-ai-layout']);
      const settings = parsed.settings;
      for (const [key, value] of Object.entries(settings)) {
        if (!allowed.has(key) && !key.startsWith('prakash-ai-window:')) continue;
        if (typeof value !== 'string') throw new Error('Invalid setting value.');
        if (key === 'prakash-ai-custom-groups') { const groups = JSON.parse(value); if (!Array.isArray(groups) || groups.some(item => typeof item !== 'string')) throw new Error('Invalid workspace groups.'); }
        if (key === 'prakash-ai-tool-groups') { const groups = JSON.parse(value); if (!groups || typeof groups !== 'object' || Array.isArray(groups)) throw new Error('Invalid tool assignments.'); }
        if (key === 'prakash-ai-favorites' || key === 'prakash-ai-recent') { const items = JSON.parse(value); if (!Array.isArray(items) || items.some(item => typeof item !== 'string')) throw new Error('Invalid shortcuts.'); }
        if (key.startsWith('prakash-ai-window:')) { const prefs = JSON.parse(value); if (!prefs || typeof prefs !== 'object') throw new Error('Invalid window preferences.'); }
      }
      Object.entries(settings).forEach(([key, value]) => { if ((allowed.has(key) || key.startsWith('prakash-ai-window:')) && typeof value === 'string') window.localStorage.setItem(key, value); });
      setSettingsMessage('Settings imported. Reloading workspace…'); window.location.reload();
    } catch (error) { setSettingsMessage(error instanceof Error ? error.message : 'Could not import settings.'); }
  };
  const resetDashboard = () => {
    if (!window.confirm('Reset dashboard layout, groups, favorites, recent tools and window positions?')) return;
    Object.keys(window.localStorage).filter(key => key.startsWith('prakash-ai-')).forEach(key => window.localStorage.removeItem(key));
    window.location.reload();
  };
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-active-workspace', activeWorkspace); } catch { /* Workspace selection is still usable in this session. */ } }, [activeWorkspace]);
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-custom-groups', JSON.stringify(customGroups)); } catch { /* Custom groups remain usable in this session. */ } }, [customGroups]);
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-tool-groups', JSON.stringify(toolGroups)); } catch { /* Tool assignments remain usable in this session. */ } }, [toolGroups]);
  const workspaceForTool = (name: string) => {
    if (['AI Studio','GitHub Copilot Setup','Task Center','Customer Research Hub'].includes(name)) return 'AI';
    if (['AI Code Assistant','Project Generator','Technology Directory'].includes(name)) return 'Development';
    if (['QA Testing Assistant','API Automation Builder','Resume & Interview Coach'].includes(name)) return 'Testing';
    if (['AWS Learning','DevOps & Linux','Cybersecurity Lab'].includes(name)) return 'Cloud & DevOps';
    if (name === 'Free Video Editor') return 'Creative';
    return 'All';
  };
  const createWorkspaceGroup = () => {
    const name = newGroupName.trim();
    if (!name || ['All','AI','Development','Testing','Cloud & DevOps','Creative'].includes(name) || customGroups.some(group => group.toLowerCase() === name.toLowerCase())) return;
    setCustomGroups(current => [...current, name]);
    setActiveWorkspace(name);
    setNewGroupName('');
  };
  const [favoriteTools, setFavoriteTools] = useState<string[]>(() => { try { return JSON.parse(window.localStorage.getItem('prakash-ai-favorites') || '[]'); } catch { return []; } });
  const [recentTools, setRecentTools] = useState<string[]>(() => { try { return JSON.parse(window.localStorage.getItem('prakash-ai-recent') || '[]'); } catch { return []; } });
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-favorites', JSON.stringify(favoriteTools)); } catch { /* Local storage optional. */ } }, [favoriteTools]);
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-recent', JSON.stringify(recentTools.slice(0, 5))); } catch { /* Local storage optional. */ } }, [recentTools]);
  const openTool = (name: string, href: string) => {
    setRecentTools(current => [name, ...current.filter(item => item !== name)].slice(0, 5));
    window.dispatchEvent(new CustomEvent('prakash-open-window', { detail: name }));
    window.location.hash = href.replace(/^#/, '');
  };
  const toggleFavorite = (name: string) => setFavoriteTools(current => current.includes(name) ? current.filter(item => item !== name) : [...current, name]);
  const [multiWindow, setMultiWindow] = useState(() => { try { return window.localStorage.getItem('prakash-ai-layout') !== 'stack'; } catch { return true; } });
  useEffect(() => { try { window.localStorage.setItem('prakash-ai-layout', multiWindow ? 'tiled' : 'stack'); } catch { /* Layout toggle remains available for this visit. */ } }, [multiWindow]);
  const launchers = [
    ['AI Studio','Provider-backed AI chat and comparison','#top'],
    ['GitHub Copilot Setup','Check secure Copilot CLI and authentication prerequisites','#copilot-setup'],
    ['Task Center','Run up to 10 prompts with limited concurrency','#task-center'],
    ['AI Code Assistant','Generate, explain, debug and test code','#code-assistant'],
    ['QA Testing Assistant','Test cases, bug reports and Selenium starters','#testing-assistant'],
    ['AWS Learning','Explore cloud services and guided exercises','#aws-learning'],
    ['DevOps & Linux','Learn containers, CI/CD, Linux and infrastructure','#devops-learning'],
    ['Cybersecurity Lab','Practice defensive security in authorized labs','#cybersecurity-lab'],
    ['Project Generator','Plan Java, Python and full-stack project scaffolds','#project-generator'],
    ['API Automation Builder','Create API test framework starter plans','#api-framework-builder'],
    ['Resume & Interview Coach','Review resumes and practice interviews','#career-coach'],
    ['Free Video Editor','Edit clips and export in your browser','#video-editor'],
    ['Technology Directory','Search the programming and tools catalog','#tool-directory'],
    ['Customer Research Hub','Record customer interviews and validate startup problems','#customer-research']
  ];

  async function send() {
    if (!prompt.trim() || busy) return;
    setBusy(true); setError(''); setAnswer('Waiting for the AI provider…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      if (compare && Array.isArray(data.results)) {
        setAnswer(data.results.map((item: {provider:string;answer?:string;error?:string}) =>
          `[${item.provider}]\\n${item.answer ?? `Error: ${item.error ?? 'No response'}`}`).join('\\n\\n────────────────────\\n\\n'));
      } else setAnswer(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unexpected request error.';
      setError(message); setAnswer('Request could not be completed. Check backend logs and provider configuration.');
    } finally { setBusy(false); }
  }

  return <main className="shell">
    <aside className="sidebar"><div className="brand"><span className="brand-icon">✦</span><div><b>PRakash AI</b><small>UNIVERSE</small></div></div>
      <p className="nav-label">WORKSPACE</p><button className="nav active">◈ &nbsp; AI Studio</button><a className="nav" href="#copilot-setup">◉ &nbsp; GitHub Copilot Setup</a><a className="nav" href="#task-center">▤ &nbsp; Task Center</a><a className="nav" href="#customer-research">◷ &nbsp; Customer Research</a><a className="nav" href="#code-assistant">⌘ &nbsp; AI Code Assistant</a><a className="nav" href="#testing-assistant">✓ &nbsp; QA Testing Assistant</a><a className="nav" href="#aws-learning">☁ &nbsp; AWS Learning</a><a className="nav" href="#devops-learning">⚙ &nbsp; DevOps & Linux</a><a className="nav" href="#cybersecurity-lab">🛡 &nbsp; Cybersecurity Lab</a><a className="nav" href="#project-generator">🧩 &nbsp; Project Generator</a><a className="nav" href="#api-framework-builder">🧪 &nbsp; API Automation Builder</a><a className="nav" href="#career-coach">🎯 &nbsp; Resume & Interview Coach</a><a className="nav" href="#video-editor">▶ &nbsp; Free Video Editor</a><a className="nav" href="#tool-directory">⌘ &nbsp; Tool Directory</a>
      <div className="side-bottom"><span className="online-dot"/> Provider-backed workspace <small>Open-source project</small></div>
    </aside>
    <section className="content" id="top"><header><div><span className="eyebrow">YOUR ALL-IN-ONE AI DESK</span><h1>One space. Infinite possibilities.</h1><p>Build, test, learn and create without switching between windows.</p></div><div className="header-actions"><button className="layout-toggle" onClick={()=>controlAllWindows('restore')} title="Alt + Shift + O">↗ Open all</button><button className="layout-toggle" onClick={()=>controlAllWindows('minimize')} title="Alt + Shift + M">− Minimize all</button><button className="layout-toggle" onClick={()=>setMultiWindow(value=>!value)}>{multiWindow ? "▦ Tiled windows" : "▤ Full page"}</button><span className="status">● WORKSPACE</span></div></header>
      <div className="stats"><article><small>AI WORKSPACE</small><b>Unified chat</b><span>Ollama + OpenAI-compatible + Copilot SDK</span></article><article><small>COMPARE MODE</small><b>Two-provider compare</b><span>Requires both providers configured</span></article><article><small>TOOL LIBRARY</small><b>7 categories</b><span>Developer and cloud ecosystem</span></article></div>
      <div className="workspace"><section className="chat panel"><div className="panel-head"><div><span className="eyebrow">AI STUDIO</span><h2>Talk to your AI</h2></div><label className="switch"><input type="checkbox" checked={compare} onChange={e=>setCompare(e.target.checked)}/> Compare both providers</label></div>
        <div className="answer"><span className="ai-avatar">✦</span><div><b>PRakash AI</b>{error && <p className="error">{error}</p>}<p>{answer}</p></div></div>
        <div className="composer"><div className="composer-tools"><select value={provider} onChange={e=>setProvider(e.target.value)} disabled={compare}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option><option value="github-copilot">GitHub Copilot (official SDK)</option></select><span>{compare ? 'Compare sends to both providers' : 'Selected provider'}</span></div><textarea value={prompt} onChange={e=>setPrompt(e.target.value)} onKeyDown={e=>{if(e.key==='Enter' && (e.ctrlKey||e.metaKey)) send();}} placeholder="Ask anything… build code, explain a concept, create test cases…"/><div className="composer-foot"><small>Ctrl/⌘ + Enter to send · Keep API keys on the backend.</small><button onClick={send} disabled={busy || !prompt.trim()}>{busy?'Working…':'Send prompt ↗'}</button></div></div>
      </section><aside className="panel pricing"><span className="eyebrow">EARLY ACCESS CONCEPT</span><h2>Simple launch plan</h2><div className="price">₹0 <small>/ first 10 days</small></div><p>Explore the workspace during the proposed free trial.</p><div className="price secondary">₹99 <small>/ month for next 3 paid months</small></div><p className="muted">Introductory pricing concept only. Billing is not connected. Renewal price will be disclosed before any subscription.</p><div className="divider"/><b>Built for makers</b><p className="muted">AI · Development · Testing · Cloud · Security learning</p></aside></div>
      <section className="launcher panel" id="quick-launch"><div className="section-head"><div><span className="eyebrow">ONE-WINDOW TOOL LAUNCHER</span><h2>Quick launch</h2><p className="muted">Jump directly to any workspace module without opening another website.</p></div><span className="status">14 MODULES</span></div><div className="launcher-search"><input ref={launcherSearchRef} value={launcherSearch} onChange={e=>setLauncherSearch(e.target.value)} placeholder="Find a tool: Java, QA, AWS, video…"/><small className="launcher-shortcut-hint">Ctrl / ⌘ + K</small></div>
      <div className="workspace-tabs" role="tablist" aria-label="Tool workspaces">{['All','AI','Development','Testing','Cloud & DevOps','Creative',...customGroups].map(group=><button type="button" role="tab" aria-selected={activeWorkspace===group} className={activeWorkspace===group ? 'workspace-tab active' : 'workspace-tab'} key={group} onClick={()=>setActiveWorkspace(group)}>{group}</button>)}</div>
      <div className="custom-group-create"><input value={newGroupName} onChange={e=>setNewGroupName(e.target.value)} onKeyDown={e=>{if(e.key==='Enter')createWorkspaceGroup();}} placeholder="Create your own workspace group…"/><button type="button" onClick={createWorkspaceGroup} disabled={!newGroupName.trim()}>+ Create group</button></div>
      <div className="workspace-management"><div className="workspace-group-list">{customGroups.map(group=><div className="workspace-group-item" key={group}><span>{group}</span><button type="button" onClick={()=>renameWorkspaceGroup(group)}>Rename</button><button type="button" onClick={()=>deleteWorkspaceGroup(group)}>Delete</button></div>)}</div><div className="workspace-settings-actions"><button type="button" onClick={exportWorkspaceSettings}>Export settings</button><button type="button" onClick={()=>settingsFileRef.current?.click()}>Import settings</button><button type="button" className="reset-dashboard" onClick={resetDashboard}>Reset dashboard</button><input ref={settingsFileRef} type="file" accept="application/json,.json" hidden onChange={event=>{void importWorkspaceSettings(event.target.files?.[0]);event.currentTarget.value='';}}/></div>{settingsMessage && <p className="workspace-settings-message" role="status">{settingsMessage}</p>}</div>
      <div className="tool-shortcuts">
        <div><b>★ Favorites</b><div className="shortcut-list">{favoriteTools.length ? favoriteTools.map(name=><button type="button" key={name} onClick={()=>{const item=launchers.find(entry=>entry[0]===name);if(item)openTool(item[0],item[2]);}}>{name}</button>) : <span className="muted">Star tools to pin them here.</span>}</div></div>
        <div><b>↺ Recently used</b><div className="shortcut-list">{recentTools.length ? recentTools.map(name=><button type="button" key={name} onClick={()=>{const item=launchers.find(entry=>entry[0]===name);if(item)openTool(item[0],item[2]);}}>{name}</button>) : <span className="muted">Your recent tools will appear here.</span>}</div></div>
      </div>
      <div className="launcher-grid">{launchers.filter(([name,desc])=>(activeWorkspace==='All' || (customGroups.includes(activeWorkspace) ? toolGroups[name]===activeWorkspace : workspaceForTool(name)===activeWorkspace)) && (name+' '+desc).toLowerCase().includes(launcherSearch.toLowerCase())).map(([name,desc,href])=><div className="launcher-card-wrap" key={name}><a className="launcher-card" href={href} onClick={event=>{event.preventDefault();openTool(name,href);}}><b>{name}</b><span>{desc}</span><small>Open module ↗</small></a><button className={favoriteTools.includes(name) ? "favorite-toggle is-favorite" : "favorite-toggle"} type="button" aria-label={favoriteTools.includes(name) ? "Remove "+name+" from favorites" : "Add "+name+" to favorites"} onClick={()=>toggleFavorite(name)}>{favoriteTools.includes(name) ? "★" : "☆"}</button><select className="tool-group-select" aria-label={"Assign "+name+" to a custom group"} value={toolGroups[name] || ""} onChange={event=>setToolGroups(current=>({...current,[name]:event.target.value}))}><option value="">No group</option>{customGroups.map(group=><option key={group} value={group}>{group}</option>)}</select></div>)}</div>
      {launchers.every(([name,desc])=>!((activeWorkspace==='All' || (customGroups.includes(activeWorkspace) ? toolGroups[name]===activeWorkspace : workspaceForTool(name)===activeWorkspace)) && (name+' '+desc).toLowerCase().includes(launcherSearch.toLowerCase()))) && <p className="muted">No matching module. Try another keyword.</p>}</section>
      <div className={multiWindow ? "multi-window-grid" : "multi-window-stack"}>
      <WindowFrame title="GitHub Copilot Setup"><CopilotSetup /></WindowFrame>
      <WindowFrame title="Customer Research Hub"><CustomerResearch /></WindowFrame>
      <WindowFrame title="Task Center"><TaskCenter /></WindowFrame>
      <WindowFrame title="Cybersecurity Lab"><CybersecurityLab /></WindowFrame>
      <WindowFrame title="Project Generator"><ProjectGenerator /></WindowFrame>
      <WindowFrame title="API Automation Builder"><ApiFrameworkBuilder /></WindowFrame>
      <WindowFrame title="Resume & Interview Coach"><CareerCoach /></WindowFrame>
      <WindowFrame title="AI Code Assistant"><CodeAssistant /></WindowFrame>
      <WindowFrame title="QA Testing Assistant"><TestingAssistant /></WindowFrame>
      <WindowFrame title="AWS Learning"><AwsLearning /></WindowFrame>
      <WindowFrame title="DevOps & Linux"><DevOpsLinux /></WindowFrame>
      <WindowFrame title="Free Video Editor"><VideoEditor /></WindowFrame>
      <WindowFrame title="Technology Directory"><section className="directory" id="tool-directory"><div className="section-head"><div><span className="eyebrow">EXPLORE THE ECOSYSTEM</span><h2>Your technology directory</h2></div><span className="muted">Search across 7 technology categories</span></div><div className="directory-search"><input value={toolSearch} onChange={e=>setToolSearch(e.target.value)} placeholder="Search Java, Selenium, AWS, Docker, Linux…"/><span>{Object.entries(groups).filter(([name,tools])=>(name+tools).toLowerCase().includes(toolSearch.toLowerCase())).length} categories</span></div><div className="tool-grid">{Object.entries(groups).filter(([name,tools])=>(name+tools).toLowerCase().includes(toolSearch.toLowerCase())).map(([name,tools])=><article className="tool-card" key={name}><h3>{name}</h3><p>{tools}</p></article>)}</div>{Object.entries(groups).every(([name,tools])=>(name+tools).toLowerCase().includes(toolSearch.toLowerCase())===false) && <p className="muted">No matching category. Try a different keyword.</p>}<p className="safety">Cybersecurity tools are for authorized labs, defensive learning, and systems you own or have permission to test.</p></section></WindowFrame>
      </div>
      <footer>PRakash AI Universe · Open-source workspace · Provider and hosting costs may apply.</footer>
    </section>
  </main>;
}
