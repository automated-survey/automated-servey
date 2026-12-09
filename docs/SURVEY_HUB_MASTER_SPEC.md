# SURVEY HUB
## Product Specification, Architecture, GitHub Structure & Claude Code Prompts

**Project type:** Personal-use web application  
**Primary goal:** Manage multiple legitimate online survey platforms from one dashboard  
**Automation level:** Workflow automation with human approval  
**Initial deployment:** Local machine (`localhost`) using Docker Compose

---

# 1. Product Vision

Survey Hub is a personal web-based survey management and workflow assistance platform. It helps one individual organize survey platforms, discover available surveys from permitted sources, understand survey questions, track earnings, and manage repetitive workflows.

It is not a survey provider and does not create artificial survey responses.

## Core objectives

1. Manage multiple survey platforms from one dashboard.
2. Discover and organize surveys where access and integration are authorized.
3. Translate English survey questions into Vietnamese.
4. Explain ambiguous questions and unfamiliar terminology.
5. Maintain a user-controlled profile containing verified information.
6. Assist with permitted browser workflows.
7. Track survey status, time spent, rewards, and withdrawals.
8. Notify the user when a survey or manual action requires attention.

## Operating principles

- The user remains in control of personal answers and survey submissions.
- Never fabricate identity, demographics, opinions, preferences, or personal experiences.
- Never create multiple accounts to evade platform restrictions.
- Never bypass CAPTCHA, anti-bot controls, authentication, or access restrictions.
- Respect each provider's terms, access controls, and applicable privacy requirements.
- Do not assume a platform offers a public API or permits scraping/automation.
- Clearly label mock integrations and unverified data.
- Keep the application local-first during the initial development stage.

---

# 2. Recommended Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js, React, TypeScript | Web dashboard and user interface |
| UI | Tailwind CSS, shadcn/ui | Design system and components |
| Backend | Python, FastAPI | REST API and business logic |
| Validation | Pydantic | Request/response validation |
| ORM | SQLAlchemy | Database access |
| Database | PostgreSQL | Persistent application data |
| Migrations | Alembic | Database schema changes |
| Browser automation | Playwright | User-authorized browser assistance |
| AI | Anthropic Claude API | Translation, explanation, classification |
| Scheduler | APScheduler initially | Scheduled discovery and health checks |
| Infrastructure | Docker Compose | Local development environment |
| Backend tests | Pytest | Unit and integration testing |
| Browser tests | Playwright Test | End-to-end testing |

Use a modular monolith initially. Keep modules independent without introducing microservices prematurely.

---

# 3. System Architecture

```mermaid
flowchart TD
    A["Next.js Dashboard"] --> B["FastAPI Backend"]
    B --> C["Platform Manager"]
    B --> D["AI Assistant"]
    B --> E["Workflow Engine"]
    B --> F["PostgreSQL"]

    C --> G["Platform Adapter Registry"]
    G --> H["YouGov Adapter"]
    G --> I["Toluna Adapter"]
    G --> J["ySense Adapter"]

    E --> K["Browser Worker"]
    K --> L["Playwright"]
    L --> M["Authorized Survey Website"]

    D --> N["Translation"]
    D --> O["Question Explanation"]
    D --> P["Question Classification"]

    G --> Q["Permitted Survey Metadata"]
    Q --> B
    B --> R["User Review & Notification"]
```

## Architecture boundaries

- **Frontend:** presentation, navigation, user interactions.
- **Backend API:** authentication, validation, business logic.
- **Services:** application use cases.
- **Repositories:** database persistence.
- **Platform adapters:** provider-specific integration logic.
- **Browser worker:** isolated browser sessions and permitted browser assistance.
- **AI provider layer:** model-independent AI interface.
- **Scheduler:** background jobs and execution state.
- **Database:** persistent records and audit history.

Browser automation must run separately from the API process so a browser crash or timeout does not take down the dashboard.

---

# 4. Functional Modules

## 4.1 Dashboard

Display:
- Number of configured platforms.
- Surveys discovered.
- Surveys in progress.
- Completed surveys.
- Pending rewards.
- Confirmed rewards.
- Earnings over time.
- Recent survey activity.
- Platform connection status.
- Automation activity.
- Notifications.

## 4.2 Survey Discovery

