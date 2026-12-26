# GitHub Copilot / Microsoft Copilot SDK integration plan

## Supported integration path

Use the official Copilot SDK rather than reverse-engineering private endpoints or treating Copilot like a generic OpenAI-compatible API. The SDK is transitioning from the GitHub organization to the Microsoft organization; package names and documentation may change during that phased transition. Check the official quickstart before pinning a dependency.

Official references:
- https://docs.github.com/en/copilot/get-started/sdk-quickstart
- https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate
- https://docs.github.com/en/copilot/how-tos/copilot-sdk/setup/choosing-a-setup-path
- https://github.com/microsoft/copilot-sdk (SDK repository and transition notice)

## Implemented architecture for PRakash AI Universe

1. The Spring Boot backend includes `CopilotProviderService`, backed by the official Microsoft Copilot Java SDK. The SDK runtime is started lazily on the first request and shut down with the application.
2. GitHub OAuth endpoints are implemented. The callback validates a one-time OAuth state against both a server-side pending entry and an HttpOnly browser-bound state cookie, then stores the returned token in a short-lived in-memory server session. An HttpOnly, SameSite=Lax cookie identifies that session; the token is never returned to React. A separate Copilot SDK client is created for each authenticated user's request and stopped after the response.
3. Credentials remain server-side. Never put tokens in React, local storage, source control, or browser logs.
4. The current chat adapter creates a fresh, isolated session per request. The SDK runs in `EMPTY` mode to avoid granting coding-agent tools to the chat UI.
5. The existing `/api/chat` endpoint routes explicit `github-copilot` provider requests to the SDK. Responses currently return after completion (not streamed).
6. Copilot is a separate, explicit provider option in AI Studio and AI Code Assistant. It is not used by compare mode.

## Required setup before enabling Copilot requests

- Register a GitHub OAuth App for the deployed application and configure its exact callback URL.
- Supply OAuth client ID and client secret through backend environment variables or a secret manager.
- Confirm the Copilot plan/organization policy for each user.
- Verify the matching SDK native runtime classifier for the deployment OS/architecture. This repository currently includes the Linux x64 runtime classifier.
- Serve over HTTPS and set `COPILOT_COOKIE_SECURE=true`.
- Replace the in-memory session map with a persistent encrypted session store before multi-instance or production use; add rate limits, CSRF protection for state-changing endpoints, token revocation, and session monitoring.

## Repository implementation status (2026-12-27)

The backend now includes the official `com.microsoft:copilot-sdk` Java dependency and its matching `com.microsoft:copilot-sdk-runtime` Linux x64 artifact. `CopilotProviderService` starts the runtime lazily, creates a fresh session for each request, and uses `CopilotClientMode.EMPTY` so the chat integration does not enable coding-agent tools. `/api/chat` accepts `github-copilot`, `copilot`, and `microsoft-copilot` as provider identifiers. AI Studio and AI Code Assistant expose Copilot as an explicit provider choice. `GET /api/copilot/status` reports configuration, whether the SDK runtime has started, and whether requests are enabled by configuration; it never returns token values.

The adapter has not yet been validated against a real Copilot account or a deployed runtime. CI compilation is the current verification target. Streaming, real account entitlement validation, encrypted persistent session management, multi-instance support, and production security review remain future work. Disconnect now removes the local session and attempts GitHub OAuth token revocation; the latest DELETE-request implementation is awaiting a green CI run.

## Current status

**SDK adapter implemented; live account validation is pending.** `COPILOT_ENABLED` defaults to `false`. Enable it only in a local or controlled backend after authenticating an eligible account. The repository does not include your OAuth client credentials or a deployed runtime. OAuth connect/disconnect and per-request token isolation are implemented as an experimental prototype, but the in-memory session store is not durable and the flow has not been validated against a real Copilot account. Do not describe Copilot as production-ready or SaaS-ready until real-account end-to-end tests, persistent encrypted sessions, token revocation, runtime validation, and security review are complete.

For local experiments, GitHub documents interactive signed-in-user authentication and environment-variable authentication. For a multi-user web product, use the documented OAuth approach and pass each user's token to that user's Copilot SDK client/session. Organization server-to-server authentication is subject to organization policy and billing configuration.

