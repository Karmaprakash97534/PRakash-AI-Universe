import { useEffect, useState } from 'react';

type CopilotStatus = {
  provider: string;
  enabled: boolean;
  authenticationConfigured: boolean;
  authMode: string;
  cliCommand: string;
  liveRequestsEnabled: boolean;
  sdkIntegrated: boolean;
  runtimeStarted: boolean;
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
    <div className="section-head"><div><span className="eyebrow">OPTIONAL PROVIDER · OFFICIAL SDK</span><h2>GitHub Copilot connection</h2><p className="muted">Use the official Java SDK through the Spring Boot backend.</p></div><span className="status">SETUP</span></div>
    {error && <p className="copilot-warning" role="alert">{error}</p>}
    {!status && !error && <p className="muted">Checking backend configuration…</p>}
    {status && <>
      <div className="copilot-state"><span className={status.enabled ? 'state-dot configured' : 'state-dot'} /> <b>{status.enabled ? 'Enabled in backend configuration' : 'Not enabled'}</b></div>
      <p>{status.message}</p>
      <div className="copilot-facts">
        <div><small>Authentication</small><b>{status.authenticationConfigured ? 'Environment token detected' : 'Interactive CLI login required'}</b></div>
        <div><small>SDK runtime</small><b>{status.runtimeStarted ? "Started" : "Starts on first request"}</b></div>
        <div><small>Live AI requests</small><b>{status.liveRequestsEnabled ? 'Enabled' : 'Not enabled'}</b></div>
      </div>
      <div className="copilot-checklist"><b>Setup checklist</b><ol>
        <li>Authenticate the backend runtime with an eligible Copilot account (interactive sign-in or supported token environment variable).</li>
        <li>For multi-user hosting, implement GitHub OAuth and pass each user's token to an isolated session.</li>
        <li>Set secrets only in backend environment variables: COPILOT_GITHUB_TOKEN or supported GitHub token variables.</li>
        <li>Set COPILOT_ENABLED=true only after verifying runtime platform, authentication, policy and billing.</li>
      </ol></div>
      <p className="copilot-warning">The official Java SDK is integrated. The runtime starts lazily on the first request when enabled. This status does not validate account entitlement or token validity; live requests still require a working backend runtime and eligible authentication.</p>
    </>}
  </section>;
}
