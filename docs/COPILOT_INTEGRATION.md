# GitHub Copilot / Microsoft Copilot SDK integration plan

## Supported integration path

Use the official Copilot SDK rather than reverse-engineering private endpoints or treating Copilot like a generic OpenAI-compatible API. The SDK is transitioning from the GitHub organization to the Microsoft organization; package names and documentation may change during that phased transition. Check the official quickstart before pinning a dependency.

Official references:
- https://docs.github.com/en/copilot/get-started/sdk-quickstart
- https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate
- https://docs.github.com/en/copilot/how-tos/copilot-sdk/setup/choosing-a-setup-path
- https://github.com/microsoft/copilot-sdk (SDK repository and transition notice)

## Proposed architecture for PRakash AI Universe

1. Add a dedicated backend Copilot adapter. Keep all Copilot SDK and CLI communication on the server side.
2. Add a GitHub OAuth sign-in flow. Each user must authorize with their own GitHub identity and eligible Copilot entitlement, or use an organization-approved server-to-server setup.
3. Store OAuth client secrets and session credentials only in server-side environment/secret storage. Never put them in React, local storage, source control, or browser logs.
4. Create per-user Copilot sessions. Do not share one user's access token or conversation state with another user.
5. Stream response events to the React UI through a backend endpoint. Apply request limits, timeouts, cancellation, audit-safe error handling, and explicit user consent before invoking tools.
6. Expose Copilot as a separate provider option alongside Ollama and the existing OpenAI-compatible provider. Do not silently route prompts to Copilot.

## Required setup before enabling live login

- Register a GitHub OAuth App for the deployed application and configure its exact callback URL.
- Supply OAuth client ID and client secret through backend environment variables or a secret manager.
- Confirm the Copilot plan/organization policy for each user.
- Install and validate a compatible Copilot CLI/SDK runtime in the backend deployment environment.
- Add HTTPS, CSRF/state validation, secure session handling, rate limits, and a clear disconnect/revoke flow.

## Repository implementation status (2026-12-27)

A setup-only backend endpoint is available at `GET /api/copilot/status`. It reports whether `COPILOT_ENABLED` is set, whether a supported token environment variable is present, the configured CLI command, and whether live requests are enabled. It never returns token values. A React setup panel displays this information.

This endpoint does **not** validate token authenticity, invoke the CLI, create an SDK session, or send prompts. `liveRequestsEnabled` deliberately remains `false`. The current implementation is a configuration/readiness foundation only.

## Current status

**Research and architecture only — live Copilot authentication and inference are not enabled yet.** The repository does not currently contain an OAuth App client ID/secret, callback domain, or deployed backend runtime for the Copilot CLI. The status panel does not replace those prerequisites. Do not display a connected status or promise Copilot requests until the OAuth flow and SDK session are tested end-to-end.

For local experiments, GitHub documents interactive signed-in-user authentication and environment-variable authentication. For a multi-user web product, use the documented OAuth approach and pass each user's token to that user's Copilot SDK client/session. Organization server-to-server authentication is subject to organization policy and billing configuration.

## SDK package transition

The upstream SDK repository currently announces a phased move from `github/copilot-sdk` to `microsoft/copilot-sdk`. Existing package names and namespaces may remain during the transition; follow the current official quickstart and authentication guide when implementing. Do not guess a package version or hard-code an obsolete namespace.

## Product and cost note

A Copilot subscription or approved organization configuration is required for the corresponding authentication modes. Bring-your-own-key is a separate route and does not mean a user's Copilot subscription can be bypassed. Keep Copilot clearly labeled as an optional, separately authenticated provider.
