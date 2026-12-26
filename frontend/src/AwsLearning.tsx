import { useMemo, useState } from 'react';

type AwsService = { name: string; category: string; purpose: string; exercise: string; level: string };

const services: AwsService[] = [
  { name: 'EC2', category: 'Compute', purpose: 'Resizable virtual servers for hosting applications and workloads.', exercise: 'Plan a small Linux web server: choose an instance family, security group rules and a key-pair workflow.', level: 'Beginner' },
  { name: 'Lambda', category: 'Compute', purpose: 'Run event-driven code without managing servers.', exercise: 'Design a function that validates an uploaded file event and records metadata.', level: 'Intermediate' },
  { name: 'ECS', category: 'Containers', purpose: 'Run and manage containerized applications with AWS orchestration.', exercise: 'Sketch a task definition and service for a containerized Spring Boot API.', level: 'Intermediate' },
  { name: 'EKS', category: 'Containers', purpose: 'Managed Kubernetes control plane for container orchestration.', exercise: 'Map a deployment, service, ingress and pod autoscaling plan for a sample app.', level: 'Advanced' },
  { name: 'S3', category: 'Storage', purpose: 'Object storage for files, backups, static assets and data lakes.', exercise: 'Design a private upload bucket with lifecycle rules, versioning and least-privilege access.', level: 'Beginner' },
  { name: 'EBS', category: 'Storage', purpose: 'Persistent block storage volumes for EC2 instances.', exercise: 'Compare a general-purpose volume and a snapshot-based backup strategy.', level: 'Beginner' },
  { name: 'RDS', category: 'Database', purpose: 'Managed relational databases including backup and maintenance features.', exercise: 'Design a highly available relational database for an employee management API.', level: 'Beginner' },
  { name: 'DynamoDB', category: 'Database', purpose: 'Managed NoSQL key-value and document database.', exercise: 'Choose partition and sort keys for an order-history access pattern.', level: 'Intermediate' },
  { name: 'IAM', category: 'Security', purpose: 'Manage identities, roles, policies and permissions.', exercise: 'Write a least-privilege policy outline allowing read-only access to one bucket.', level: 'Beginner' },
  { name: 'VPC', category: 'Networking', purpose: 'Isolated virtual network with subnets, routes and gateways.', exercise: 'Draw a two-AZ VPC with public and private subnets and controlled outbound access.', level: 'Intermediate' },
  { name: 'Route 53', category: 'Networking', purpose: 'DNS and domain routing with health-check capabilities.', exercise: 'Plan DNS records for a web app and an API subdomain.', level: 'Beginner' },
  { name: 'API Gateway', category: 'Networking', purpose: 'Create and manage REST, HTTP and WebSocket API entry points.', exercise: 'Design an API route that invokes a Lambda function with authentication.', level: 'Intermediate' },
  { name: 'CloudWatch', category: 'Operations', purpose: 'Collect metrics, logs and alarms for AWS resources and applications.', exercise: 'Define useful API latency, error-rate and CPU alarms for a service.', level: 'Beginner' },
  { name: 'CloudTrail', category: 'Security', purpose: 'Record account activity and API events for governance and auditing.', exercise: 'Explain how to investigate an unexpected IAM policy change using event history.', level: 'Intermediate' },
  { name: 'SQS', category: 'Integration', purpose: 'Managed message queues for decoupled asynchronous processing.', exercise: 'Design a retry and dead-letter queue flow for order processing.', level: 'Intermediate' },
  { name: 'SNS', category: 'Integration', purpose: 'Pub/sub messaging and notification delivery to subscribers.', exercise: 'Design an order-status notification fan-out to multiple consumers.', level: 'Beginner' },
  { name: 'CloudFront', category: 'Networking', purpose: 'Content delivery network for low-latency delivery of content.', exercise: 'Plan a CDN distribution in front of a static website stored in S3.', level: 'Intermediate' },
  { name: 'CodePipeline', category: 'DevOps', purpose: 'Automate build, test and deployment release workflows.', exercise: 'Create a CI/CD stage outline for a Java Spring Boot service.', level: 'Intermediate' }
];

const categories = ['All', ...Array.from(new Set(services.map(service => service.category)))];

