# Consulto

Consulto is an AI helper for a small software agency. It handles leads, emails, meeting transcripts, scope of work, follow-ups and invoices, and it connects to TaskBoard, a second app, through webhooks and APIs.

## Tables and columns

### Consulto

**users**
- id — the unique ID of the user.
- company_id — the company the user belongs to.
- name — the user's name.
- email — the user's email address.
- role — what the user may do.
- Reason: who uses the app and what they may do.

**email_accounts**
- id — the unique ID of the connected inbox.
- user_id — the user who owns the inbox.
- company_id — the company the inbox belongs to.
- email_address — the inbox address.
- provider — the email provider.
- status — whether the connection is active.
- credential_ref — a reference to the stored credential (not the credential itself).
- Reason: connected inboxes. Unique on provider and email_address.

**sheet_connections**
- TBD.

**sheet_access**
- user_id — the user.
- sheet_id — the sheet.
- Reason: which users may use a sheet.

**integrations**
- TBD.

**emails**
- message_id (unique) — the email's unique ID, so it is stored once.
- TBD.
- Reason: each email is stored once.

**leads**
- TBD.

**meetings**
- TBD.

**transcripts**
- TBD.

**meeting_points**
- source text — the text the point came from.
- timestamp — where in the meeting the point came from.
- TBD.
- Reason: each point can be traced back to its source.

**scope_versions**
- version number — which version this is.
- updated time — when the version was saved.
- person who made the change — who edited it.
- scope content — the scope text for this version.
- Reason: keeps the history of the scope.

**approvals**
- TBD.

**estimates**
- original AI estimate — what the AI estimated.
- updated hours — the team's corrected hours.
- feature name — which feature the change is about.
- project details — the project the work belongs to.
- reason for change — why the team corrected it.
- person's name — who made the correction.
- Reason: learns from the team's corrections.

**price_rules**
- hourly rate — the rate used for pricing.
- taxes — the taxes applied.
- discount limits — how much discount is allowed.
- Reason: keeps prices consistent.

**lessons**
- id — the unique ID of the lesson.
- description — what the AI should learn.
- reason — why the lesson exists.
- draft type — which kind of draft the lesson applies to.
- client id — the client it applies to.
- source edit id — the edit the lesson came from.
- created at — when it was created.
- created by — who created it.
- status — whether the lesson is active.
- Reason: what the AI should learn from corrections.

**follow_up_settings**
- follow-up days (1, 3, 5) — when follow-ups are sent.
- Reason: when follow-ups are sent.

**follow_up_templates**
- TBD.

**follow_ups**
- TBD.

**invoices**
- invoice id — the invoice's unique ID.
- payment status — whether it is paid.
- Reason: tracks payment.

**script_library**
- script name — the name of the saved script.
- purpose — what the script is for.
- input — what it takes in.
- output — what it produces.
- status — whether it is active.
- Reason: saved scripts for repeated jobs.

**ai_calls**
- model name — the AI model used.
- input tokens — tokens sent to the model.
- output tokens — tokens returned by the model.
- cost — the cost of the call.
- date — when the call happened.
- lead or project id — what the call was for.
- Reason: AI cost per lead and per project.

**ai_edits**
- original AI text — what the AI wrote.
- edited text — what the person changed it to.
- person's name — who edited it.
- date and time — when it was edited.
- changes made — what was changed.
- approved version — the final approved text.
- Reason: learns from edits.

**audit_logs**
- TBD.

**review_requests**
- project completion date — when the project finished.
- review schedule — when reviews should be requested.
- review site — which site the review is on.
- last request date — when the review was last requested.
- client response — what the client did.
- Reason: review requests on each site.

### TaskBoard

**Users**
- user id — the unique ID of the user.
- name — the user's name.
- email — the user's email address.
- password hash — the stored, hashed password.
- role — what the user may do.
- Reason: who logs in and their role.

**Projects**
- project id — the unique ID of the project.
- project name — the name of the project.
- client id — the client the project belongs to.
- description — what the project is.
- status — where the project stands.
- Reason: the client's projects.

**Tasks**
- task id — the unique ID of the task.
- project id — the project the task belongs to.
- task title — the name of the task.
- description — what the task is.
- assigned user — who is doing the task.
- status — where the task stands.
- Reason: the work on each project.

**Comments**
- comment id — the unique ID of the comment.
- task id — the task the comment is on.
- user id — who wrote the comment.
- comment text — what was said.
- created time — when it was written.
- Reason: client and team replies on tasks.

**Attachments**
- attachment id — the unique ID of the attachment.
- task id — the task the file is on.
- file name — the name of the file.
- file location — where the file is stored.
- Reason: files on tasks.

**Webhooks**
- webhook id — the unique ID of the webhook.
- destination URL — where events are sent.
- event type — which event triggers it.
- active status — whether it is on.
- Reason: where events are sent.

**Webhook_Logs**
- log id — the unique ID of the log entry.
- event id — the event that was sent.
- destination URL — where it was sent.
- event type — which event it was.
- request details — what was sent.
- response status — what came back.
- attempt count — how many times it was tried.
- last attempt time — when it was last tried.
- delivery status — whether it was delivered.
- Reason: tracks each send and its retries.

## Tools

| Tool | Who runs it (Code or AI) | Why |
|------|--------------------------|-----|
| OpenRouter | AI | Gives access to the NVIDIA Nemotron models used for the AI jobs. |
| Gemini or OpenRouter | AI | Optional alternative model provider for the same AI jobs. |
| PostgreSQL with pgvector on Supabase or Neon | Code | The only database; stores all tables and vector data. |
| Gmail API, IMAP, POP, SMTP | Code | Reads and sends emails for the connected inboxes. |
| Google Sheets API | Code | Reads the Leads sheet for import and cleaning. |
| Fathom API | Code | Gets meeting recordings and transcripts. |
| Zoom API | Code | Gets meeting recordings and transcripts. |
| Google Calendar API | Code | Gets meeting details to match transcripts to meetings. |
| Stripe test mode | Code | Creates test invoices and checks payment status. |
| Vercel or Render | Code | Hosts the live link. |
| Claude Code | Development helper, not part of the app | Helps write code; not used at runtime. |

## AI models

| Job | Model name |
|-----|------------|
| Email classification | nvidia/nemotron-3-nano-30b-a3b |
| Meeting summaries and points | TBD |
| Draft writing | TBD |

## Environment variables

- TBD.
- OPENROUTER_API_KEY — the key used to call the OpenRouter models. Stored only in .env.

## Setup

1. Clone the repository: TBD.
2. Install dependencies: TBD.
3. Create a local PostgreSQL database: TBD.
4. Copy `.env.example` to `.env` and fill in the values: TBD.
5. Run the migrations: TBD.
6. Start the app: TBD.

## Ground rules

- PostgreSQL is the only database.
- Only test inboxes, test meetings and test clients are used.
- Payments are in Stripe test mode.
- No email may reach a real person during testing.
- Keys are never committed to GitHub.
- AI model names in this README must match the code.
