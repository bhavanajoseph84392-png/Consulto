# Consulto

## Project Overview

Consulto is an AI helper for a small software agency (about six people). It handles the agency's day-to-day work: reading incoming email, spotting new leads, reading meeting transcripts, drafting the scope of work, making estimates, sending follow-ups and invoices, and learning from the team's corrections so it needs fewer fixes over time.

TaskBoard is a second, separate application that runs the actual project once a client says yes. It keeps projects, tasks, comments, attachments and webhooks.

The two apps are separate because they do different jobs and change at different speeds. Consulto is about sales and planning; TaskBoard is about delivery. Keeping them apart means each can be built, deployed and tested on its own, and a problem in one does not take down the other.

They work together in two directions:

- Consulto calls TaskBoard over its API (for example, to create a project or post a reply).
- TaskBoard calls Consulto over webhooks when something happens (for example, a new client comment), so Consulto does not have to keep asking.

### What is built today and what is planned

- **Documentation:** this README is the current work product.
- **Database tables:** the "Built" list further down names 18 tables for the Consulto database. This repository has no migration files, so those tables cannot be verified from here - **Needs confirmation**.
- **Application features:** none are present in this repository yet. All feature behaviour described here is planned, not implemented.
- **To build:** the "To build" tables below, plus the plan-only parts (estimates and proposals, rules, the chat agent, payments and project start, cost and quality) and the whole of TaskBoard.

## Tools

| Tool | Who runs it (Code or AI) | Why |
|------|--------------------------|-----|
| OpenRouter | AI | Gives access to the NVIDIA Nemotron models used for the AI jobs. |
| PostgreSQL with pgvector on Supabase or Neon | Code | The only database; stores all tables and vector data. |
| Gmail API, IMAP, POP, SMTP | Code | Reads and sends emails for the connected inboxes. |
| Google Sheets API | Code | Reads the Leads sheet for import and cleaning. |
| Fathom API | Code | Gets meeting recordings and transcripts. |
| Zoom API | Code | Gets meeting recordings and transcripts. |
| Google Calendar API | Code | Gets meeting details to match transcripts to meetings. |
| Stripe test mode | Code | Creates test invoices and checks payment status. |
| Vercel or Render | Code | Hosts the live link. |
| Claude Code | Development helper, not part of the app | Helps write code; not used at runtime. |

> **Needs confirmation:** the rows above are the planned tool set. Check each one against the source code once it is added to this repository.

## AI models

| Job | Model name |
|-----|------------|
| Email classification | nvidia/nemotron-3-nano-30b-a3b |
| Meeting summaries and points | nvidia/nemotron-3-ultra-550b-a55b:free |
| Draft writing | nvidia/nemotron-3.5-lightning:free |

> **Needs confirmation:** there is no application code in this repository yet, so these names cannot be checked against the code or configuration. The ground rules say the README must match the code, so re-check these names when the code is added.

## Environment variables

List names only. Never commit real values. Keep them in a local `.env` file (already ignored by `.gitignore`) or in your host's environment settings.

| Variable | Where it is used | Notes |
|----------|------------------|-------|
| `DATABASE_URL` | Server | PostgreSQL connection string. Server only. Present in the current local `.env`. |
| `SUPABASE_URL` | Server | Supabase project URL, if Supabase is used. **Needs confirmation** - not in the current `.env`. |
| `SUPABASE_ANON_KEY` | Client and server | Public Supabase key. Only safe because Row-Level Security protects the data. **Needs confirmation** - not in the current `.env`. |
| `SUPABASE_SERVICE_ROLE_KEY` | Server | Supabase admin key with full access. Never send it to the frontend. **Needs confirmation** - not in the current `.env`. |
| `TOKEN_ENCRYPTION_KEY` | Server | Encrypts stored inbox and integration credentials. **Needs confirmation** - not in the current `.env`. |
| `STRIPE_TEST_SECRET_KEY` | Server | Stripe test-mode key for invoices. Server only. **Needs confirmation** - not in the current `.env`. |
| `OPENROUTER_API_KEY` | Server | Calls the OpenRouter AI models. Present in the current local `.env`. |

