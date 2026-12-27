# PRakash AI Universe — Zero-Budget Startup Execution Plan

**Founder direction:** All-in-one AI workspace  
**Launch market:** India first, then international  
**Initial cash budget:** ₹0  
**Current status:** Product starter / pre-validation. This is not yet a registered company or a hosted paid SaaS.

## 1. Product strategy

Build one workspace with three connected product lines:

1. **AI Tools:** provider-backed chat, prompt workflows, content helpers and media utilities.
2. **Developer & QA Platform:** coding help, project scaffolds, test-case generation, API test scaffolds and debugging support.
3. **Business Automation:** repeatable workflows for small businesses, initially delivered as guided templates and assisted setup.

Do not try to launch every feature as a polished commercial product at once. The first wedge is **AI QA + Developer Assistant for small Indian software teams** because it is narrow enough to validate and matches the existing repository.

## 2. First customer and problem

**Initial customer profile**
- Small software agencies and product teams (roughly 2–30 engineers).
- Freelance web developers who need repeatable QA.
- Early-stage founders without a dedicated QA engineer.

**Problems to validate**
- Writing and maintaining test cases takes too much time.
- API regression checks are inconsistent.
- Bug reports lack reproducible steps and evidence.
- Teams need a quick starting point for Selenium / Playwright / REST Assured tests.

Do not assume these are proven customer needs. Interview potential users before spending money or expanding scope.

## 3. MVP scope

### Include in the first pilot
- Requirements-to-test-case drafting.
- Bug report drafting from supplied reproduction details.
- API test scaffold generation (Postman / REST Assured / Playwright API).
- Selenium / Playwright test-code drafting.
- Provider selection with clear configuration and cost notices.
- Copy/export of generated outputs.
- Feedback link and a simple way to report incorrect output.

### Keep out of the first paid pilot
- Claims of fully autonomous testing or guaranteed bug detection.
- Running generated code against customer systems without explicit authorization.
- Production Copilot account support until real-account end-to-end tests are complete.
- Multi-tenant team accounts, billing, sensitive customer data storage and enterprise SLAs.
- Paid video processing or expensive hosted AI inference.

Generated code must be reviewed and tested by a qualified person before use. The current project generates scaffolds and learning material; it does not automatically execute every generated test against a customer's application.

## 4. Zero-budget operating model

- Keep the code open source under the repository's MIT license; check third-party library and model licenses separately.
- Offer local inference through Ollama as the no-per-token-cost path. Users still need compatible hardware, electricity and storage.
- Let users bring their own API key for hosted providers. Explain that provider charges are paid by the user and never expose keys in the browser or repository.
- Use free hosting only for a non-sensitive demo if its current limits and terms fit. Do not promise always-on uptime or free production capacity.
- Collect feedback without collecting passwords, API keys, production secrets or unnecessary personal/customer data.
- Avoid paid ads, paid APIs, loans and company-registration expenses until there is evidence of demand.

A ₹0 budget means the founder's time and any existing device/internet are the main inputs; it does not mean production hosting, AI inference, payment processing or compliance will remain free.

## 5. Customer validation — first 7 days

Speak to at least 15 potential users. Ask:
1. How do you currently create test cases and API regression checks?
2. Which part takes the most time each week?
3. What tools do you already pay for, if any?
4. What happens when a bug reaches production?
5. Would you test a small tool that drafts test cases and automation scaffolds? Why or why not?
6. What would need to be true before you trust it on a real project?

Record anonymized answers and count repeated problems. Do not pitch a subscription before understanding the workflow.

**Validation gate:** Continue with the QA wedge only if at least 5 interviewees independently describe a similar painful problem and at least 3 agree to try a prototype. These are founder targets, not market statistics.

## 6. First 30-day execution

| Period | Deliverable | Evidence of completion |
|---|---|---|
| Days 1–7 | 15 customer interviews and problem summary | Anonymized notes and top 3 repeated pains |
| Days 8–14 | Polish QA MVP flows and add feedback capture | Working demo; outputs copied/exported; feedback path tested |
| Days 15–21 | Run a small pilot with 5–10 users | Usage notes, failure examples and user feedback |
| Days 22–30 | Fix top issues and test willingness to pay | At least 3 explicit pilot/paid-trial conversations |

Do not treat sign-ups, likes or AI-generated demo outputs as proof of willingness to pay. A real pilot user completing a workflow is stronger evidence.

## 7. Initial pricing experiments

Pricing is not finalized. Test willingness to pay only after users have tried the product.

- Free community tier: local model / user-provided provider configuration, limited convenience features.
- Starter experiment: ₹99/month introductory offer, with explicit duration and renewal price.
- Pro experiment: ₹299/month only after a measurable higher-value feature exists.
- Assisted QA setup: quote per small, clearly scoped project.

Never advertise unlimited AI usage at ₹99 unless costs are capped and sustainable. Disclose that third-party AI providers may charge users separately when they bring their own API keys. No checkout or billing is currently connected.

## 8. Weekly metrics

Track:
- Number of customer conversations.
- Number of users who complete one QA workflow.
- Repeat usage within 7 days.
- Generated output acceptance / correction rate.
- Time saved as reported by users.
- Pilot users willing to pay.
- AI inference cost per completed workflow (where measurable).
- Support and failure reports.

The first milestone is **5 active pilot users**, not a revenue forecast.

## 9. Trust, privacy and safety requirements before paid launch

- Never log or store customer API keys in plaintext.
- Do not send customer code or data to a provider without clear disclosure and user choice.
- Add data deletion and retention controls before storing customer project data.
- Require users to have authorization before testing any target application.
- Keep cybersecurity features defensive and lab-scoped.
- Add authentication, authorization, encrypted durable sessions, shared rate limiting, HTTPS, monitoring, backups and incident handling before multi-user production.
- Perform end-to-end testing of provider flows, Copilot OAuth, task controls and video export.
- Obtain appropriate legal/accounting advice before incorporation, tax, GST, contracts or paid operations.

## 10. India startup registration — later milestone

Do not spend the initial ₹0 budget on incorporation before validating demand. DPIIT recognition is for eligible incorporated/registered entities; a project or informal sole-proprietor setup alone is not enough. Current Startup India guidance lists eligible entity types and says the official DPIIT recognition application has no government fee, but incorporation, professional, compliance and operating costs may still apply. Check current eligibility and documents on the official portals before applying.

- [Startup India — DPIIT recognition](https://www.startupindia.gov.in/content/sih/en/startupgov/startup_recognition_page.html)
- [National Single Window System](https://www.nsws.gov.in/)
- [Startup Telangana](https://startup.telangana.gov.in/)

## 11. Immediate next actions

1. Founder: contact 5 testers/developers and schedule short interviews.
2. Repository: polish the QA workflow and add a privacy-conscious feedback route.
3. Founder: record the top repeated problem and share anonymized findings.
4. Team: choose the next feature only from pilot feedback.
5. Do not claim the product is production-ready, fully autonomous or already earning revenue.

## Status log

- [x] Product direction selected: all-in-one AI workspace.
- [x] Budget constraint selected: ₹0 / open-source-first.
- [x] Market sequence selected: India first, then worldwide.
- [x] Local Customer Research Hub added to the workspace (browser-only storage; not a remote feedback service).
- [x] Customer discovery interview guide and outreach templates added.
- [x] README updated with research workflow and privacy limitations.
- [ ] 15 customer interviews completed.
- [ ] QA MVP pilot validated by external users.
- [ ] First paying customer.
- [ ] Production security and billing readiness.