## SDK package transition

The upstream SDK repository currently announces a phased move from `github/copilot-sdk` to `microsoft/copilot-sdk`. Existing package names and namespaces may remain during the transition; follow the current official quickstart and authentication guide when implementing. Do not guess a package version or hard-code an obsolete namespace.

## Product and cost note

A Copilot subscription or approved organization configuration is required for the corresponding authentication modes. Bring-your-own-key is a separate route and does not mean a user's Copilot subscription can be bypassed. Keep Copilot clearly labeled as an optional, separately authenticated provider.
## Automated safety checks

The backend test suite includes checks that Copilot is disabled by default, a user token is required before a per-user Copilot client can start, the status response does not expose session identifiers or access tokens, and chat requests reject blank or oversized prompts. GitHub Actions runs `mvn -B verify` so backend tests execute as part of CI rather than packaging with tests skipped.

These tests are focused unit-level safeguards; they do not prove a real GitHub OAuth round trip, Copilot entitlement, encrypted persistence, token revocation, or multi-instance behavior. OAuth access tokens are currently held in an in-memory server map and are lost on restart. Persistent encrypted session storage, automated expiry cleanup, real-account end-to-end verification, and production security review remain required before production use. Disconnect attempts remote token revocation after immediately invalidating the local session.
## Disconnect and token revocation

When a user disconnects Copilot, the backend now removes the browser session from its local session map first, then attempts to revoke that individual OAuth app token through GitHub's `DELETE /applications/{client_id}/token` endpoint using OAuth app Basic Authentication. A remote revocation failure does not restore or retain the local session. Users can also review/revoke the OAuth app under GitHub Settings → Applications. This behavior follows GitHub's documented OAuth authorization endpoints: https://docs.github.com/en/rest/apps/oauth-applications.


## Additional OAuth hardening (2026-12-27)

- Removed the API controller's wildcard `Access-Control-Allow-Origin: *` annotation. The current React app uses same-origin relative API paths; if a separate frontend origin is introduced, configure a specific trusted origin and credential policy rather than restoring wildcard CORS.
- Pending OAuth states and expired in-memory sessions are opportunistically cleaned when new authorization flows begin. Active pending-state and session maps have upper bounds to reduce unbounded memory growth.
- Added unit tests for browser-bound OAuth state mismatch, expired state rejection, and missing OAuth credentials.
- These are process-local safeguards only. They do not replace a distributed rate limiter, encrypted persistent storage, scheduled cleanup, or production security review.


## Request throttling (2026-12-27)

The API now applies a process-local fixed-window limit of 30 chat requests per remote address per minute and 10 OAuth-start requests per remote address per 10 minutes. It uses the servlet connection's remote address and deliberately does not trust arbitrary `X-Forwarded-For` headers. Behind a reverse proxy, configure the framework/container's trusted-proxy handling before relying on client-IP limits. The limiter is in-memory and instance-local; use a shared distributed limiter and trusted proxy configuration for multi-instance production deployments. These limits are a basic abuse safeguard, not a substitute for a production WAF, account-level quotas, or monitoring.


## Rate limiter implementation note (2026-12-27)

The API controller now receives the rate limiter through Spring dependency injection so the application shares one limiter service across controller requests. The limiter serializes updates to its bounded in-memory key map, expires each key according to its own window, and throttles full-map cleanup to avoid scanning the entire map on every request. This remains process-local: it does not coordinate limits across multiple backend replicas and is not a replacement for Redis-backed quotas or edge protection.


## Session lifecycle tests (2026-12-27)

Added unit coverage confirming expired user sessions are rejected and removed when accessed, and logout invalidates the local session immediately even when GitHub OAuth credentials are not configured (the remote revocation request is therefore skipped). These tests cover the current in-memory lifecycle only; they do not establish persistence across restarts, encryption at rest, or multi-instance session sharing.


## Per-user session isolation coverage (2026-12-27)

Added a focused unit test that seeds two independent server-side sessions, verifies each resolves only its own token, logs out one session, and confirms the other session remains valid. This tests in-process session-map isolation; it is not a substitute for authenticated multi-user integration tests or durable encrypted storage.