How to configure them safely:

1. Create the local file from the example: `copy .env.example .env` on Windows, or `cp .env.example .env` on macOS/Linux. **Needs confirmation:** whether `.env.example` exists yet.
2. Fill in each value locally. Never paste real keys into chat, the README, source code or GitHub.
3. Keep `.env` out of Git - it is already listed in `.gitignore`.
4. Never show keys in a screen recording or screenshot.
5. On the live host, set the variables in the host's dashboard, not in a committed file.

The current local `.env` contains only `DATABASE_URL` and `OPENROUTER_API_KEY`. The other names are planned and marked Needs confirmation.

## How Consulto and TaskBoard Connect

**APIs (Consulto asks TaskBoard).** Consulto sends a request to a TaskBoard endpoint and gets an answer. Examples from the design: get projects, get tasks, create a project, update a task, add a comment.

**Webhooks (TaskBoard tells Consulto).** When something happens in TaskBoard (a project is created, a task changes, a client comments), TaskBoard sends an HTTP request to a Consulto URL. Consulto does not need to keep asking.

Planned handling rules (design only for now - **Needs confirmation** in code):

- **Authentication:** each request carries a signature or token; the receiver rejects anything that fails the check.
- **Duplicate prevention:** every event has a unique `event_id`; if it is already stored, the repeat is ignored.
- **Retries:** if delivery fails, retry a few times with growing gaps, then mark it Failed for an admin to retry.
- **Delivery history:** every send is logged (`Webhook_Logs` in TaskBoard) with request details, response status, attempt count and delivery status.
- **Backup:** a scheduled daily check compares TaskBoard changes with Consulto records and fills any gaps.

## Setup

> **Read this first.** This repository currently contains documentation only (`README.md`, `.env` and `.gitignore`); there is no application code, package file, start script or migration file yet. Replace **Needs confirmation** with real values once those files are available. Never commit or share real secrets.

### 1. What we are setting up

Consulto is an AI helper for the small software agency (sales and planning). TaskBoard is a separate application that runs the project (delivery). Each app has its own PostgreSQL database, and they talk through APIs and webhooks.

- **What should I do?** Treat them as two separate apps with two separate databases.
- **Why do I need to do it?** One app or database must not replace the other.
- **How can I check whether it worked?** You can explain that Consulto calls TaskBoard through an API, and TaskBoard notifies Consulto through webhooks.

### 2. What we need before starting