Features:
- Discover surveys from permitted sources.
- Manual survey entry.
- Search, sort, and filter.
- Filter by platform, status, reward, duration, and date.
- Detect duplicate surveys.
- Store source and discovery timestamp.
- Track expiration and availability when known.
- Clearly distinguish missing values from zero values.

## 4.3 Survey Management

Survey statuses:
- Discovered
- Available
- In Progress
- Awaiting User Review
- Completed
- Rejected
- Expired
- Unavailable

Store status history rather than overwriting all historical state.

## 4.4 Browser Assistant

Features:
- Launch a browser session.
- Open user-authorized survey URLs.
- Inspect page structure where permitted.
- Detect survey pages using supported signals.
- Display relevant page context.
- Support user-approved autofill of verified profile fields only where permitted.
- Pause when authentication, consent, or user action is required.
- Stop before submission or personal declarations.

Do not implement CAPTCHA bypass, anti-bot evasion, unauthorized scraping, automated eligibility declarations, or automated submission of AI-generated personal answers.

## 4.5 AI Assistant

Features:
- English-to-Vietnamese translation.
- Question explanation.
- Vocabulary explanation.
- Question classification.
- Identify questions requiring personal experience.
- Retrieve relevant user-approved profile facts.
- Draft wording only from verified user-provided information.
- Ask for missing context rather than inventing answers.

Question categories:
- Demographics
- Shopping behavior
- Product preferences
- Brand awareness
- Lifestyle
- Personal opinions
- Employment
- Household information
- Sensitive information
- Eligibility questions

The user must review all answers and submit them manually.

## 4.6 Personal Profile

Features:
- User-controlled profile.
- Verified facts and preferences.
- Source and last-confirmed timestamp for profile facts.
- Consent controls for AI use.
- Per-platform data-sharing settings.
- Edit and delete controls.
- Avoid storing unnecessary sensitive information.

## 4.7 Earnings Tracker

Track:
- Estimated rewards.
- Confirmed rewards.
- Pending rewards.
- Redeemed or withdrawn rewards.
- Reward currency.
- Points and conversion rates when verified.
- Time spent per survey.
- Effective earnings per hour.

Never treat estimated rewards as confirmed income.

## 4.8 Workflow Manager

Workflow types:
- Survey Discovery
- Connection Health Check
- Survey Availability Check
- Data Synchronization

Controls:
- Start
- Pause
- Resume
- Stop
- Run manually
- View execution history

Requirements:
- Prevent overlapping runs.
- Apply timeouts and retry limits.
- Persist job configuration.
- Recover safely after restart.
- Log every execution.
- Execute only capabilities supported by the relevant adapter.

## 4.9 Platform Manager

Initial registry:
- YouGov
- Toluna
- ySense

Integration modes:
1. Official API.
2. Explicitly authorized web integration.
3. User-assisted browser mode.
4. Manual entry.

Each adapter must declare capabilities and limitations. Do not invent API endpoints, authentication flows, or undocumented provider behavior.

## 4.10 Notifications and Logs

Notifications:
- New survey detected.
- Platform connection issue.
- Workflow failure.
- User approval required.
- Survey unavailable.
- Reward status updated.

Logs:
- Timestamp.
- Workflow ID.
- Platform ID.
- Event type.
- Result.
- Error details with secrets and personal data redacted.

---

# 5. Main Workflow

```mermaid
flowchart TD
    A["Start Workflow"] --> B["Check Configured Platforms"]
    B --> C["Select Supported Adapter"]
    C --> D{"Access Authorized?"}
    D -->|No| E["Skip and Log Limitation"]
    D -->|Yes| F["Discover Permitted Survey Metadata"]
    F --> G["Normalize and Validate"]
    G --> H["Deduplicate"]
    H --> I["Save Survey"]
    I --> J["Notify User"]
    J --> K["User Opens Survey"]
    K --> L["Browser Assistant"]
    L --> M["Translate and Explain"]
    M --> N["User Reviews Truthful Answers"]
    N --> O["User Submits Manually"]
    O --> P["User Confirms Outcome"]
    P --> Q["Update Survey and Earnings"]
```

The application must never claim a survey is available, completed, or paid unless that state is supported by a verified source or explicit user confirmation.

---

# 6. Database Design

Recommended initial tables:

