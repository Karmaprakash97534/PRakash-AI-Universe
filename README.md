# PRakash AI Universe

A unified AI workspace starter that brings provider-backed chat, response comparison, and a developer-tool directory into one dashboard.

## Current features
- React + TypeScript single-window workspace with a searchable quick-launch panel for all modules.
- Java 21 + Spring Boot API.
- Real Ollama chat integration through `/api/chat`.
- OpenAI-compatible chat-completions integration through `/api/chat`.
- Compare mode that requests both configured providers and returns each result or a provider-specific error.
- Task Center runs up to 10 independent prompts concurrently against the selected configured AI provider, with per-task status and results (in-memory for the current page session).\n- Free browser-based video editor powered by FFmpeg WebAssembly: trim clips, remove audio, resize output, and export MP4. Video processing stays on the user's device; the engine is fetched from a public CDN on first export.
- Technology directory covering programming, frontend/backend, DevOps, AWS/cloud, QA/testing, Linux, and authorized cybersecurity learning.
- AI project generator for Java/Spring Boot, Python/FastAPI/Django, and selected full-stack combinations (generates starter plans and code snippets; does not create files automatically).
- API automation framework builder for REST Assured, Playwright API, Pytest, Postman collections, and Cypress (generates scaffolding text; does not execute tests).
- Resume and interview coach for ATS feedback, job-description tailoring, mock interviews, and project explanations.
- Defensive cybersecurity learning lab with guided tracks and progress tracking.
- Browser video editor with clip trimming, audio controls, filters, title overlays, timed subtitles, multi-clip assembly, and MP4 export (browser/device limitations apply).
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

## Free video editor
Open Task Center to enter one prompt per line (up to 10) and run them concurrently with your selected provider. Results remain in page memory until refresh. Open Video Editor in the dashboard, choose a video, set trim start/end, optionally remove audio or resize, then export MP4. No paid editing API is required. Browser memory and device performance limit video size. The FFmpeg WebAssembly engine downloads from unpkg on first export.

## API
- `GET /api/health`
- `POST /api/chat` with JSON: `{"message":"Explain Java interfaces","provider":"ollama","compare":false}`
- Set `compare:true` to request both Ollama and the OpenAI-compatible provider.

## Planned, not yet integrated
GitHub Copilot, Microsoft Copilot, Gemini, Claude, image/audio generation, RAG/vector search, user authentication, persistent task queues, and payment processing are not active integrations in this starter. Some providers require their own OAuth, subscription, or product-specific APIs; they cannot be enabled by simply entering a generic API key. The verified GitHub Copilot SDK integration architecture and prerequisites are documented in [docs/COPILOT_INTEGRATION.md](docs/COPILOT_INTEGRATION.md).

## Pricing concept only
- Proposed 10-day free trial.
- Proposed ₹99/month for the next 3 paid months.
- No checkout or billing is connected. Renewal pricing and terms must be disclosed before a paid launch.

## Security scope
Cybersecurity tools and learning material are intended only for authorized labs, defensive security, secure coding, and systems you own or have permission to test.

## License
MIT. See [LICENSE](LICENSE).