export default function AwsLearning() {
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [selected, setSelected] = useState('EC2');
  const [provider, setProvider] = useState('ollama');
  const [aiResult, setAiResult] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [completed, setCompleted] = useState<string[]>([]);
  const filtered = useMemo(() => services.filter(service =>
    (category === 'All' || service.category === category) &&
    (service.name + ' ' + service.category + ' ' + service.purpose).toLowerCase().includes(search.toLowerCase())
  ), [category, search]);
  const current = services.find(service => service.name === selected) ?? services[0];

  async function askAI(mode: 'explain' | 'exercise') {
    if (busy) return;
    const prompt = mode === 'explain'
      ? 'Teach AWS service ' + current.name + ' in simple language. Explain what it is, why it is used, a practical architecture example, important security and cost considerations, and 5 interview questions with answers. Tailor examples to Java Spring Boot and QA automation where useful.'
      : 'Act as an AWS instructor. Create a hands-on, beginner-safe learning lab for ' + current.name + ': ' + current.exercise + ' Include prerequisites, step-by-step console or CLI learning instructions, expected outcome, cleanup steps to avoid charges, and a short knowledge check. Do not claim that any cloud resources were created.';
    setBusy(true); setError(''); setAiResult('Preparing your AWS learning guide…');
    try {
      const response = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: prompt, provider, compare: false }) });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || data.error || 'AI provider request failed.');
      setAiResult(data.answer ?? data.message ?? 'The provider returned no text response.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unexpected request error.');
      setAiResult('');
    } finally { setBusy(false); }
  }

  function toggleComplete(name: string) {
    setCompleted(previous => previous.includes(name) ? previous.filter(item => item !== name) : [...previous, name]);
  }

  return <section className="aws-learning panel" id="aws-learning">
    <div className="section-head"><div><span className="eyebrow">CLOUD SKILLS LAB</span><h2>AWS Learning Dashboard</h2><p className="muted">Explore core AWS services, study practical scenarios and generate guided learning labs.</p></div><span className="free-pill">LEARN MODE</span></div>
    <div className="aws-progress"><div><b>{completed.length} / {services.length}</b><small> services studied</small></div><div className="aws-progress-track"><span style={{ width: (completed.length / services.length * 100) + '%' }}/></div></div>
    <div className="aws-toolbar"><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search EC2, S3, IAM, networking…"/><select value={category} onChange={event => setCategory(event.target.value)}>{categories.map(item => <option key={item}>{item}</option>)}</select></div>
    <div className="aws-layout">
      <div className="aws-service-list">{filtered.map(service => <button type="button" key={service.name} className={'aws-service' + (selected === service.name ? ' selected' : '')} onClick={() => { setSelected(service.name); setAiResult(''); setError(''); }}><span><b>{service.name}</b><small>{service.category} · {service.level}</small></span><span>{completed.includes(service.name) ? '✓' : '›'}</span></button>)}{filtered.length === 0 && <p className="muted">No services match this search.</p>}</div>
      <div className="aws-detail"><div className="aws-detail-head"><div><span className="eyebrow">{current.category.toUpperCase()} · {current.level.toUpperCase()}</span><h3>{current.name}</h3></div><button type="button" className="clear-tasks" onClick={() => toggleComplete(current.name)}>{completed.includes(current.name) ? 'Studied ✓' : 'Mark studied'}</button></div><p>{current.purpose}</p><div className="aws-exercise"><b>Suggested practical exercise</b><p>{current.exercise}</p></div><label className="editor-field aws-provider"><span>AI provider</span><select value={provider} onChange={event => setProvider(event.target.value)} disabled={busy}><option value="ollama">Ollama (local)</option><option value="openai-compatible">OpenAI-compatible API</option></select></label><div className="aws-actions"><button className="export-button" onClick={() => askAI('explain')} disabled={busy}>{busy ? 'Working…' : 'Explain service with AI'}</button><button className="clear-tasks" onClick={() => askAI('exercise')} disabled={busy}>Generate practical lab</button></div>{error && <p className="code-error" role="alert">{error}</p>}{aiResult && <div className="code-result"><div className="panel-head"><b>AI learning guide</b><button className="clear-tasks" onClick={() => navigator.clipboard?.writeText(aiResult)}>Copy guide</button></div><pre>{aiResult}</pre></div>}</div>
    </div>
    <p className="aws-disclaimer">Learning and planning only. This dashboard does not connect to your AWS account or create resources. AWS usage may incur charges; review pricing, permissions and cleanup before running any lab.</p>
  </section>;
}