| Table | Purpose |
|---|---|
| users | Local application account |
| user_profiles | User-controlled profile |
| profile_facts | Individual verified facts and provenance |
| platforms | Platform registry |
| platform_sessions | Encrypted session metadata |
| surveys | Normalized survey records |
| survey_events | Survey status history |
| survey_answers | User-confirmed answer records, only when needed |
| automation_jobs | Scheduled job configuration |
| automation_runs | Job execution history |
| automation_logs | Detailed workflow logs |
| earnings | Reward records |
| transactions | Points, redemptions, withdrawals |
| ai_interactions | Minimal AI interaction metadata |
| notifications | User notifications |

## Data integrity rules

- External survey IDs should be unique within a platform when available.
- Store provenance for imported or user-entered data.
- Distinguish estimated, pending, and confirmed rewards.
- Use timestamps consistently, preferably UTC in storage.
- Do not store passwords in plaintext.
- Encrypt sensitive session material.
- Do not store unnecessary identity documents or sensitive personal data.
- Provide deletion and backup/restore procedures.
- Redact credentials and personal data from logs.

---

# 7. GitHub Repository Structure

```text
survey-hub/
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── docker-compose.yml
│
├── docs/
│   ├── PROJECT_OVERVIEW.md
│   ├── PRODUCT_REQUIREMENTS.md
│   ├── SYSTEM_ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── AUTOMATION_WORKFLOWS.md
│   ├── AI_INTEGRATION.md
│   ├── SECURITY.md
│   ├── API_SPECIFICATION.md
│   ├── DEVELOPMENT_ROADMAP.md
│   └── prompts/
│       ├── 00_MASTER_PROMPT.md
│       ├── 01_INITIALIZE_REPOSITORY.md
│       ├── 02_BUILD_DASHBOARD.md
│       ├── 03_SURVEY_MANAGEMENT.md
│       ├── 04_AI_ASSISTANT.md
│       ├── 05_BROWSER_AUTOMATION.md
│       ├── 06_PLATFORM_ADAPTERS.md
│       ├── 07_WORKFLOW_SCHEDULER.md
│       └── 08_SECURITY_QA.md
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── features/
│   │   ├── dashboard/
│   │   ├── surveys/
│   │   ├── platforms/
│   │   ├── automation/
│   │   ├── assistant/
│   │   ├── earnings/
│   │   └── settings/
│   ├── hooks/
│   ├── lib/
│   ├── types/
│   └── tests/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── api/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── integrations/
│   │   │   ├── base/
│   │   │   ├── yougov/
│   │   │   ├── toluna/
│   │   │   └── ysense/
│   │   ├── automation/
│   │   ├── ai/
│   │   └── workers/
│   ├── migrations/
│   └── tests/
│
├── shared/
│   ├── types/
│   └── constants/
│
├── scripts/
│   ├── setup.sh
│   ├── setup.bat
│   └── backup.py
│
└── .github/
    └── workflows/
        ├── frontend-ci.yml
        └── backend-ci.yml
```

This is the target structure, not a requirement to create empty folders all at once. Create modules as they are implemented.

---

# 8. Development Roadmap

## Phase 1 — Foundation
- Initialize repository.
- Set up Next.js.
- Set up FastAPI.
- Configure PostgreSQL and Alembic.
- Configure Docker Compose.
- Build application shell and dashboard.
- Add health checks and tests.

**Exit criteria:** frontend, backend, and database run locally.

## Phase 2 — Survey Management
- Survey CRUD.
- Platform registry.
- Search and filters.
- Status history.
- Earnings records.
- Notifications.

**Exit criteria:** user can manage surveys and earnings without external integrations.

## Phase 3 — AI Assistant
- Anthropic API integration.
- Translation.
- Question explanation.
- Classification.
- Profile context retrieval with consent.
- Safe answer drafting.

**Exit criteria:** AI functions work with mocked tests and configured API access.

## Phase 4 — Browser Automation
- Browser manager.
- Isolated browser worker.
- Page inspection.
- Survey page detection.
- User-approved profile autofill where permitted.
- Human approval checkpoints.
- Session cleanup and logs.

**Exit criteria:** workflow passes tests against a local test website.

## Phase 5 — Platform Integrations
- Review each provider's terms and integration options.
- Implement adapters only for permitted capabilities.
- Add manual/user-assisted fallback.
- Normalize metadata.
- Test failures and duplicate handling.

