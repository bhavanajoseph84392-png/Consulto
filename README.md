# Consulto

## Project Overview

Consulto is an AI helper for a small software agency (about six people). It handles the agency's day-to-day work: reading incoming email, spotting new leads, reading meeting transcripts, drafting the scope of work, making estimates, sending follow-ups and invoices, and learning from the team's corrections so it needs fewer fixes over time.

Consulto integrates with an existing project-management application so a client project can move into delivery once a client says yes. That application is external to Consulto and is not built or managed in this repository.

Keeping sales and planning separate from delivery lets Consulto focus on its own work and connect to a system the agency already uses.

Consulto connects to that existing application in two directions:

- Consulto calls the project-management application's API (for example, to create a project or post a reply).
- The project-management application sends webhooks to Consulto when something happens (for example, a new client comment), so Consulto does not have to keep asking.

### What is built today and what is planned

- **Documentation:** this README is the current work product.
- **Database tables:** the migrations define 30 tables in total: 29 in `migrations/001_initial_schema.sql` and the Do Not Email table in `migrations/002_do_not_email.sql`. The schema tables are classified below by feature status; a table existing in a migration does not mean its application feature is complete.
- **Application features:** implemented in the current FastAPI app: leads (list, create, status update), invitations, follow-ups (schedule and stop), follow-up templates and settings, recording a client reply through the API, and Do Not Email. The follow-up sender sends due follow-ups via Gmail SMTP (`smtp.gmail.com:465`); `EMAIL_MODE` defaults to `test` (only sending to `TEST_RECIPIENTS`), and `live` sends to any recipient.
- **To build:** estimates and proposals, rules and lessons, the chat agent, payments and project start, cost and quality features. Consulto's integration with the external project-management application is also planned.

## External services

| Tool | Who runs it (Code or AI) | Why |
|------|--------------------------|-----|
| OpenRouter | AI | Gives access to the NVIDIA Nemotron models used for the AI jobs. |
| PostgreSQL with pgvector on Supabase or Neon | Code | The only database; stores all tables and vector data. |
| Gmail API, IMAP, POP, SMTP | Code | Reads and sends emails for the connected inboxes. |
| Google Sheets API | Code | Reads the Leads sheet for import and cleaning. |
| Trello | Code | Project and task management, including boards, lists and cards. Per-user integration tokens are encrypted at rest in the database. |
| Fathom API | Code | Gets meeting recordings and transcripts. |
| Zoom API | Code | Gets meeting recordings and transcripts. |
| Google Calendar API | Code | Gets meeting details to match transcripts to meetings. |
| Stripe test mode | Code | Creates test invoices and checks payment status. |
| Vercel or Render | Code | Hosts the live link. |
| Claude Code | Development helper, not part of the app | Helps write code; not used at runtime. |

> The rows above are the planned tool set. Check each one against the source code in this repository.

## Environment variables

The repository's `.env.example` currently lists these names. Keep real values in your local `.env` file or the deployment host's secret settings; never commit them.

| Variable | Use in the current app |
|----------|------------------------|
| `DATABASE_URL` | PostgreSQL connection used by the FastAPI database code. |
| `SUPABASE_URL` | Supabase Auth URL used to validate login tokens. |
| `SUPABASE_ANON_KEY` | Public/anon key placeholder in the example file; the current FastAPI authentication code validates JWTs through the Supabase JWKS endpoint. |
| `OPENROUTER_API_KEY` | Reserved for planned AI functionality; the current implemented API routes do not call OpenRouter. |
| `TRELLO_API_KEY` | Reserved for the planned Trello integration. |
| `TRELLO_TOKEN` | Reserved for the planned Trello integration. |

The current sender implementation does not use Gmail SMTP credentials. Do not add Gmail sender settings or describe email delivery as implemented until the code is changed and tested.

How to configure variables safely:

1. Create the local file from the example: `copy .env.example .env` on Windows, or `cp .env.example .env` on macOS/Linux.
2. Fill in real values locally. Never paste keys or passwords into chat, the README, source code or GitHub.
3. Keep `.env` out of Git; it is listed in `.gitignore`.
4. Never show keys in a screen recording or screenshot.
5. On the live host, set variables in the host's dashboard, not in a committed file.

## How Consulto Integrates with an Existing Project-Management Application

