import { useState } from 'react';

const groups = {
  'Programming': 'Java · Python · JavaScript · TypeScript · C · C++ · C# · Go · Rust · PHP · Ruby · Kotlin · Swift · Dart · SQL · Bash',
  'Frontend & Backend': 'React · Angular · Vue · Next.js · Node.js · Express · Spring Boot · Django · Flask · FastAPI · .NET · Laravel',
  'DevOps': 'Git · GitHub · GitLab · Docker · Kubernetes · Jenkins · GitHub Actions · Terraform · Ansible · Prometheus · Grafana · Maven · Gradle',
  'AWS & Cloud': 'EC2 · S3 · IAM · VPC · Lambda · RDS · DynamoDB · CloudWatch · ECS · EKS · Route 53 · API Gateway · Azure · Google Cloud',
  'QA & Testing': 'Selenium · Playwright · Cypress · Appium · JUnit · TestNG · Mockito · JMeter · k6 · REST Assured · Postman · Cucumber · Jira · OWASP ZAP',
  'Linux': 'Ubuntu · Debian · Fedora · Kali Linux · RHEL · Shell · SSH · systemd · Networking · Permissions · Logs',
  'Cybersecurity': 'Nmap · Wireshark · Burp Suite Community · OWASP Top 10 · Metasploit lab · Nikto · Gobuster · Threat modeling · Secure coding'
};

export default function App() {
  const [prompt, setPrompt] = useState('');
  const [provider, setProvider] = useState('ollama');
  const [answer, setAnswer] = useState('Your AI workspace is ready. Connect a provider and send a prompt to begin.');
  const [busy, setBusy] = useState(false);
  const [compare, setCompare] = useState(false);
  async function send() {
    if (!prompt.trim()) return;
    setBusy(true); setAnswer('Thinking…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare }) });
      const data = await response.json();
      setAnswer(data.answer ?? data.message ?? JSON.stringify(data, null, 2));
    } catch { setAnswer('Backend not reachable. Start the Spring Boot API and configure your AI provider.'); }
    finally { setBusy(false); }
  }
  return <main className="shell">
    <aside className="sidebar"><div className="brand"><span className="brand-icon">✦</span><div><b>PRakash AI</b><small>UNIVERSE</small></div></div>
      <p className="nav-label">WORKSPACE</p><button className="nav active">◈ &nbsp; AI Studio</button><button className="nav">▤ &nbsp; Task Center</button><button className="nav">⌘ &nbsp; Tool Directory</button>
      <div className="side-bottom"><span className="online-dot"/> Local-first workspace <small>Open-source project</small></div>
    </aside>
    <section className="content"><header><div><span className="eyebrow">YOUR ALL-IN-ONE AI DESK</span><h1>One space. Infinite possibilities.</h1><p>Build, test, learn and create without switching between windows.</p></div><span className="status">● WORKSPACE</span></header>
      <div className="stats"><article><small>AI WORKSPACE</small><b>Unified chat</b><span>One place for your AI providers</span></article><article><small>COMPARE MODE</small><b>Multi-AI ready</b><span>Compare configured model outputs</span></article><article><small>TOOL LIBRARY</small><b>7 categories</b><span>Developer and cloud ecosystem</span></article></div>
      <div className="workspace"><section className="chat panel"><div className="panel-head"><div><span className="eyebrow">AI STUDIO</span><h2>Talk to your AI</h2></div><label className="switch"><input type="checkbox" checked={compare} onChange={e=>setCompare(e.target.checked)}/> Compare mode</label></div>
        <div className="answer"><span className="ai-avatar">✦</span><div><b>PRakash AI</b><p>{answer}</p></div></div>
        <div className="composer"><div className="composer-tools"><select value={provider} onChange={e=>setProvider(e.target.value)}><option value="ollama">Ollama (local)</option><option value="openai">OpenAI-compatible API</option></select><span>Provider selection</span></div><textarea value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="Ask anything… build code, explain a concept, create test cases…"/><div className="composer-foot"><small>Never share API keys in chat prompts.</small><button onClick={send} disabled={busy}>{busy?'Working…':'Send prompt ↗'}</button></div></div>
      </section><aside className="panel pricing"><span className="eyebrow">EARLY ACCESS CONCEPT</span><h2>Simple launch plan</h2><div className="price">₹0 <small>/ first 10 days</small></div><p>Explore the workspace during the proposed free trial.</p><div className="price secondary">₹99 <small>/ month for next 3 paid months</small></div><p className="muted">Introductory pricing concept only. Billing is not connected. Renewal price will be disclosed before any subscription.</p><div className="divider"/><b>Built for makers</b><p className="muted">AI · Development · Testing · Cloud · Security learning</p></aside></div>
      <section className="directory"><div className="section-head"><div><span className="eyebrow">EXPLORE THE ECOSYSTEM</span><h2>Your technology directory</h2></div><span className="muted">Learn and build in one place</span></div><div className="tool-grid">{Object.entries(groups).map(([name,tools])=><article className="tool-card" key={name}><h3>{name}</h3><p>{tools}</p></article>)}</div><p className="safety">Cybersecurity tools are for authorized labs, defensive learning, and systems you own or have permission to test.</p></section>
      <footer>PRakash AI Universe · Open-source workspace · Provider and hosting costs may apply.</footer>
    </section>
  </main>;
}
