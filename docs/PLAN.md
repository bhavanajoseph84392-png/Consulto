# Consulto Full Build — Phase Plan

Source: `Consulto – Start Here: How Day 1 Works (Doc 0)` (sections A–P and T). The document has no Q, R or S sections. Trello (item 9) is added because the build sheet requires it, outside the lettered set.

Status labels: **build** (office build), **bonus**, **super bonus**, **plan only**. "Plan only" follows Doc 0's 23 marked items; where a later phase explicitly asks for a minimal version, that is called out for approval.

Ground rules for every phase: PostgreSQL only, test data only, no real client data, Stripe test mode only, email only via `EMAIL_MODE=test` and `TEST_RECIPIENTS`, RLS in the database, secrets only in env/encrypted storage, no main push, no force-push, no merge.

## A. People and roles

| Item | Feature | Status |
|---|---|---|
| A1 | Four roles (Admin, Sales, Tech, Project Manager), role × screen permissions, RLS on every table/record, API uses a non-owner DB role | build |
| A2 | Invitation link: single use and expiry; wrong-person use alerts Admin (test inbox) | build (Doc 0 marks plan only; Phase 2 asks for it) |
| A3 | One person with many inboxes/sheets and Fathom/Zoom/Calendar integrations; rule for two people sharing an inbox | build |
| A4 | Secrets encrypted at rest, `TOKEN_ENCRYPTION_KEY` required, rotation without data loss, access log limited to email/name/phone | build |
| A5 | Plan limits per agency with a limit-reached message | build (Doc 0 marks plan only; Phase 2 asks for it) |

Screens: Users/Invitations (Admin), Access-denied state, Plan limit banner.
Tables: `users`, `agencies`, `invitations`, `inboxes`, `email_inboxes`, `user_inboxes`, `google_sheets`, `sheet_access`, `integrations`, new `agency_plans`, `audit_logs`.
Tests: each role on each screen/table (allow/deny); RLS with the API DB role; invite reuse/expiry/wrong email; encrypted key round-trip and rotation; plan limit blocks the next create; log exposes only approved fields.

## B. Leads and the inbox

| Item | Feature | Status |
|---|---|---|
| B1 | Classify email: new lead, old-lead reply, live client, payment question, not important (AI plus code fallback) | build |
| B2 | Lead matching rule (email first, then phone/company/name) and 3 hard cases | build |
| B3 | One stored copy per email via `message_id` unique constraint; record which inboxes received it | build |
| B4 | Link every email to a lead and a thread; survive subject changes and new threads | build |
| B5 | Sheet duplicate/empty/spelling rules and sheet-vs-email authority | plan only (live Google Sheets is super bonus) |
| B6 | Re-import protection and bulk import (50 emails) | build |

Screens: Inbox (Admin/Sales), Leads List, Lead Contact, CSV Import (Admin).
Tables: `emails`, `leads`, `inboxes`, `email_inboxes`, `google_sheets`, `sheet_access`, `ai_calls`; add thread fields if missing.
Tests: each classification, unclear path, same email from two inboxes (one row), duplicate file import, two email addresses for one person, same name/company/phone, thread linking, bulk import.

## C. Meetings and transcripts

| Item | Feature | Status |
|---|---|---|
| C1 | One meeting with Zoom + Fathom transcripts and extracted points | build (existing) |
| C2 | Match calendar meeting to recordings by time/participants/title with fuzzy tolerance | build |
| C3 | Definition of a "point" and 5 examples | build (definition + extraction) |
| C4 | Merge both transcripts, keep points found in only one, prove no point lost | build |
| C5 | Same point in different words; keep look-alike points separate | build |
| C6 | Budget clash stored with source and `Pending Confirmation`; Admin decides | build |
| C7 | Missing speaker names/timestamps: keep original, flag for Admin | build |
| C8 | Single-transcript path | build |
| C9 | Long transcript chunking with overlap and ordered merge | build |
| C10 | Reject AI points not found in the transcript; flag for review | build |

Screens: Meetings list, Meeting detail/transcripts, Points review, Budget conflict.
Tables: `meetings`, `transcripts`, `meeting_points`, `budget_conflicts`, `ai_calls`, `ai_corrections`.
Tests: two recordings → one meeting/two transcripts; fuzzy match/misspell; no-point-lost fixture; duplicate-meaning points; budget clash; missing speaker; one transcript; chunked long transcript; invented point rejected.

## D. Scope of work