**Exit criteria:** each claimed integration is verified against an authorized source or explicitly labeled as a mock/manual integration.

## Phase 6 — Optimization
- Improve discovery reliability.
- Improve analytics.
- Backup and recovery.
- Security review.
- Performance testing.
- UI polish.

---

# 9. Environment Configuration

Example `.env.example`:

```bash
APP_NAME=SurveyHub
APP_ENV=development
APP_DEBUG=true

FRONTEND_URL=http://localhost:3000

BACKEND_HOST=0.0.0.0
BACKEND_PORT=8000

DATABASE_URL=postgresql+psycopg://surveyhub:change_me@db:5432/surveyhub

ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=

BROWSER_HEADLESS=false
BROWSER_TIMEOUT=30000

SECRET_KEY=change_me
ENCRYPTION_KEY=

SCHEDULER_ENABLED=true
```

Never commit `.env` or real API keys. Configure a supported Claude model explicitly rather than assuming a model identifier.

---

# 10. Claude Code Prompt Pack

Use the prompts in order. Do not ask Claude Code to implement the entire project in one operation.

## Prompt 00 — Master Development Instructions

```text
You are the lead software architect and senior full-stack engineer responsible for developing Survey Hub.

PRODUCT:
Survey Hub is a personal web-based survey management and workflow assistance platform. It helps one individual manage legitimate online survey platforms, discover surveys from permitted sources, translate and explain questions, track earnings, and manage repetitive workflows.

STACK:
- Next.js, React, TypeScript
- Tailwind CSS, shadcn/ui
- Python, FastAPI, Pydantic
- PostgreSQL, SQLAlchemy, Alembic
- Playwright
- Anthropic Claude API
- Docker Compose
- Pytest and Playwright tests

ARCHITECTURE:
Use a modular monolith. Keep frontend, API, business services, repositories, platform adapters, browser worker, AI services, and scheduler clearly separated.

INTEGRATION RULES:
- Use independent platform adapters.
- Do not assume providers expose public APIs.
- Do not invent API endpoints or authentication methods.
- Use official APIs or explicitly authorized integrations where available.
- Provide manual or user-assisted fallback when integration is unavailable.
- Clearly label mock integrations.

AUTOMATION RULES:
Permitted assistance may include opening authorized pages, inspecting permitted page content, translating questions, explaining terminology, and user-approved profile autofill where allowed.

Never implement fake identities, multiple accounts to evade restrictions, CAPTCHA bypass, anti-bot evasion, unauthorized scraping, fabricated personal answers, automated eligibility declarations, or automated survey submission.

Require human approval for personal declarations, sensitive questions, eligibility confirmation, survey submission, and completion confirmation.

DEVELOPMENT RULES:
1. Inspect the repository before making changes.
2. Read relevant documentation.
3. Explain assumptions and risks.
4. Create a small implementation plan.
5. Implement in testable increments.
6. Run relevant tests and checks.
7. Update documentation.
8. Report changed files, test results, limitations, and next steps.

QUALITY:
- TypeScript strict mode.
- Python type hints.
- Validate API inputs.
- Use structured logging.
- Handle failures explicitly.
- Keep secrets out of source control.
- Add tests for critical business logic.
- Avoid unnecessary dependencies.
- Preserve existing working code.

UI:
Build a polished, responsive dark-mode productivity dashboard with reusable components, clear typography, consistent spacing, accessible controls, and useful loading, empty, and error states.

Build incrementally. Prioritize a working foundation before advanced automation.
```

## Prompt 01 — Initialize Repository

```text
Read docs/prompts/00_MASTER_PROMPT.md.

Initialize the Survey Hub repository.

Tasks:
1. Inspect the current repository.
2. Create the initial project structure.
3. Initialize Next.js App Router with TypeScript strict mode.
4. Initialize FastAPI.
5. Configure PostgreSQL and SQLAlchemy.
6. Configure Alembic migrations.
7. Create Docker Compose for frontend, backend, and database.
8. Add .env.example and .gitignore.
9. Configure linting, formatting, and basic tests.
10. Create README.md and initial architecture documentation.

Backend:
- Add GET /api/v1/health.
- Add environment-based settings.
- Add database connection management.
- Add structured logging.

Frontend:
- Add a responsive application shell.
- Add a dark theme.
- Add sidebar navigation.
- Add a placeholder dashboard.

Do not implement platform integrations or browser automation yet.

Deliver:
- Final directory tree.
- Setup instructions.
- Run instructions.
- Test results.
- Known limitations.

Do not claim success unless the application actually starts and checks pass.
```

