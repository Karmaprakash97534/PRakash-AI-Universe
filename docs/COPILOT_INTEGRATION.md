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
2. The current provider uses the backend process identity (interactive signed-in account or supported token environment variable). Per-user OAuth and token isolation are still required before multi-user SaaS use.
3. Credentials remain server-side. Never put tokens in React, local storage, source control, or browser logs.
4. The current chat adapter creates a fresh, isolated session per request. The SDK runs in `EMPTY` mode to avoid granting coding-agent tools to the chat UI.
5. The existing `/api/chat` endpoint routes explicit `github-copilot` provider requests to the SDK. Responses currently return after completion (not streamed).
6. Copilot is a separate, explicit provider option in AI Studio and AI Code Assistant. It is not used by compare mode.

## Required setup before enabling Copilot requests

- Register a GitHub OAuth App for the deployed application and configure its exact callback URL.
- Supply OAuth client ID and client secret through backend environment variables or a secret manager.
- Confirm the Copilot plan/organization policy for each user.
- Verify the matching SDK native runtime classifier for the deployment OS/architecture. This repository currently includes the Linux x64 runtime classifier.
- Add HTTPS, CSRF/state validation, secure session handling, rate limits, and a clear disconnect/revoke flow.

## Repository implementation status (2026-12-27)

The backend now includes the official `com.microsoft:copilot-sdk` Java dependency and its matching `com.microsoft:copilot-sdk-runtime` Linux x64 artifact. `CopilotProviderService` starts the runtime lazily, creates a fresh session for each request, and uses `CopilotClientMode.EMPTY` so the chat integration does not enable coding-agent tools. `/api/chat` accepts `github-copilot`, `copilot`, and `microsoft-copilot` as provider identifiers. AI Studio and AI Code Assistant expose Copilot as an explicit provider choice. `GET /api/copilot/status` reports configuration, whether the SDK runtime has started, and whether requests are enabled by configuration; it never returns token values.

The adapter has not yet been validated against a real Copilot account or a deployed runtime. CI compilation is the current verification target. Streaming, GitHub OAuth, per-user token isolation, account entitlement validation, and production session management remain future work.

## Current status

**SDK adapter implemented; live account validation is pending.** `COPILOT_ENABLED` defaults to `false`. Enable it only in a local or controlled backend after authenticating an eligible account. The repository does not include your OAuth client credentials or a deployed runtime. Do not describe Copilot as production-ready or multi-user-ready until OAuth, token isolation, runtime validation, and end-to-end tests are complete.

For local experiments, GitHub documents interactive signed-in-user authentication and environment-variable authentication. For a multi-user web product, use the documented OAuth approach and pass each user's token to that user's Copilot SDK client/session. Organization server-to-server authentication is subject to organization policy and billing configuration.

## SDK package transition

The upstream SDK repository currently announces a phased move from `github/copilot-sdk` to `microsoft/copilot-sdk`. Existing package names and namespaces may remain during the transition; follow the current official quickstart and authentication guide when implementing. Do not guess a package version or hard-code an obsolete namespace.

## Product and cost note

A Copilot subscription or approved organization configuration is required for the corresponding authentication modes. Bring-your-own-key is a separate route and does not mean a user's Copilot subscription can be bypassed. Keep Copilot clearly labeled as an optional, separately authenticated provider.
