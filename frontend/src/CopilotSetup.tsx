import { useCallback, useEffect, useState } from 'react';

type CopilotStatus = {
  provider: string;
  enabled: boolean;
  oauthConfigured: boolean;
  connected: boolean;
  liveRequestsEnabled: boolean;
  sdkIntegrated: boolean;
  runtimeStarted: boolean;
  message: string;
};

export default function CopilotSetup() {
  const [status, setStatus] = useState<CopilotStatus | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch('/api/copilot/status', { credentials: 'same-origin' });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.message || 'Could not read Copilot setup status.');
      setStatus(data as CopilotStatus);
      setError('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Copilot status is unavailable.');
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function disconnect() {
    setBusy(true);
    try {
      const response = await fetch('/api/copilot/logout', { method: 'POST', credentials: 'same-origin' });
      if (!response.ok) throw new Error('Could not disconnect the GitHub session.');
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Disconnect failed.');
    } finally {
      setBusy(false);
    }
  }

  return <section className="copilot-setup panel" id="copilot-setup">
    <div className="section-head"><div><span className="eyebrow">OPTIONAL PROVIDER · OFFICIAL SDK</span><h2>GitHub Copilot connection</h2><p className="muted">Connect your own GitHub account. OAuth tokens stay on the backend.</p></div><span className="status">OAUTH</span></div>
    {error && <p className="copilot-warning" role="alert">{error}</p>}
    {!status && !error && <p className="muted">Checking backend configuration…</p>}
    {status && <>
      <div className="copilot-state"><span className={status.connected ? 'state-dot configured' : 'state-dot'} /> <b>{status.connected ? 'GitHub account connected' : 'Not connected'}</b></div>
      <p>{status.message}</p>
      <div className="copilot-facts">
        <div><small>Backend feature flag</small><b>{status.enabled ? 'Enabled' : 'Disabled'}</b></div>
        <div><small>GitHub OAuth app</small><b>{status.oauthConfigured ? 'Configured' : 'Credentials required'}</b></div>
        <div><small>SDK runtime</small><b>{status.runtimeStarted ? 'Started' : 'Starts on first request'}</b></div>
      </div>
      <div className="copilot-actions">
        {status.connected
          ? <button type="button" onClick={disconnect} disabled={busy}>{busy ? 'Disconnecting…' : 'Disconnect GitHub'}</button>
          : <a className="copilot-connect" href="/api/copilot/oauth/start" aria-disabled={!status.oauthConfigured || !status.enabled}>Connect GitHub account ↗</a>}
        <button type="button" className="copilot-refresh" onClick={() => void refresh()}>Refresh status</button>
      </div>
      <div className="copilot-checklist"><b>Backend setup required</b><ol>
        <li>Create a GitHub OAuth App and set its callback URL to <code>/api/copilot/oauth/callback</code>.</li>
        <li>Set <code>GITHUB_OAUTH_CLIENT_ID</code> and <code>GITHUB_OAUTH_CLIENT_SECRET</code> as backend secrets.</li>
        <li>Set <code>GITHUB_OAUTH_REDIRECT_URI</code> to the exact registered callback URL.</li>
        <li>Set <code>COPILOT_ENABLED=true</code> only after verifying account eligibility and runtime setup.</li>
        <li>Use HTTPS and set <code>COPILOT_COOKIE_SECURE=true</code> in production.</li>
      </ol></div>
      <p className="copilot-warning">The OAuth flow uses a short-lived, in-memory server session and an HttpOnly, SameSite=Lax cookie. Restarting the backend clears connected sessions. Use a persistent encrypted session store and HTTPS before production or multi-instance deployment. Each GitHub user needs eligible Copilot access.</p>
    </>}
  </section>;
}
