# PRakash AI Universe

A unified AI workspace starter for AI tools, developer workflows, QA automation scaffolds, and business workflow experiments in one dashboard. See [the zero-budget startup execution plan](docs/STARTUP_EXECUTION_PLAN.md) for the India-first validation roadmap.

## Current features
- React + TypeScript single-window workspace with a searchable quick-launch panel for all modules.
- Java 21 + Spring Boot API.
- Real Ollama chat integration through `/api/chat`.
- OpenAI-compatible chat-completions integration through `/api/chat`.
- Compare mode that requests both configured providers and returns each result or a provider-specific error.
- Task Center runs up to 10 independent prompts concurrently against the selected configured AI provider, with per-task status and results (in-memory for the current page session).\n- Customer Research Hub records discovery notes locally in the current browser and exports JSON/CSV; it does not submit or sync feedback to a server.\n- Free browser-based video editor powered by FFmpeg WebAssembly: trim clips, remove audio, resize output, and export MP4. Video processing stays on the user's device; the engine is fetched from a public CDN on first export.
- Technology directory covering programming, frontend/backend, DevOps, AWS/cloud, QA/testing, Linux, and authorized cybersecurity learning.
- AI project generator for Java/Spring Boot, Python/FastAPI/Django, and selected full-stack combinations (generates starter plans and code snippets; does not create files automatically).
- API automation framework builder for REST Assured, Playwright API, Pytest, Postman collections, and Cypress (generates scaffolding text; does not execute tests).
- Resume and interview coach for ATS feedback, job-description tailoring, mock interviews, and project explanations.
- Defensive cybersecurity learning lab with guided tracks and progress tracking.
- Browser video editor with clip trimming, audio controls, filters, title overlays, timed subtitles, multi-clip assembly, and MP4 export (browser/device limitations apply; export should be tested on target devices).
- Docker Compose development starter.

## Requirements
- Java 21 and Maven, or Docker.
- Node.js 20+ and npm, or Docker.
- Ollama with a downloaded model for local inference, and/or an API key for an OpenAI-compatible provider.

## Run locally
1. Start Ollama and download a model: `ollama pull llama3.2`.
2. Start the backend from `backend`: `mvn spring-boot:run`.
3. Start the frontend from `frontend`: `npm install && npm run dev`.
4. Open the Vite URL shown in the terminal (normally http://localhost:5173).

For an OpenAI-compatible provider, set `OPENAI_API_KEY`, and optionally `OPENAI_BASE_URL` and `OPENAI_MODEL`, in the backend environment before starting Spring Boot. Never put provider keys in frontend code or commit real keys.

## Docker note
When the backend runs inside Docker and Ollama runs on the host, set `OLLAMA_BASE_URL=http://host.docker.internal:11434`. Host networking details can vary by operating system. The included Compose file is a development starter, not a production deployment configuration.

## Task Center and free video editor
Open Task Center to enter one prompt per line (up to 10) and run up to three concurrently. You can pause/resume the queue, cancel individual running requests or the whole batch, retry failed/cancelled tasks, filter statuses, and export/import JSON or export CSV. Up to 30 task records are saved in this browser's local storage. Refreshing or closing the page stops active work; queued/running records are marked for retry when history is loaded again. Open Video Editor in the dashboard, choose a video, set trim start/end, optionally remove audio or resize, then export MP4. No paid editing API is required. Browser memory and device performance limit video size. The FFmpeg WebAssembly engine downloads from unpkg on first export.

## GitHub Copilot OAuth setup (experimental)
Set these variables on the backend only: `GITHUB_OAUTH_CLIENT_ID`, `GITHUB_OAUTH_CLIENT_SECRET`, `GITHUB_OAUTH_REDIRECT_URI` (exact registered callback), `FRONTEND_URL`, `COPILOT_ENABLED=true` only after local setup and eligibility checks, and `COPILOT_COOKIE_SECURE=true` when served over HTTPS. The current OAuth session is short-lived and stored in backend memory; restarting the backend logs users out. Do not deploy this flow as a multi-user SaaS authentication system yet. Never commit OAuth secrets.

## API
- `GET /api/health`
- `GET /api/copilot/status`
- `GET /api/copilot/oauth/start`
- `GET /api/copilot/oauth/callback`
- `POST /api/copilot/logout`
- `POST /api/chat` with JSON: `{"message":"Explain Java interfaces","provider":"ollama","compare":false}`
- Set `compare:true` to request both Ollama and the OpenAI-compatible provider.

## GitHub Copilot (optional, experimental)
The official Microsoft Copilot Java SDK is integrated as an optional provider. The workspace includes a GitHub OAuth connect/disconnect flow; each browser session is mapped to its own server-side token and a separate SDK client is created for each request. This is experimental and not production-ready: the session store is in-memory, there is no encrypted persistent session store or multi-instance support, and a real eligible Copilot account has not yet been end-to-end tested. See [docs/COPILOT_INTEGRATION.md](docs/COPILOT_INTEGRATION.md).

## Startup validation\nSee [docs/STARTUP_EXECUTION_PLAN.md](docs/STARTUP_EXECUTION_PLAN.md) for the initial customer profile, MVP scope, 30-day validation plan, pricing experiments, and pre-launch requirements. Use [docs/CUSTOMER_DISCOVERY_KIT.md](docs/CUSTOMER_DISCOVERY_KIT.md) for outreach messages and interview questions. The in-app Customer Research Hub is a local notebook only; it does not collect feedback centrally. This repository is still a product starter, not a registered company or hosted paid SaaS.\n\n## Pricing concept only
- Proposed 10-day free trial.
- Proposed ₹99/month for the next 3 paid months.
- No checkout or billing is connected. Renewal pricing and terms must be disclosed before a paid launch.

## Security scope
Cybersecurity tools and learning material are intended only for authorized labs, defensive security, secure coding, and systems you own or have permission to test.

## License
MIT. See [LICENSE](LICENSE).


## Release readiness
This repository is an active starter project, not a finished hosted SaaS product. CI verifies the frontend TypeScript/Vite build and backend Maven packaging/tests. Before a public paid launch, configure and test real AI provider credentials, validate Copilot OAuth with an eligible account, perform end-to-end browser testing (including video export and batch controls), add production authentication and durable encrypted sessions, use shared/distributed rate limiting, configure HTTPS and secret management, deploy the services, add monitoring/backups, and integrate a payment provider with clear billing terms. The proposed trial and ₹99 pricing are UI/product concepts only; no payments are processed by this repository.