**APIs (Consulto calls the project-management application).** Consulto sends a request to the application's API and gets an answer. Examples from the design: get projects, get tasks, create a project, update a task, add a comment. The provider, API endpoints, request formats and authentication setup are not yet specified.

**Webhooks (the project-management application notifies Consulto).** When something happens in that application (a project is created, a task changes, a client comments), it sends an HTTP request to a Consulto URL. Consulto does not need to keep asking. The provider, webhook event list and exact webhook URL format are not yet specified.

Planned handling rules (design only for now):

- **Authentication:** each request carries a signature or token; the receiver rejects anything that fails the check.
- **Duplicate prevention:** every event has a unique `event_id`; if it is already stored, the repeat is ignored.
- **Retries:** if delivery fails, retry a few times with growing gaps, then mark it Failed for an admin to retry.
- **Delivery history:** every send is logged with request details, response status, attempt count and delivery status. The storage location for delivery history is not yet specified.
- **Backup:** a scheduled daily check compares project-management application changes with Consulto records and fills any gaps.

## Consulto Setup

> **Read this first.** This section sets up Consulto only. This repository contains the README, `.gitignore`, `requirements.txt` and a FastAPI app in `app/` with the leads endpoints. The schema is in `migrations/001_initial_schema.sql`. Set real values locally only. Never commit or share real secrets.

### 1. What we are setting up

