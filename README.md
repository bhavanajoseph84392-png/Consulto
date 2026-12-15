# Consulto

## Project Overview

Consulto is an AI helper for a small software agency (about six people). It handles the agency's day-to-day work: reading incoming email, spotting new leads, reading meeting transcripts, drafting the scope of work, making estimates, sending follow-ups and invoices, and learning from the team's corrections so it needs fewer fixes over time.

TaskBoard is a second, separate application that runs the actual project once a client says yes. It keeps projects, tasks, comments, attachments and webhooks.

The two apps are separate because they do different jobs and change at different speeds. Consulto is about sales and planning; TaskBoard is about delivery. Keeping them apart means each can be built, deployed and tested on its own, and a problem in one does not take down the other.

They work together in two directions:

- Consulto calls TaskBoard over its API (for example, to create a project or post a reply).
- TaskBoard calls Consulto over webhooks when something happens (for example, a new client comment), so Consulto does not have to keep asking.

> **Status note:** this repository currently contains documentation only (this README, `.env` and `.gitignore`). There is no application source code, package file or migration here yet. Any statement about how the running code actually behaves is marked **Needs confirmation** until it can be checked against the code.

### What is built today and what is planned

- **Documentation:** this README is the current work product.
- **Database tables:** the "Built" list further down names 18 tables for the Consulto database. This repository has no migration files, so those tables cannot be verified from here - **Needs confirmation**.
- **Application features:** none are present in this repository yet. All feature behaviour described here is planned, not implemented.
- **To build:** the "To build" tables below, plus the plan-only parts of Document 0 (estimates and proposals, rules, the chat agent, payments and project start, cost and quality) and the whole of TaskBoard.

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

To test this connection on your computer, follow Setup Step 9.

## Setup

This guide explains how to set up Consulto for the first time. Read it slowly and follow the steps in order.

**Important:** this repository currently contains documentation only (`README.md`, `.env` and `.gitignore`). There is no application code, package file, start script or migration file here yet. Anything that cannot be checked from this repository is marked **Needs confirmation**. Do not guess values - replace each **Needs confirmation** with the real value once the project files are available.

**What you can prepare now:**
- Install the tools that run on your computer (Git, PostgreSQL, VS Code and a text editor).
- Get the project folder into VS Code.
- Create a local `.env` file (with names only) and keep it out of Git.
- Create test-only accounts for the services you will use.
- Read the ground rules and understand what is and is not allowed during testing.

**What you can do after the application code and migrations are available:**
- Install the project libraries.
- Create the PostgreSQL databases and run the migrations.
- Fill in the real values in `.env`.
- Start Consulto and TaskBoard.
- Test the connection between the two apps.

### 1. What we are setting up

Consulto is an AI helper for a small software agency. It reads emails, finds leads, reads meeting transcripts, drafts scope of work, sends follow-ups and invoices, and learns from team corrections. TaskBoard is a second, separate application that runs the real project once a client says yes.

- **What should I do?** Understand that Consulto and TaskBoard are two separate applications. Each one has its own PostgreSQL database. They talk to each other using APIs and webhooks.
- **Why do I need to do it?** Knowing the two apps are separate helps you set up two databases and two running apps, not one.
- **How can I check whether it worked?** You can say in one sentence: "Consulto is for sales and planning; TaskBoard is for project delivery; they connect by API and webhook."

A short glossary:
- **API:** a direct request one app sends to another app to get or change data.
- **Webhook:** an automatic message one app sends to another app when something happens.
- **Environment variable:** a named setting (such as a key or address) the app reads from its environment instead of from source code.
- **Migration:** a file that creates or updates database tables.
- **RLS (Row-Level Security):** database rules that decide which rows a user is allowed to read or change.
- **Repository:** the project folder tracked by Git.

### 2. What we need before starting

- A computer where you can install software and open a terminal.
- Visual Studio Code (VS Code), a code editor. You will use it to open the project folder and run commands in its built-in terminal.
- Git, a tool that downloads and tracks project files.
- PostgreSQL, the only allowed database. You can use a local PostgreSQL install, or a PostgreSQL service such as Supabase or Neon. **Needs confirmation:** which PostgreSQL host is used for local development and for the live link.
- The project repository. **Needs confirmation:** the exact repository URL and the real folder name.
- A test-only email inbox, test meetings and test clients. Never use real client data.
- Test accounts and keys for the services named in the Tools and Environment variables sections: OpenRouter, an email provider, Google, Fathom, Zoom and Stripe test mode. Only use test accounts. **Needs confirmation:** which accounts are required for the first local run.
- Ground rules you must follow: PostgreSQL only; test inboxes, test meetings and test clients only; payments in Stripe test mode only; no email may reach a real person during testing; keys and passwords only in environment settings or encrypted in the database; never put keys in GitHub or show them in videos; AI model names in this README must match the code.