- A computer, terminal and Visual Studio Code.
- Git and PostgreSQL. PostgreSQL is the only allowed database.
- The project repository: `https://github.com/bhavanajoseph84392-png/Consulto.git`. **Needs confirmation:** the real folder name.
- The current local `DATABASE_URL` uses host `aws-0-ap-south-1.pooler.supabase.com`. **Needs confirmation:** the PostgreSQL host for the live link.
- Test accounts and test-only inboxes, meetings and clients. **Needs confirmation:** which accounts are required for the first local run.
- Follow the [Ground rules](#ground-rules) during setup and testing.

- **What should I do?** Collect only test accounts and confirm the rules.
- **Why do I need to do it?** This prevents real client data leaks and secret exposure.
- **How can I check whether it worked?** No real client inbox is connected, Stripe is in test mode, and no secret is in the repository.

### 3. Software and tools installation

1. **Install Git:** install from the official site and reopen the terminal. Check with `git --version`. It should print a version.
   - **Why:** Git downloads the project and tracks changes.
2. **Install PostgreSQL:** install from the official site or use a confirmed PostgreSQL service. Check with `psql --version`. It should print a version. **Needs confirmation:** the required PostgreSQL version and the live-link host.
   - **Why:** PostgreSQL is the only allowed database for both apps.
3. **Install the runtime:** install the language runtime the app uses (for example Node.js or Python). **Needs confirmation:** the runtime and its version. The mentions of `node_modules/` and `__pycache__/` in `.gitignore` do not confirm it.
   - **Why:** the app code cannot run without its runtime.
4. **Install VS Code:** install from the official site, then open its terminal from Terminal > New Terminal.
   - **Why:** VS Code lets you open the folder and run commands in one place.

### 4. Project environment setup

1. **Clone the project:** clone `https://github.com/bhavanajoseph84392-png/Consulto.git` and open its folder in VS Code.
   - **Why:** the files must be on your computer before you can work on them.
   - **How can I check whether it worked?** Run `ls` (macOS/Linux) or `dir` (Windows). You should see `README.md` and `.gitignore`. A fresh clone may not contain `.env` because Git ignores it; create it locally as described in Section 6 if missing.
   - **Needs confirmation:** the real folder name.
2. **Check the current files:** the folder contains documentation only (`README.md`, `.env`, `.gitignore`); there is no app code, package file, start script or migration yet.
   - **Why:** this shows which setup work can be done now and what waits for code.
   - **How can I check whether it worked?** List the folder and confirm only the documentation files are present.
3. **Install libraries later:** when the code and dependency file exist, run the install command defined by the project. **Needs confirmation:** the dependency file, install command and runtime. Do not guess the command.
   - **Why:** the app needs its libraries before it can run.
   - **How can I check whether it worked?** The install finishes without errors and the package files appear.
4. **Keep secrets out of Git:** keep `.env` local and never commit or share its values.
   - **Why:** the Day 1 ground rules require keys and passwords only in environment settings or encrypted in the database.
   - **How can I check whether it worked?** `.gitignore` lists `.env`; run `git status` and confirm `.env` is not staged.

### 5. Database setup

Consulto and TaskBoard are separate apps with separate PostgreSQL databases. Do not put both in one database.

1. **Start PostgreSQL:** start the local service or open the hosted dashboard. Check installation with `psql --version`; this does not prove the server is running. Test the server connection once confirmed details are available. The current local `DATABASE_URL` uses host `aws-0-ap-south-1.pooler.supabase.com`. **Needs confirmation:** port, username and authentication method.
   - **Why:** the database must be running before the apps can connect.
2. **Create the Consulto database:** create an empty PostgreSQL database for Consulto and confirm it appears in the database list. The name in the current local `DATABASE_URL` is `postgres`. **Needs confirmation:** database owner and exact creation command. Do not guess a name.
   - **Why:** Consulto stores its own tables and data there.
3. **Create the TaskBoard database:** create a second, separate empty database and confirm both databases are listed separately. **Needs confirmation:** the TaskBoard database name, owner and exact creation command.
   - **Why:** TaskBoard is a separate app and must not share Consulto's database.
4. **Run migrations later:** run Consulto migrations on the Consulto database and TaskBoard migrations on the TaskBoard database. **Needs confirmation:** the migration tool, commands and files.
   - **Why:** migrations create the tables the apps need. Before relying on the database, confirm they include the planned RLS policies and the unique constraint on `emails.message_id`.

### 6. Environment variables configuration

Environment variables are named settings the app reads at run time. This section lists names only. Never commit or display real values.

1. **Create `.env` locally:** create or edit `.env` next to `README.md`, copy `.env.example` if it exists, and keep the file out of Git. **Needs confirmation:** whether `.env.example` will exist and what it contains.
   - **Why:** the app reads local settings and secrets from this file.
   - **How can I check whether it worked?** `.env` exists in the project folder.
2. **Use the listed names:** use the names in the "Environment variables" section and fill values locally only. The current local `.env` contains only `DATABASE_URL` and `OPENROUTER_API_KEY`. The other planned names (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `TOKEN_ENCRYPTION_KEY`, `STRIPE_TEST_SECRET_KEY`) are **Needs confirmation** and are not in the current `.env`. **Needs confirmation:** the complete required variable list, exact values and which ones are needed for the first local run.
   - **Why:** these variables connect the app to the database, AI models and outside tools.
3. **Configure the live host later:** set variables in the host's dashboard, not in a committed file. Check that the settings show the required names and the repository contains no values.
   - **Why:** secret values must not be stored in GitHub or a committed file.
4. **Never expose secrets:** never paste keys into chat, the README, source code, GitHub, screenshots or videos. Check that no secret appears in the repo or a shared screen.
   - **Why:** the Day 1 ground rules require this, and leaked keys can expose agency data.

### 7. How to run the project

1. **Start Consulto (after code is available):** in the Consulto project folder, run the project start command. **Needs confirmation:** command, folder, local URL and port.
   - **Why:** this starts the Consulto web server.
   - **How can I check whether it worked?** The terminal shows a local web address and the app loads in the browser without a server crash.
2. **Start TaskBoard (after code is available):** open TaskBoard's own folder or repository and run its start command. TaskBoard is not in this repository. **Needs confirmation:** its repository location, start command, URL and port.
   - **Why:** TaskBoard is a separate app and needs its own running server.
   - **How can I check whether it worked?** The page loads and you can log in with a test account.
3. **Open both apps:** open both URLs in the browser. **Needs confirmation:** the exact URLs and ports.
   - **Why:** this confirms both apps are running.
   - **How can I check whether it worked?** Both pages load and neither terminal shows a database-connection error.

## Ground rules

- PostgreSQL is the only database.
- Only test inboxes, test meetings and test clients are used.
- Payments are in Stripe test mode.
- No email may reach a real person during testing.
- Keys are never committed to GitHub.
- AI model names in this README must match the code.

## Database Schema

### Built (Consulto, PostgreSQL)

| Table | Columns | Reason |
|-------|---------|--------|
| agencies | id, name, plan, created_at | Each agency is a separate tenant. |
| users | id, agency_id, full_name, email, phone, role, created_at | People who log in and their role. |
| invitations | id, agency_id, email, role, token_hash, invited_by, expires_at, used_at, created_at | Pending invites that grant access. |
| inboxes | id, agency_id, email_address, provider, encrypted_credential | Connected inboxes. The credential is encrypted and never stored in plain text. |
| user_inboxes | user_id, inbox_id | Which inboxes each user may use. |
| google_sheets | id, agency_id, sheet_id, name | Linked sheets used for lead import. |
| integrations | id, user_id, provider, encrypted_token, created_at | Per-user connections to outside tools. |
| leads | id, agency_id, full_name, company, email, phone, status, created_at | Prospective clients. |
| emails | id, agency_id, message_id, thread_id, lead_id, sender, subject, body, category, received_at, created_at | Each email is stored once. |
| email_inboxes | email_id, inbox_id, received_at | Links emails to the inboxes they came through. |
| meetings | id, agency_id, lead_id, calendar_event_id, title, starts_at, created_at | Meetings to record and summarize. |
| transcripts | id, meeting_id, source, external_id, starts_at, raw_text | The full text of each meeting. |
| meeting_points | id, meeting_id, transcript_id, category, statement, speaker, source_timestamp, status, created_at | Each point traces back to its source. |
| budget_conflicts | id, meeting_id, zoom_value, fathom_value, final_value, status, decided_by, decided_at | Flags when sources disagree on the budget. |
| scope_of_work | id, lead_id, meeting_id, section, content, edited_by, updated_at | Current scope, section by section. |
| follow_ups | id, lead_id, proposal_sent_at, due_at, days_after, status, cancelled_reason | Scheduled follow-up emails. |
| ai_corrections | id, agency_id, context_type, ai_output, corrected_output, corrected_by, created_at | The single place where the team's corrections are stored. Other tables link here. |
| audit_logs | id, agency_id, user_id, action, created_at | Tracks who changed what. |

### To build (Consulto, PostgreSQL)

| Table | Columns | Reason |
|-------|---------|--------|
| sheet_access | user_id, sheet_id | Which users may use a sheet. |
| approvals | id, agency_id, item_type, item_id, status, approved_by, decided_at, created_at | Team approval of AI output before it is used. item_type is draft, scope or estimate. status is pending, approved or rejected. |
| estimates | id, agency_id, feature_name, project_details, original_ai_estimate, updated_hours, correction_id, created_at | Estimates for each feature. Corrections are stored in ai_corrections, linked by correction_id. |
| price_rules | id, agency_id, hourly_rate, taxes, discount_limits | Keeps prices consistent. |
| lessons | id, agency_id, description, reason, draft_type, correction_id, created_at, created_by, status | Rules the AI learns from corrections. Each lesson links to the correction it came from. |
| follow_up_settings | id, agency_id, follow_up_days | When follow-ups are sent. |
| follow_up_templates | id, agency_id, name, day_offset, body, active | Email templates for follow-ups. day_offset is 1, 3 or 5. |
| invoices | id, agency_id, invoice_id, payment_status | Tracks payment. |
| script_library | id, agency_id, script_name, purpose, input, output, status | Saved scripts for repeated jobs. |
| ai_calls | id, agency_id, model_name, input_tokens, output_tokens, cost, call_date, lead_or_project_id | AI cost per lead and per project. |
| review_requests | id, agency_id, project_completion_date, review_schedule, review_site, last_request_date, client_response | Review requests on each site. |

### TaskBoard (separate database)

TaskBoard is a separate database, not part of the Consulto database. Consulto reaches it through webhooks and APIs.

| Table | Columns | Reason |
|-------|---------|--------|
| Users | user_id, full_name, email, password_hash, role | Who logs in and their role. |
| Projects | project_id, project_name, client_id, description, status | The client's projects. |
| Tasks | task_id, project_id, task_title, description, assigned_user, status | The work on each project. |
| Comments | comment_id, task_id, user_id, comment_text, created_time | Client and team replies on tasks. |
| Attachments | attachment_id, task_id, file_name, file_location | Files on tasks. |
| Webhooks | webhook_id, destination_url, event_type, active_status | Where events are sent. |
| Webhook_Logs | log_id, event_id, destination_url, event_type, request_details, response_status, attempt_count, last_attempt_time, delivery_status | Tracks each send and its retries. |

## Roles

The design uses four roles (from the plan). The exact values stored in `users.role` are **Needs confirmation** against the code.

| Role | Can view | Can change |
|------|----------|------------|
| admin | All data in its agency | Manage all records, invite users, grant or revoke access, approve scope and AI output |
| sales | Leads and emails assigned to them, their meetings, proposals | Add and update assigned leads, edit proposal content, edit the sales parts of the scope |
| tech | Meetings and tasks related to their work, technical parts of the scope | Edit technical requirements, features and estimated hours |
| project manager | Meetings and tasks for their projects | Manage timelines, milestones, budget and pricing |

Only an admin can grant or revoke user access. Sales and tech see only their own agency's data.

## Security and Row-Level Security (RLS)

Access is checked in the database, not only in the frontend, so a user cannot skip the screen and read another agency's rows directly.

- Row-Level Security is enabled on all 18 built tables.
- Tables with `agency_id` are limited to the user's agency with `current_agency_id()`.
- Child tables are limited through their parent row:
  - `user_inboxes`, `email_inboxes`: through `inboxes` or `emails`
  - `transcripts`, `meeting_points`, `budget_conflicts`: through `meetings`
  - `scope_of_work`, `follow_ups`: through `leads`
- `integrations` is limited to its owner (`user_id = auth.uid()`).
- Secrets are encrypted in the app and never stored in plain text or committed to GitHub.

**Needs confirmation:** the RLS rules above are the target design. Verify that the migration files contain these policies once the code is added.