This setup covers Consulto only. The external project-management application is described in [How Consulto Integrates with an Existing Project-Management Application](#how-consulto-integrates-with-an-existing-project-management-application).

- **What should I do?** Set up Consulto and confirm the integration details in that section.
- **Why do I need to do it?** Consulto handles sales and planning; the external application handles delivery. Setup must not create a second copy of that application.
- **How can I check whether it worked?** Consulto runs with test data.

### 2. What we need before starting

- A computer, terminal and Visual Studio Code.
- Git and PostgreSQL. PostgreSQL is the only allowed database.
- The Consulto project repository: `https://github.com/bhavanajoseph84392-png/Consulto.git`. The real folder name is not yet specified.
- The PostgreSQL host for the live link is not yet specified.
- Test accounts and test-only inboxes, meetings and clients. The accounts required for the first local run are not yet specified.
- Follow the [Ground rules](#ground-rules) during setup and testing.

- **What should I do?** Collect only test accounts and confirm the rules.
- **Why do I need to do it?** This prevents real client data leaks and secret exposure.
- **How can I check whether it worked?** No real client inbox is connected, Stripe is in test mode, and no secret is in the repository.

### 3. Software and tools installation

1. **Install Git:** install from the official site and reopen the terminal. Check with `git --version`. It should print a version.
   - **Why:** Git downloads the project and tracks changes.
2. **Install PostgreSQL:** install from the official site or use a confirmed PostgreSQL service. Check with `psql --version`. It should print a version. The required PostgreSQL version and live-link host are not yet specified.
   - **Why:** PostgreSQL is the only allowed database for Consulto.
3. **Install the runtime:** Use the Python version your venv runs (3.12 in development). The libraries, including FastAPI, are listed in `requirements.txt`.
   - **Why:** the app code cannot run without its runtime.
4. **Install VS Code:** install from the official site, then open its terminal from Terminal > New Terminal.
   - **Why:** VS Code lets you open the folder and run commands in one place.

### 4. Project environment setup

1. **Clone the Consulto project:** clone `https://github.com/bhavanajoseph84392-png/Consulto.git` and open its folder in VS Code.
   - **Why:** the files must be on your computer before you can work on them.
   - **How can I check whether it worked?** Run `ls` (macOS/Linux) or `dir` (Windows). You should see `README.md`, `.gitignore`, `requirements.txt` and the `app/` folder. A fresh clone may not contain `.env` because Git ignores it; create it locally as described in Section 6 if missing.
   - The real folder name is not yet specified.
2. **Check the current files before installing anything:** list the folder and compare it with the expected project files.
   - **Why:** this shows which setup work can be done now and what is still planned.
   - **How can I check whether it worked?** The folder contents match the current repository contents: `README.md`, `.gitignore`, `requirements.txt` and the FastAPI app in `app/`.
3. **Install libraries:** run `pip install -r requirements.txt`.
   - **Why:** the app needs its libraries before it can run.
   - **How can I check whether it worked?** The install finishes without errors and the package files appear.
4. **Keep secrets out of Git:** keep `.env` local and never commit or share its values.
   - **Why:** the [Day 1 ground rules](#ground-rules) require keys and passwords only in environment settings or encrypted in the database.
   - **How can I check whether it worked?** `.gitignore` lists `.env`; run `git status` and confirm `.env` is not staged.

### 5. Database setup

Consulto uses its own PostgreSQL database. The external project-management application is separate and is not set up or stored in this repository.

1. **Start PostgreSQL:** start the local service or open the hosted dashboard. Check installation with `psql --version`; this does not prove the server is running. Test the server connection once confirmed details are available. The port, username and authentication method are not yet specified.
   - **Why:** the database must be running before Consulto can connect.
2. **Create or select the Consulto PostgreSQL database:** use the database referenced by your local `DATABASE_URL`. The current repository does not prescribe a separate database name or owner; do not assume that the database named `postgres` is a newly created Consulto database.
   - **Why:** Consulto stores its own tables and data there.
3. **Apply the migrations in order:** run both migration files against the same Consulto database. These commands are examples; confirm the target database before executing them.

   macOS/Linux:
   ```bash
   psql "$DATABASE_URL" -f migrations/001_initial_schema.sql
   psql "$DATABASE_URL" -f migrations/002_do_not_email.sql
   ```

   Windows PowerShell:
   ```powershell
   psql $env:DATABASE_URL -f migrations/001_initial_schema.sql
   psql $env:DATABASE_URL -f migrations/002_do_not_email.sql
   ```

   - **Why:** the first migration creates the initial 29 tables and their RLS configuration; the second adds the `do_not_email` table, its unique constraint on `(agency_id, email)`, and its RLS policy. The initial migration also defines the unique constraint on `emails(agency_id, message_id)`.


### 6. Environment variables configuration

Environment variables are named settings the app reads at run time. This section lists names only. Never commit or display real values.

1. **Create `.env` locally:** create or edit `.env` next to `README.md` by copying the existing `.env.example`, and keep the file out of Git.
   - **Why:** the app reads local settings and secrets from this file.
   - **How can I check whether it worked?** `.env` exists in the project folder.
2. **Use the Consulto names:** use the names in the [Consulto environment variables](#consulto-environment-variables) subsection and fill values locally only. The complete required Consulto variable list, exact values and which ones are needed for the first local run are not yet specified.
   - **Why:** these variables connect the app to the database, AI models and outside tools.
3. **Configure the live host later:** set variables in the host's dashboard, not in a committed file. Check that the settings show the required names and the repository contains no values.
   - **Why:** secret values must not be stored in GitHub or a committed file.
4. **Never expose secrets:** never paste keys into chat, the README, source code, GitHub, screenshots or videos. Check that no secret appears in the repo or a shared screen.
   - **Why:** the [Day 1 ground rules](#ground-rules) require this, and leaked keys can expose agency data.

### 7. Run the project

This section runs Consulto only. The external project-management application is set up and run separately.

1. **Start Consulto:** in the Consulto project folder, run `uvicorn app.main:app --reload`. Local application address: `http://127.0.0.1:8000`. Swagger documentation: `http://127.0.0.1:8000/docs`.
   - **Why:** this starts the Consulto web server.
   - **How can I check whether it worked?** The server starts successfully and the Swagger documentation is accessible at `http://127.0.0.1:8000/docs`.

## Ground rules

- PostgreSQL is the only database.
- Only test inboxes, test meetings and test clients are used.
- Payments are in Stripe test mode.
- No email may reach a real person during testing.
- Keys are never committed to GitHub.
- AI model names in this README must match the code.

## API Endpoints

| Method and endpoint | Description |
|-----|-------------|
| `GET /leads/` | Returns the leads that belong to the requesting user's agency. |
| `POST /leads/` | Creates a new lead in the requesting user's agency. Restricted to users with the `admin` or `sales` role. |
| `PATCH /leads/{lead_id}` | Updates the status of a lead in the requesting user's agency. Restricted to users with the `admin` or `sales` role. |
| `POST /invitations/` | Creates an invitation for an email and role in the requesting admin's agency. Restricted to users with the `admin` role. |
| `GET /invitations/` | Lists the agency's pending invitations. Restricted to users with the `admin` role. |
| `POST /follow-ups/` | Schedules a follow-up for a lead in the requesting user's agency. `days_after` must be 1, 3 or 5. Restricted to users with the `admin` or `sales` role. |
| `GET /follow-ups/` | Lists the agency's follow-ups. Optional `lead_id` filter. Restricted to users with the `admin` or `sales` role. |
| `POST /follow-up-templates/` | Creates a follow-up email template for a day (1, 3 or 5) in the requesting admin's agency. Only one active template per day. Restricted to users with the `admin` role. |
| `GET /follow-up-templates/` | Lists the agency's active follow-up templates. Restricted to users with the `admin` or `sales` role. |
| `POST /follow-ups/stop/{lead_id}` | Cancels the lead's scheduled follow-ups in the requesting user's agency, saving the reason. Restricted to users with the `admin` or `sales` role. |
| `PUT /follow-up-settings/` | Sets the agency's follow-up days (1, 3 or 5). Duplicates are removed and the list is sorted. Restricted to users with the `admin` role. |
| `GET /follow-up-settings/` | Returns the agency's follow-up days. Restricted to users with the `admin` or `sales` role. |
| `POST /replies/` | Accepts a reply email address through the API and cancels that lead's scheduled follow-ups in the requesting user's agency. Any logged-in user in the agency may call it. `POST /replies/check-inbox/` (admin-only) reads the Gmail IMAP `INBOX` read-only for replies from leads with scheduled follow-ups and cancels them. |
| `POST /follow-up-sender/run-due/` | Selects due follow-ups with active templates, prints the email details using a stub, and marks processed follow-ups `sent`; no email is delivered. Restricted to users with the `admin` role. |
| `POST /do-not-email/` | Saves an email address as Do Not Email and cancels that address's scheduled follow-ups. Restricted to users with the `admin` or `sales` role. |

Each request sends a Supabase login token in the `Authorization: Bearer` header. The server looks up the user's agency and role from that token.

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
| audit_logs | id, agency_id, user_id, action, created_at | Tracks who changed what. |
| scope_of_work | id, lead_id, meeting_id, section, content, edited_by, updated_at | Current scope, section by section. |
| follow_ups | id, lead_id, proposal_sent_at, due_at, days_after, status, cancelled_reason | Scheduled follow-up records. The allowed `days_after` values are 1, 3 and 5; status is `scheduled`, `sent` or `cancelled`. |
| follow_up_settings | id, agency_id, follow_up_days | Agency follow-up day settings; allowed values are 1, 3 and 5. |
| follow_up_templates | id, agency_id, name, day_offset, body, active | Email templates for days 1, 3 and 5. The API checks for an existing active template for the same agency/day before inserting another. |
| do_not_email | id, agency_id, email, created_at | Addresses that must not receive follow-ups; `(agency_id, email)` is unique and email is stored lowercase. |
| ai_corrections | id, agency_id, context_type, ai_output, corrected_output, corrected_by, created_at | Stores the team's corrections for future AI workflows. |
### To build (Consulto, PostgreSQL)

| Table | Columns | Reason |
|-------|---------|--------|
| sheet_access | user_id, sheet_id | Which users may use a sheet. |
| approvals | id, agency_id, item_type, item_id, status, approved_by, decided_at, created_at | Team approval of AI output before it is used. item_type is draft, scope or estimate. status is pending, approved or rejected. |
| estimates | id, agency_id, feature_name, project_details, original_ai_estimate, updated_hours, correction_id, created_at | Estimates for each feature. Corrections are stored in ai_corrections, linked by correction_id. |
| price_rules | id, agency_id, hourly_rate, taxes, discount_limits | Keeps prices consistent. |
| lessons | id, agency_id, description, reason, draft_type, correction_id, created_at, created_by, status | Rules the AI learns from corrections. Each lesson links to the correction it came from. |
| invoices | id, agency_id, invoice_id, payment_status | Tracks payment. |
| script_library | id, agency_id, script_name, purpose, input, output, status | Saved scripts for repeated jobs. |
| ai_calls | id, agency_id, model_name, input_tokens, output_tokens, cost, call_date, lead_or_project_id | AI cost per lead and per project. |
| review_requests | id, agency_id, project_completion_date, review_schedule, review_site, last_request_date, client_response | Review requests on each site. |

## Roles

The `user_role` database enum defines four roles: `admin`, `sales`, `tech` and `project_manager`.

| Role | Can view | Can change |
|------|----------|------------|
| admin | All data in its agency | Manage all records, invite users, grant or revoke access, approve scope and AI output |
| sales | Leads and emails assigned to them, their meetings, proposals | Add and update assigned leads, edit proposal content, edit the sales parts of the scope |
| tech | Meetings and tasks related to their work, technical parts of the scope | Edit technical requirements, features and estimated hours |
| project_manager | Meetings and tasks for their projects | Manage timelines, milestones, budget and pricing |

Only an admin can grant or revoke user access. Sales and tech see only their own agency's data.

## Security and Row-Level Security (RLS)

Access is checked in the database, not only in the frontend, so a user cannot skip the screen and read another agency's rows directly.

- Row-Level Security is enabled on all 29 tables created by `001_initial_schema.sql`. Migration `002_do_not_email.sql` enables RLS on the additional `do_not_email` table, bringing the migration-defined total to 30 tables.
- Tables with `agency_id` are limited to the user's agency with `current_agency_id()`; `agencies` uses its `id` as the tenant boundary.
- Child tables are limited through their parent row:
  - `user_inboxes`, `email_inboxes`: through `inboxes` or `emails`
  - `transcripts`, `meeting_points`, `budget_conflicts`: through `meetings`
  - `scope_of_work`, `follow_ups`: through `leads`
- `integrations` is limited to its owner (`user_id = auth.uid()`).
- Secrets are encrypted in the app and never stored in plain text or committed to GitHub.
- The migration-defined tables have RLS enabled, but this does not by itself prove that API requests are being restricted by PostgreSQL RLS. The API currently filters its queries by the authenticated user's `agency_id` in application code. Confirm the database role used by `DATABASE_URL` and test with a non-owner role before claiming that RLS is enforced for API connections.


## Database tables

| Table | Purpose | Migration file |
|---|---|---|
| `agencies` | Stores agency tenant records | `migrations/001_initial_schema.sql` |
| `ai_calls` | Logs AI model usage, tokens, and cost | `migrations/001_initial_schema.sql` |
| `ai_corrections` | Stores human corrections to AI outputs | `migrations/001_initial_schema.sql` |
| `approvals` | Tracks approval requests and decisions for drafts, scopes, and estimates | `migrations/001_initial_schema.sql` |
| `audit_logs` | Records audit trail events | `migrations/001_initial_schema.sql` |
| `budget_conflicts` | Stores budget conflicts linked to meetings | `migrations/001_initial_schema.sql` |
| `email_inboxes` | Links emails to inboxes | `migrations/001_initial_schema.sql` |
| `emails` | Stores incoming and outgoing emails | `migrations/001_initial_schema.sql` |
| `estimates` | Stores feature hour estimates and correction links | `migrations/001_initial_schema.sql` |
| `follow_up_settings` | Stores per-agency follow-up day schedules | `migrations/001_initial_schema.sql` |
| `follow_up_templates` | Stores reusable follow-up email templates | `migrations/001_initial_schema.sql` |
| `follow_ups` | Tracks scheduled follow-ups for leads | `migrations/001_initial_schema.sql` |
| `google_sheets` | Stores connected Google Sheets metadata | `migrations/001_initial_schema.sql` |
| `inboxes` | Stores connected email inboxes | `migrations/001_initial_schema.sql` |
| `integrations` | Stores encrypted third-party integration tokens per user | `migrations/001_initial_schema.sql` |
| `invitations` | Tracks user invitations to an agency | `migrations/001_initial_schema.sql` |
| `invoices` | Tracks Stripe invoices and payment status | `migrations/001_initial_schema.sql` |
| `leads` | Stores agency sales leads | `migrations/001_initial_schema.sql` |
| `lessons` | Stores lessons learned from AI corrections | `migrations/001_initial_schema.sql` |
| `meeting_points` | Stores key points extracted from meetings | `migrations/001_initial_schema.sql` |
| `meetings` | Stores agency meetings | `migrations/001_initial_schema.sql` |
| `price_rules` | Stores per-agency hourly rate, taxes, and discount limits | `migrations/001_initial_schema.sql` |
| `review_requests` | Tracks client review requests | `migrations/001_initial_schema.sql` |
| `scope_of_work` | Stores scope of work drafts for leads | `migrations/001_initial_schema.sql` |
| `script_library` | Stores reusable scripts | `migrations/001_initial_schema.sql` |
| `sheet_access` | Tracks user access to Google Sheets | `migrations/001_initial_schema.sql` |
| `transcripts` | Stores meeting transcripts | `migrations/001_initial_schema.sql` |
| `user_inboxes` | Links users to email inboxes | `migrations/001_initial_schema.sql` |
| `users` | Stores agency users and roles | `migrations/001_initial_schema.sql` |
| `do_not_email` | Stores suppressed email addresses per agency | `migrations/002_do_not_email.sql` |

*(Migrations `003_transcripts_unique_per_meeting.sql`, `004_invoice_pending_and_customer.sql`, and `005_rls_api_role.sql` add constraints, columns, and the `consulto_app` RLS role without creating new tables.)*

## External services (API endpoints)

| Method | Path | Role required | Purpose |
|---|---|---|---|
| `GET` | `/health` | Public | Health check |
| `POST` | `/integrations/` | Caller's agency | Store encrypted integration token |
| `GET` | `/integrations/` | Caller's agency | List user's integrations |
| `GET` | `/leads/` | Caller's agency | List leads |
| `POST` | `/leads/` | Caller's agency (admin/sales) | Create a lead |
| `PATCH` | `/leads/{lead_id}` | Caller's agency (admin/sales) | Update lead status |
| `GET` | `/invitations/` | Admin-only | List invitations |
| `POST` | `/invitations/` | Admin-only | Create an invitation |
| `POST` | `/follow-ups/` | Caller's agency | Schedule a follow-up |
| `GET` | `/follow-ups/` | Caller's agency | List follow-ups |
| `POST` | `/follow-up-templates/` | Admin-only | Create follow-up template |
| `GET` | `/follow-up-templates/` | Caller's agency | List follow-up templates |
| `PUT` | `/follow-up-settings/` | Admin-only | Update follow-up settings |
| `GET` | `/follow-up-settings/` | Caller's agency | Get follow-up settings |
| `POST` | `/replies/check-inbox/` | Admin-only | Check inbox for replies |
| `POST` | `/follow-up-sender/send` | Admin-only | Send pending follow-ups |
| `POST` | `/do-not-email/` | Caller's agency | Add address to Do Not Email |
| `GET` | `/do-not-email/` | Caller's agency | List Do Not Email addresses |
| `POST` | `/meetings/` | Caller's agency | Create a meeting |
| `GET` | `/meetings/` | Caller's agency | List meetings |
| `POST` | `/scope/` | Caller's agency | Create scope of work |
| `GET` | `/scope/` | Caller's agency | List scopes of work |
| `PUT` | `/estimates/price-rules` | Admin-only | Upsert agency price rules |
| `GET` | `/estimates/price-rules` | Admin-only | Get agency price rules |
| `POST` | `/estimates/` | Caller's agency (admin/sales) | Create an estimate |
| `GET` | `/estimates/` | Caller's agency | List estimates |
| `POST` | `/proposals/` | Caller's agency | Create a proposal |
| `GET` | `/proposals/` | Caller's agency | List proposals |
| `POST` | `/approvals/` | Caller's agency (admin/sales) | Request approval |
| `GET` | `/approvals/` | Caller's agency | List approvals |
| `POST` | `/approvals/{approval_id}/decide` | Admin-only | Approve or reject a pending request |
| `POST` | `/lessons/corrections` | Caller's agency (admin/sales) | Record an AI correction |
| `POST` | `/lessons/` | Admin-only | Create a lesson |
| `POST` | `/lessons/from-correction/{correction_id}` | Admin-only | Create a lesson from a correction |
| `GET` | `/lessons/` | Caller's agency | List lessons |
| `POST` | `/invoices/` | Admin-only | Create a Stripe test-mode invoice |
| `GET` | `/invoices/` | Caller's agency | List invoices |
| `POST` | `/sheets/` | Caller's agency | Connect a Google Sheet |
| `GET` | `/sheets/` | Caller's agency | List connected Google Sheets |

## Email classification model

`nvidia/nemotron-3-nano-30b-a3b` (with code keyword fallback in `app/leads.py`).

## Stripe

Stripe runs in test mode only. Only sk_test_ keys are accepted.