- **What should I do?** Collect only test accounts and confirm the ground rules.
- **Why do I need to do it?** This prevents real client data leaks and secret exposure.
- **How can I check whether it worked?** You can confirm that no real client inbox is connected, Stripe is in test mode, and no key or password is in the repository.

### 3. Software and tools installation

These tools are installed on your computer. You only do this once.

1. **Install Git**
   - **What should I do?** Install Git from its official website, then reopen your terminal.
   - **Why do I need to do it?** Git downloads the project and tracks changes.
   - **How can I check whether it worked?** Run `git --version`. You should see a version number, not "command not found".

2. **Install PostgreSQL**
   - **What should I do?** Install PostgreSQL from its official website, or use a PostgreSQL service if your team has confirmed one.
   - **Why do I need to do it?** PostgreSQL is the only allowed database, and Consulto and TaskBoard each store their data in PostgreSQL.
   - **How can I check whether it worked?** Run `psql --version`. You should see a version number, not "command not found".
   - **Needs confirmation:** the required PostgreSQL version and whether a local install or a hosted service is used.

3. **Install the language runtime**
   - **What should I do?** Install the runtime the application uses. Runtime means the program that runs the app code, such as Node.js or Python.
   - **Why do I need to do it?** The app code cannot run without its runtime.
   - **How can I check whether it worked?** Run the runtime's version command once the runtime is confirmed. **Needs confirmation:** the runtime (Node.js and/or Python) and its required version. The repository mentions `node_modules/` and `__pycache__/` in `.gitignore`, but this does not confirm the runtime.

4. **Install VS Code**
   - **What should I do?** Install VS Code from its official website.
   - **Why do I need to do it?** VS Code lets you open the project folder, edit files and run terminal commands in one place.
   - **How can I check whether it worked?** Open VS Code and open its terminal from the menu (Terminal > New Terminal).

### 4. Project environment setup

1. **Clone (download) the project**
   - **What should I do?** In a terminal, clone the repository and open its folder. Then open that folder in VS Code.
   - **Why do I need to do it?** The project files must be on your computer before you can work on them.
   - **How can I check whether it worked?** Run `ls` on macOS/Linux or `dir` on Windows in the project folder. You should see `README.md` and `.gitignore`. A fresh Git clone may not contain `.env` because it is ignored by Git. If `.env` is missing, create it locally as explained in Section 6. In VS Code, the Explorer should show the same files.
   - **Needs confirmation:** the exact repository URL and the real folder name. Do not type a guessed URL or path.

2. **Understand the current files**
   - **What should I do?** Look at the project folder. Right now it contains documentation only: `README.md`, `.env` and `.gitignore`. There is no application code, package file, start script or migration yet.
   - **Why do I need to do it?** It helps you know which setup steps can be done now and which must wait for the code.
   - **How can I check whether it worked?** You can list the files in the folder and confirm you only see the documentation files listed above.

3. **Install project libraries (after code is available)**
   - **What should I do?** Once the application code and its dependency file are added, run the install command defined by that project. A dependency file is a list of the libraries the app needs, such as `package.json` or `requirements.txt`.
   - **Why do I need to do it?** The app imports libraries that must be downloaded before it can run.
   - **How can I check whether it worked?** The install command finishes without errors, and the installed files or package list appear. **Needs confirmation:** the dependency file, the exact install command and the runtime. Do not guess the command.

4. **Keep secrets out of Git**
   - **What should I do?** Keep `.env` local. Do not commit it or paste its values into chat, the README, source code, GitHub, screenshots or videos.
   - **Why do I need to do it?** Document 0 requires keys and passwords to stay only in environment settings or encrypted in the database.
   - **How can I check whether it worked?** `.gitignore` already lists `.env` (verified in this repository). Run `git status` and confirm `.env` is not listed as a file to commit.

### 5. Database setup

Consulto and TaskBoard are separate applications. Each one has its own separate PostgreSQL database. Do not put both apps in one database.

1. **Start PostgreSQL**
   - **What should I do?** Start your local PostgreSQL service, or open your hosted PostgreSQL dashboard if your team uses Supabase or Neon.
   - **Why do I need to do it?** The database must be running before the apps can connect to it.
   - **How can I check whether it worked?** Run `psql --version` to check whether the PostgreSQL command-line tool is installed. This does not check whether the database server is running. Test the server connection after the actual database connection details are confirmed. **Needs confirmation:** the host, port, username and authentication method.