| Item | Feature | Status |
|---|---|---|
| D1 | Six sections; Sales edits Overview/Client Requirements; Tech edits Technical Requirements/Features; PM timeline/milestones/budget; Admin review/approve | build (use existing six sections and map roles) |
| D2 | Meeting vs email clash: show both with sources, `Pending Confirmation`, Admin decides | build |
| D3 | Not-included and open-questions generation with Admin/PM review | build |
| D4 | Version history with fields and compare screen | build |
| D5 | Separate Sales lock and Tech lock; one person may hold both if permitted; editing an approved section cancels only that section's lock; read-only when both locks on | build |
| D6 | After both locks: no direct edit; client change starts a new version | build |
| D7 | Two simultaneous editors: optimistic conflict check | build |
| D8 | Human edit after AI draft: save original, edited text, person, time; ask for confirmation | build |

Screens: Scope editor (section locks), Version compare, Conflict review.
Tables: `scope_of_work`, new `scope_versions`, new `scope_locks`, `approvals`, `audit_logs`.
Tests: D5 tests 1–4 (who can lock, both locks, single-person, edit cancels only that lock); read-only after both locks; compare two versions; simultaneous edit gets 409; edit after approval requests new approval; clash display.

## E. Estimate and proposal

| Item | Feature | Status |
|---|---|---|
| E1 | AI hours estimate from similar past features | plan only |
| E2 | Tech hours override saved for future estimates | plan only |
| E3 | Price from hours × hourly rate; price rules table with discount limit | build (existing price rules) |
| E4 | Discount above limit goes to approval, never auto-sent | build |
| E5 | Scope change after proposal creates a new estimate and proposal | build |

Screens: Estimates (Admin/Sales per API), Price rules (Admin), Proposal draft, Approval queue (Admin).
Tables: `estimates`, `price_rules`, `approvals`, new `proposals` (content/version/status), `ai_calls`.
Tests: hours × rate math; discount at/over limit; over-limit stays pending; scope edit after proposal creates new estimate/proposal; final proposal blocked without latest approval.

## F. Rules

| Item | Feature | Status |
|---|---|---|
| F1–F4 | Admin vs user rule clash, clash detection, promotion to company rule, rule versioning | plan only (bonus if approved) |

Screens (if built): Rules list/editor, clash notice.
Tables (if built): new `rules`, `rule_versions`.
Tests (if built): precedence, clash detection, promotion, old drafts unchanged.

## G. Chat with the agent

| Item | Feature | Status |
|---|---|---|
| G1–G3 | Read-only chat scope, rule-change approval, per-user learning and "pending today" | plan only until separately approved |

Screens: Chat panel (read-only). Tables: `ai_calls`, `lessons`, `approvals`; no new tables until approved.

## H. Lessons

| Item | Feature | Status |
|---|---|---|
| H1 | Lesson fields and storage | build (existing `lessons`, `ai_corrections`) |
| H2 | When to save a lesson (not spelling-only; client-specific handling) | build |
| H3 | Pick relevant lessons for a new draft; risks | build |
| H4 | Cap lessons sent to the AI (ranked subset) | build |
| H5 | Prove the next draft is better; screen and test | build |
| H6 | Conflicting/wrong lessons; removal | build |
| H7 | Edits-over-time chart | build |
| H8 | Counting 20 approved-no-edit emails before autonomous send | plan only |

Screens: Lessons list/review, edit-rate chart, correction form.
Tables: `lessons`, `ai_corrections`, `ai_calls`, `approvals`.
Tests: save/ignore rules; relevant selection; cap; before/after comparison; conflict resolution; removal; counter resets on edit.

## I. Follow-ups and invoices

| Item | Feature | Status |
|---|---|---|
| I1–I16 | Start/stop rules, 1/3/5 days, settings, stop reasons, alternate email/thread, reply-vs-due race, duplicate-run lock, downtime catch-up, test clock, proposal/invoice follow-ups, do-not-email, human approval, sending inbox, templates, timestamps | build (I7 uses `FOR UPDATE SKIP LOCKED`) |
| J1 | Stripe test-mode invoice, paid status, duplicate/late notification handling | build (needs user `sk_test_` key) |
| J2 | Payment → project-start order and partial-failure rule | build |
| J3 | Project-start recipient rules for partial/wrong/third-party payment | plan only |

Screens: Follow-up settings/templates, Follow-up queue, Invoices (Admin), Do-not-email state.
Tables: `follow_ups`, `follow_up_settings`, `follow_up_templates`, `invoices`, `do_not_email` rules, new `payment_events`, `projects`.
Tests: 1/3/5 schedule; stop on reply/do-not-email/proposal/invoice; alternate sender; same-minute reply wins; two concurrent runs send once; 3-day downtime; test clock; invoice customer reuse; duplicate webhook processed once; partial payment pauses project start.

## J. Payment and project start — see I/J above

