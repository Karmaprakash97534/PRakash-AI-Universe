import { useEffect, useState } from 'react';

type CopilotStatus = {
  provider: string;
  enabled: boolean;
  authenticationConfigured: boolean;
  authMode: string;
  cliCommand: string;
  liveRequestsEnabled: boolean;
  message: string;
};

export default function CopilotSetup() {
  const [status, setStatus] = useState<CopilotStatus | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    fetch('/api/copilot/status')
      .then(async response => {
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.message || 'Could not read Copilot setup status.');
        if (active) setStatus(data as CopilotStatus);
      })
      .catch(err => {
        if (active) setError(err instanceof Error ? err.message : 'Copilot status is unavailable.');
      });
    return () => { active = false; };
  }, []);

  return <section className="copilot-setup panel" id="copilot-setup">
    <div className="section-head"><div><span className="eyebrow">OPTIONAL PROVIDER · OFFICIAL SDK</span><h2>GitHub Copilot connection</h2><p className="muted">Prepare a secure, user-authorized Copilot SDK setup.</p></div><span className="status">SETUP</span></div>
    {error && <p className="copilot-warning" role="alert">{error}</p>}
    {!status && !error && <p className="muted">Checking backend configuration…</p>}
    {status && <>
      <div className="copilot-state"><span className={status.enabled ? 'state-dot configured' : 'state-dot'} /> <b>{status.enabled ? 'Enabled in backend configuration' : 'Not enabled'}</b></div>
      <p>{status.message}</p>
      <div className="copilot-facts">
        <div><small>Authentication</small><b>{status.authenticationConfigured ? 'Environment token detected' : 'Interactive CLI login required'}</b></div>
        <div><small>CLI command</small><b>{status.cliCommand}</b></div>
        <div><small>Live AI requests</small><b>{status.liveRequestsEnabled ? 'Enabled' : 'Not enabled'}</b></div>
      </div>
      <div className="copilot-checklist"><b>Setup checklist</b><ol>
        <li>Install the official GitHub Copilot CLI and authenticate with an eligible account.</li>
        <li>For server deployments, use a per-user OAuth token or an organization-approved server-to-server setup.</li>
        <li>Set secrets only in backend environment variables: COPILOT_GITHUB_TOKEN or supported GitHub token variables.</li>
        <li>Set COPILOT_ENABLED=true only after the CLI, authentication, policy and billing configuration are verified.</li>
      </ol></div>
      <p className="copilot-warning">Status endpoint reports configuration only. It does not validate the token, start the CLI, or send prompts. Live Copilot requests are deliberately disabled until an authenticated SDK session is implemented and tested.</p>
    </>}
  </section>;
}