## Prompt 02 — Build Dashboard

```text
Read the master instructions and inspect the existing implementation.

Build the Survey Hub dashboard.

Navigation:
- Overview
- Surveys
- Platforms
- Automation
- AI Assistant
- My Profile
- Earnings
- History
- Settings

Dashboard content:
- Total platforms.
- Available surveys.
- Completed surveys.
- Pending rewards.
- Confirmed rewards.
- Earnings over time.
- Recent surveys.
- Platform connection status.
- Automation activity.
- Notifications.

Requirements:
- Responsive sidebar.
- Reusable cards and tables.
- Functional navigation.
- Loading, empty, and error states.
- Dedicated mock data layer.
- Clearly label sample data.
- Do not scatter hardcoded mock data throughout components.

Use a professional dark SaaS design inspired by modern productivity tools.

Run frontend lint, type checks, and tests.
Report all changed files and results.
```

## Prompt 03 — Survey Management

```text
Implement the Survey Management module.

Features:
- Survey listing and detail view.
- Search, filtering, sorting, and pagination.
- Platform association.
- Reward and currency.
- Estimated duration.
- Survey URL.
- Availability and expiration.
- Status history.
- Manual survey creation.

Statuses:
Discovered, Available, In Progress, Awaiting User Review, Completed, Rejected, Expired, Unavailable.

Create a Survey model with:
- id
- platform_id
- external_id
- title
- description
- estimated_reward
- reward_currency
- estimated_duration_minutes
- survey_url
- status
- discovered_at
- expires_at
- last_checked_at
- source
- metadata

Add database constraints and indexes. External IDs should be unique within a platform when available.

Implement CRUD endpoints under /api/v1/surveys.

Rules:
- Never invent reward amounts.
- Distinguish estimated and confirmed rewards.
- Preserve status history.
- Prevent duplicate records.
- Record data provenance.

Connect the frontend to the API.
Add tests for CRUD, duplicate detection, filtering, pagination, and status transitions.
Update documentation.
```

## Prompt 04 — AI Assistant

```text
Implement the AI Assistant using the Anthropic Claude API.

Features:
1. English-to-Vietnamese translation.
2. Question explanation.
3. Vocabulary explanation.
4. Question classification.
5. User-approved profile context lookup.
6. Draft wording based only on verified user-provided facts.

Categories:
- Demographics
- Shopping behavior
- Product preferences
- Brand awareness
- Lifestyle
- Personal opinions
- Employment
- Household information
- Sensitive information
- Eligibility questions

The AI must preserve the original question, provide faithful translation, explain ambiguity, identify questions requiring personal experience, and ask for missing context.

Never fabricate personal experiences or automatically submit answers.

Create a split-screen interface:
- Original question.
- Vietnamese translation.
- Explanation.
- Relevant user-approved profile context.
- Suggested wording where appropriate.

API:
- POST /api/v1/assistant/translate
- POST /api/v1/assistant/explain
- POST /api/v1/assistant/classify
- POST /api/v1/assistant/draft

Keep API credentials on the backend. Minimize personal data sent to the model. Mock the Claude API in automated tests.

Update documentation and report test results.
```

## Prompt 05 — Browser Automation

```text
Implement a Playwright-based browser workflow engine.

Modules:
- BrowserManager
- BrowserSession
- NavigationService
- PageInspector
- SurveyPageDetector
- WorkflowRunner
- HumanApprovalService
- AutomationLogger

Features:
- Launch and close browser sessions.
- Open user-authorized URLs.
- Manage session lifecycle.
- Inspect page structure where permitted.
- Detect survey pages using supported signals.
- Capture permitted metadata.
- Support user-approved profile autofill where platform rules allow.
- Pause when user action is required.
- Log workflow activity.

Mandatory safeguards:
- Respect provider access restrictions.
- Do not bypass CAPTCHA or anti-bot controls.
- Do not bypass authentication or security mechanisms.
- Do not fabricate answers.
- Do not automate eligibility declarations.
- Do not automatically submit surveys.
- Stop on unsupported or restricted pages.
- Require explicit human approval for sensitive or consequential actions.

Run the engine against a local test website first. Do not connect to real survey platforms until permissions have been reviewed.

Add timeout handling, retry limits, cleanup, crash recovery, and tests.
```