2. **Create the Consulto database**
   - **What should I do?** Create an empty PostgreSQL database for Consulto.
   - **Why do I need to do it?** Consulto stores its tables and data in its own database.
   - **How can I check whether it worked?** List the databases in PostgreSQL and confirm your Consulto database appears. **Needs confirmation:** the real database name, owner and exact creation command. Do not use a guessed database name.

3. **Create the TaskBoard database**
   - **What should I do?** Create a second, separate empty PostgreSQL database for TaskBoard.
   - **Why do I need to do it?** TaskBoard is a separate application and must not share the Consulto database.
   - **How can I check whether it worked?** List the databases and confirm both the Consulto database and the TaskBoard database appear as separate entries. **Needs confirmation:** the real TaskBoard database name, owner and exact creation command.

4. **Run the migrations (after migration files are available)**
   - **What should I do?** Run the Consulto migration files against the Consulto database, and the TaskBoard migration files against the TaskBoard database.
   - **Why do I need to do it?** Migrations create the tables the apps need. The database tables listed in this README describe the planned schema, but this repository has no migration files yet, so none can be verified.
   - **How can I check whether it worked?** All planned tables exist in the correct database. For example, confirm the Consulto tables are in the Consulto database and the TaskBoard tables are in the TaskBoard database. **Needs confirmation:** the migration tool, commands and files.
   - **Important:** before relying on the database, confirm the migrations include the planned RLS policies and the unique constraint on `emails.message_id` needed to prevent duplicate emails. **Needs confirmation.**

### 6. Environment variables configuration

Environment variables are named settings the app reads at run time. They keep configuration and secrets out of the source code. This section lists names only. Never commit real values.

1. **Create your local `.env` file**
   - **What should I do?** In the project folder (next to `README.md`), create or edit `.env`. If an `.env.example` file is later added, copy it to `.env` first. If it does not exist, create `.env` yourself.
   - **Why do I need to do it?** The app reads its settings and secrets from this file during local development.
   - **How can I check whether it worked?** `.env` exists in the project folder. **Needs confirmation:** whether `.env.example` will be added and what it contains.

2. **Set the variable names**
   - **What should I do?** Use the variable names listed in this README's Environment variables section. Fill in values locally only. The current local `.env` contains only `DATABASE_URL` and `OPENROUTER_API_KEY`. The other names (`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `TOKEN_ENCRYPTION_KEY`, `STRIPE_TEST_SECRET_KEY`) are planned and marked **Needs confirmation** - they are not in the current `.env`.
   - **Why do I need to do it?** These variables connect the app to the database, AI models and outside tools.
   - **How can I check whether it worked?** The app starts without errors about missing settings. **Needs confirmation:** the complete list of required variable names, the exact values and which ones are needed for the first local run.

3. **Configure the live host later**
   - **What should I do?** When you deploy, set the variables in the live host's dashboard, not in a committed file.
   - **Why do I need to do it?** Secret values must not be stored in GitHub or in a committed file.
   - **How can I check whether it worked?** The live host's environment settings show the required variable names, and the repository still contains no secret values.

4. **Never expose secrets**
   - **What should I do?** Never paste real keys into chat, the README, source code or GitHub. Never show keys in screenshots, screen recordings or videos.
   - **Why do I need to do it?** Document 0 requires this, and leaked keys can expose the agency's data.
   - **How can I check whether it worked?** You can confirm no secret appears in the repository or in your shared screen.

### 7. Consulto and TaskBoard connection

Consulto and TaskBoard are two separate apps with two separate PostgreSQL databases. They communicate in two directions:

- **API (Consulto asks TaskBoard):** Consulto sends a direct request to a TaskBoard endpoint and gets an answer. Examples from the design: get projects, get tasks, create a project, update a task, add a comment.
- **Webhook (TaskBoard tells Consulto):** when something happens in TaskBoard (for example a new project, a task change or a client comment), TaskBoard sends an automatic message to a Consulto URL.

Planned handling rules (design only for now - **Needs confirmation** in code):
- **Authentication:** each request carries a signature or token; the receiver rejects anything that fails the check.
- **Duplicate prevention:** every event has a unique `event_id`; if it is already stored, the repeat is ignored.
- **Retries:** if delivery fails, retry a few times with growing gaps, then mark it Failed for an admin to retry.
- **Delivery history:** every send is logged (`Webhook_Logs` in TaskBoard) with request details, response status, attempt count and delivery status.
- **Backup:** a scheduled daily check compares TaskBoard changes with Consulto records and fills any gaps.