Covered by J1–J3 in section I. Additional tests: late payment notification updates once; wrong amount or payer pauses start and alerts Admin.

## K. During and after the project

| Item | Feature | Status |
|---|---|---|
| K1–K12 | TaskBoard comment sync (webhook vs polling), API/webhook definitions, signature verification, dedupe, retries, daily reconciliation, event schema, mutual auth, unified activity list, AI classification, review requests | plan only |

Screens (if built): Project activity, Review requests. Tables (if built): new `project_updates`, `webhook_logs`, `review_requests`.
Tests (if built): real/fake/repeated/late/lost messages; signature; retry limits; daily check resume point.

## L. Script library

| Item | Feature | Status |
|---|---|---|
| L1–L5 | Three repeatable script jobs, script lookup, permissions, approval, token-savings formula | plan only (existing `script_library` table) |

## M. Cost and quality

| Item | Feature | Status |
|---|---|---|
| M1–M3 | Cheap vs strong model by job, per-call cost fields, cheaper-model proof set | plan only (existing `ai_calls`) |

## N. Whole system and failure handling

| Item | Feature | Status |
|---|---|---|
| N1 | End-to-end client path with table changes and actor (code/AI/human) | build |
| N2 | Code vs AI job list; Tools table for README | build |
| N3 | Wrong/broken AI output: review, correction, retry | build |
| N4 | AI slow/down: saved data still usable; pending AI work queued | build |
| N5 | AI retry/usage cap and Admin alert | build |
| N6 | Prompt-injection protection for emails/transcripts | build |
| N7 | Minimum data sent to AI; role-based visibility | build |
| N8 | Concurrent edits/double submissions | build |
| N9 | UTC storage, local display, working-hours/holiday send rules | build |
| N10 | Multi-agency readiness now vs later | build |
| N11 | Line-by-line review of AI-assisted code | build |
| N12 | Client reply draft → edit → human approve → send; test-mode safety | build |

Screens: none new; existing screens gain status/error states.
Tables: `ai_calls`, `audit_logs`, `approvals`, `emails`, `follow_ups`.
Tests: each failure path; AI down; retry cap; injection fixture; role visibility; concurrent writes; timezone/weekend/holiday send; draft cannot send outside test recipients.

## P. Your own ideas

| Item | Feature | Status |
|---|---|---|
| P1 | At least 15 original edge cases | plan only |
| P2 | Five stakeholder questions | plan only |
| P3 | One disagreement with the questions and why | plan only |
| P4 | One extra team-happiness feature | plan only |
| P5 | Riskiest part and Plan B | plan only |

## T. TaskBoard (App 2)

| Item | Feature | Status |
|---|---|---|
| T1–T6 | TaskBoard tables, client/team roles/screens, API calls and keys, webhook UI/send history, hosting and tunnel | plan only / super bonus; separate repo, never built in Consulto |

## Item 9 — Trello (outside A–T)

| Item | Feature | Status |
|---|---|---|
| 9 | Create card, comment, move card; test board allow-list; lead↔card mapping via migration 005 | plan only until the test board ID, four list names and migration 005 are approved |

## Screens (pilot)

Admin/Sales: Login, Leads List, Lead Contact, Inbox, Meetings/Transcripts, Scope editor + version compare, Proposal draft, Estimates, Follow-up queue, CSV Import (Admin). Admin only: Approvals queue, Price rules, Invoices, Users/Invitations, Plan settings.

## Phase order and approval gates

1. Phase 0 plan (this file) — START: approval to begin Phase 1.
2. Phase 1 test-data cleanup — no delete without written "delete/approved".
3. Phase 2 access control — APPROVAL: add Tech + Project Manager roles now?
4. Phase 3 leads/inbox/email.
5. Phase 4 meetings/scope.
6. Phase 5 estimates/proposals — APPROVAL: build section F rules?
7. Phase 6 follow-ups/invoices — requires `sk_test_` key; APPROVAL for any email sending.
8. Phase 7 Trello — requires board ID, list names, migration 005 approval.
9. Phase 8 chat agent and scripts — APPROVAL before any build (default plan only).
10. Phase 9 TaskBoard — separate app; APPROVAL whether to build at all.
11. Phase 10 docs/tests/deploy — APPROVAL: Vercel or Render.

## Unknowns to resolve before their phase

- Four roles vs current Admin/Sales (Phase 2 approval).
- Whether section F rules and section G chat are built (default plan only).
- Five unclear/test leads: two seed or user data; delete/keep instructions.
- Stripe `sk_test_` key presence for Phase 6 tests.
- Trello board ID, four list names, migration 005 approval.
- TaskBoard build decision and hosting choice.