## Prompt 06 — Platform Adapter Framework

```text
Create a provider-independent survey platform adapter framework.

Base adapter interface:
- platform_id
- platform_name
- capabilities
- connection_status
- validate_connection()
- discover_surveys()
- get_survey_details()
- normalize_survey_data()
- disconnect()

Integration modes:
1. Official API.
2. Explicitly authorized web integration.
3. User-assisted browser mode.
4. Manual entry.

Initial registry:
- YouGov
- Toluna
- ySense

Do not assume public APIs exist. Do not invent endpoints, undocumented authentication, or unsupported capabilities.

If integration is unavailable, implement a clearly labeled manual or user-assisted adapter.

Normalize only verified fields:
- Title
- URL
- Reward
- Currency
- Duration
- Availability
- Expiration
- Source

Test with mock providers and local fixtures. Document the real integration status of each platform.
```

## Prompt 07 — Workflow Scheduler

```text
Implement the Survey Hub workflow scheduler.

Workflow types:
- Survey Discovery
- Connection Health Check
- Survey Availability Check
- Data Synchronization

Features:
- Scheduled execution.
- Manual execution.
- Pause, resume, and stop.
- Execution history.
- Error notifications.
- Duplicate execution prevention.
- Per-platform scheduling settings.

Use APScheduler initially. Persist job configuration in PostgreSQL.

Requirements:
- Prevent overlapping jobs.
- Apply timeouts and retry limits.
- Log every run.
- Recover safely after restart.
- Execute only capabilities supported by each adapter.

Create an Automation Center showing:
- Workflow name.
- Platform.
- Status.
- Last execution.
- Next execution.
- Execution logs.
- Start, pause, resume, and stop controls.

Test scheduling, cancellation, retries, concurrency, and restart recovery.
```

## Prompt 08 — Security and Quality Assurance

```text
Perform a comprehensive security and reliability review.

Review:
- Authentication and authorization.
- Session management.
- API key storage.
- Database access.
- Input validation.
- Browser session isolation.
- Secret management.
- Personal information handling.
- Logging and data retention.
- Backup and recovery.

Implement data minimization, user-controlled profile data, secure deletion, and explicit AI data-sharing controls.

Run:
- Backend tests.
- Frontend tests.
- Integration tests.
- End-to-end tests.
- Type checks.
- Lint checks.
- Database migration checks.

Final report:
1. Completed features.
2. Known bugs.
3. Security issues.
4. Performance issues.
5. Test results.
6. Missing integrations.
7. Recommended improvements.

Never claim a real integration works unless it has been verified against an authorized integration or a clearly identified test environment.
```

---

# 11. MVP Acceptance Checklist

The first usable release should include:

- [ ] Dashboard and basic statistics.
- [ ] Platform registry.
- [ ] Survey CRUD and history.
- [ ] Earnings tracking.
- [ ] AI translation and question explanation.
- [ ] Playwright browser session management.
- [ ] Workflow discovery from permitted sources.
- [ ] Notifications.
- [ ] Human approval checkpoints.
- [ ] Local Docker deployment.
- [ ] Backup and restore.
- [ ] Automated tests.

Do not make real-platform integration a blocker for the first release. The application should already be useful with manual survey entry and local test fixtures.

---

# 12. Recommended Development Order

1. Create the GitHub repository `survey-hub`.
2. Save this document as `docs/SURVEY_HUB_MASTER_SPEC.md`.
3. Open the repository in Claude Code.
4. Give Claude Code Prompt 00.
5. Execute Prompt 01 and verify the app starts.
6. Continue through Prompts 02–08 one at a time.
7. Review the implementation and tests after every phase.
8. Verify provider terms and permitted integration methods before enabling real integrations.

## Initial local development targets

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- API documentation: `http://localhost:8000/docs`
- PostgreSQL: internal Docker network

A local-first deployment is sufficient for the initial personal-use version. A VPS or public hosting is not required.