- **What should I do?** Set up the connection only after both apps are implemented and both databases exist. Keep the planned rules above in mind.
- **Why do I need to do it?** Consulto must receive TaskBoard updates once, even if a message is delayed or repeated.
- **How can I check whether it worked?** You can confirm the connection settings point to the correct app URLs and that no real secret value is written in a committed file. **Needs confirmation:** the exact endpoints, webhook event list, authentication setup and where each secret is stored.

### 8. How to run the project

1. **Start Consulto (after application code is available)**
   - **What should I do?** In the Consulto project folder, run the start command defined by the project.
   - **Why do I need to do it?** This starts the Consulto web server so you can open it in a browser.
   - **How can I check whether it worked?** The terminal shows a local web address and the app page loads in your browser without a server crash. **Needs confirmation:** the start command, project folder, local URL and port.

2. **Start TaskBoard (after TaskBoard code is available)**
   - **What should I do?** Open TaskBoard's own folder or repository and run its start command. TaskBoard is not in this repository.
   - **Why do I need to do it?** TaskBoard is a separate application and needs its own running server.
   - **How can I check whether it worked?** TaskBoard's page loads in your browser and you can log in with a test account. **Needs confirmation:** TaskBoard's repository location, start command, URL and port.

3. **Open both apps**
   - **What should I do?** Open the Consulto URL and the TaskBoard URL in your browser.
   - **Why do I need to do it?** This confirms both apps are running before you test the link between them.
   - **How can I check whether it worked?** Both pages load, and neither terminal shows a database-connection error. **Needs confirmation:** the exact URLs and ports.

### 9. How to test everything

Follow the ground rules during every test: test data only, Stripe test mode only, and no email may reach a real person.

1. **Check each app by itself**
   - **What should I do?** Open Consulto and TaskBoard in your browser, sign in with a test account and check the terminal logs for errors.
   - **Why do I need to do it?** It confirms the basics work before you test the connection.
   - **How can I check whether it worked?** Both apps load, you can sign in with a test account, and the terminals show no database-connection errors. **Needs confirmation:** URLs, ports, login details and whether test accounts exist yet.

2. **Test Consulto and TaskBoard talking to each other**
   - **What should I do?** Start both apps. Make Consulto reachable from TaskBoard. While testing on your laptop, expose Consulto with a secure tunnel (a temporary public link to your local server) and put that URL in TaskBoard's webhook settings. Then add a comment in TaskBoard.
   - **Why do I need to do it?** This proves the API and webhook link works.
   - **How can I check whether it worked?** Consulto records the new comment exactly once, not twice. **Needs confirmation:** the tunnel tool and command, TaskBoard's webhook settings location and the exact webhook URL format.

3. **Test duplicate and retry safety**
   - **What should I do?** Send the same event again and confirm it is not stored twice. Then stop Consulto, add a comment in TaskBoard, restart Consulto, and check whether the retry or daily backup check picks it up.
   - **Why do I need to do it?** It checks the planned duplicate-prevention, retry and backup rules.
   - **How can I check whether it worked?** No duplicate record is created, and the missed event is picked up after restart. **Needs confirmation:** whether retry and daily backfill are implemented in code.

4. **Check the safety rules**
   - **What should I do?** Confirm you used only test inboxes, test meetings and test clients, and that Stripe is in test mode.
   - **Why do I need to do it?** Document 0 requires this so testing cannot contact real people or take real payments.
   - **How can I check whether it worked?** No real person received an email, and no live payment was made.

### 10. Problems or details that still need confirmation

These items cannot be verified from this repository yet. Do not guess them; replace them with real values from the project files once available.

- The repository has no application code, package file, start script or migration files yet.
- The exact repository URL, the real project folder name and TaskBoard's repository location.
- The language runtime (Node.js and/or Python) and required version numbers.
- The install command, start commands and ports for Consulto and TaskBoard.
- The real PostgreSQL host, port, database names, owners and creation commands for both apps.
- The migration tool, migration commands and migration files for both apps.
- The complete list of required environment variable names and their values (only `DATABASE_URL` and `OPENROUTER_API_KEY` are present in the current local `.env`).
- Whether `.env.example` will exist and what it will contain.
- How Fathom, Zoom, Google Calendar, Google Sheets and email provider credentials are configured.
- The secure tunnel tool and command, TaskBoard's webhook settings location and the exact webhook URL format.
- Whether webhook retry, daily backfill, RLS policies and the unique constraint on `emails.message_id` are implemented in code and migrations.
- AI model names must be checked against today's model list and must match the real code/configuration before they are treated as final.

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
