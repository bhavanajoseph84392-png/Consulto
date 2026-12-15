# Consulto

Consulto is an AI helper for a small software agency. It handles leads, emails, meeting transcripts, scope of work, follow-ups and invoices, and it connects to TaskBoard, a second app, through webhooks and APIs.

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

## AI models

| Job | Model name |
|-----|------------|
| Email classification | nvidia/nemotron-3-nano-30b-a3b |
| Meeting summaries and points | nvidia/nemotron-3-ultra-550b-a55b:free |
| Draft writing | nvidia/nemotron-3.5-lightning:free |

## Environment variables

- DATABASE_URL (server only)
- SUPABASE_URL
- SUPABASE_ANON_KEY
- SUPABASE_SERVICE_ROLE_KEY (server only, never in the frontend)
- TOKEN_ENCRYPTION_KEY (server only, encrypts stored credentials)
- STRIPE_TEST_SECRET_KEY (server only)
- OPENROUTER_API_KEY (server only)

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

- admin — can grant or revoke access.
- sales — sees only its agency's data.
- tech — sees only its agency's data.

## Security (RLS)

- Row-Level Security is enabled on all 18 built tables.
- Tables with agency_id are limited to the user's agency with current_agency_id().
- Child tables are limited through their parent row:
  - user_inboxes, email_inboxes: through inboxes or emails
  - transcripts, meeting_points, budget_conflicts: through meetings
  - scope_of_work, follow_ups: through leads
- integrations is limited to its owner (user_id = auth.uid()).
- Secrets are encrypted in the app and never stored in plain text or committed to GitHub.
