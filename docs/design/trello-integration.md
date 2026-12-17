# Trello Integration (Pilot) — Design

Status: design only; no code, migration, or config changed.

## 1. Purpose

Consulto is the source of truth. For the pilot it sends three things to Trello:

- Create one card per lead in a configured board/list when the lead is created/synced.
- Add a comment to that card with a notable event (e.g. meeting notes or proposal sent).
- Move that card to a status list (`idList`) when the lead's `status` changes (`new`, `active`, `client`, `not_interested`).

It receives nothing back from Trello in the pilot (see §5).

## 2. Outbound calls

Base URL `https://api.trello.com/1`. Paths confirmed against the official Trello REST API reference (Cards and Boards groups).

| Purpose | Method | Path | Fields sent |
|---|---|---|---|
| Resolve list IDs by name (startup/config check) | GET | `/boards/{id}/lists` | query `fields=id,name` |
| Create card for a lead | POST | `/cards` | query `idList`, `name`, `desc` (response `id`); optional `due` |
| Add comment | POST | `/cards/{id}/actions/comments` | query `text` |
| Move card on status change | PUT | `/cards/{id}` | query `idList` |

List IDs are resolved once from the board and cached in process; no hard-coded Trello IDs beyond config.

## 3. Auth

Trello accepts `key` and `token` as query parameters. Each request appends `key=<TRELLO_API_KEY>&token=<TRELLO_TOKEN>`, read from the environment only. Never print, return, or commit them.

Risk: proxying, error trackers, or access logs that record full URLs would leak both values. Mitigation: never log the full request URL or query string; log only `METHOD /1/<path>` plus response status; redact query parameters in any shared HTTP helper; do not include Trello URLs in HTTP error responses or exception tracebacks.

## 4. Storage

The existing `public.integrations` table does not fit: it is per-user (`user_id`), stores an encrypted token, and its `provider` check only allows `fathom`, `zoom`, `google_calendar`. It is for connecting a user's account, not a lead→card mapping.

Smallest option (needs a future migration, not created now): add nullable `trello_card_id text` to `public.leads` (and optionally `trello_card_url`). One card per lead, so no new table is needed. Board/list mapping lives in config (`TRELLO_BOARD_ID` plus `TRELLO_LIST_<STATUS>` env vars). A failure log can be a simple `trello_synced_at`/`trello_last_error` column pair if needed; not required for the first cut.

## 5. Inbound webhooks

Not needed for the pilot. The pilot is outbound-only: Consulto pushes lead changes to Trello and does not import Trello edits. No webhook endpoint, callback URL, or callback secret is needed.

If inbound is added later: Trello signs callbacks with HMAC-SHA1 of the raw request body using the webhook's callback secret, sent in the `X-Trello-Webhook` header; verify it against the raw body in constant time, respond 200 to the HEAD validation request, and dedupe events by `action.id` before processing.

## 6. Failure handling

All Trello work runs after the local DB write commits, so a Trello failure never blocks or rolls back a lead create or status change.

- Network timeout / 5xx: retry up to 3 times with short exponential backoff (e.g. 1s, 2s, 4s), bounded per request.
- 401: do not retry; mark Trello integration unhealthy and surface a clear config/credential error. Lead changes continue normally.
- 429: honour `Retry-After` if present, otherwise back off; retry a bounded number of times, then give up and record the failure.
- 4xx other than 401/429: do not retry; record the error.
- Card creation is not idempotent on Trello's side: persist `trello_card_id` immediately after create and check it before creating again so retries do not duplicate cards.

## 7. Safety switch

Add `TRELLO_MODE` with default `test` (same gating style as `EMAIL_MODE`). In `test` mode, calls are allowed only to board IDs listed in `TRELLO_TEST_BOARD_IDS`; any other board ID is refused before a request is made. In `off`, no Trello calls run at all. A live board requires `TRELLO_MODE=live` set explicitly in the environment; never default to live. Missing `TRELLO_MODE` behaves as `test` (safe by default). If `TRELLO_API_KEY`/`TRELLO_TOKEN` are missing, fail closed and log once, without blocking lead changes.

## 8. Open questions for the user

1. Which Trello board should the pilot use (board ID), and what are the exact list names for `new`, `active`, `client`, and `not_interested`?
2. When should the card be created: on lead creation automatically, or only when a scope/proposal is approved (or an explicit action)?
3. Which events should post comments (meeting added, scope drafted, proposal sent, invoice created), and what text should they contain?
4. What should the card title/description contain (lead name/company/email/phone; any internal fields that should stay out of Trello)?
5. For `TRELLO_MODE=test`, which test board ID(s) should be allow-listed, and who provides them?
6. Is the API key/token shared across the agency or per user, and is a single-account integration acceptable for the pilot?
