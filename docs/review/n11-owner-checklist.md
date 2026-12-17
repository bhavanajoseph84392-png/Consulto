# N11 — Owner Review Checklist for AI-Assisted Code

> To be completed by a reviewer with owner access.

## Commits to Review (`feature/build-scope`)
- `8c2f7ac` — Phase 1: lessons H2–H7, README updates, and `test_approvals` unique email
- `7190542` — Phase 1 (A2–A4) and separate `TEST_DATABASE_URL` isolation
- `88cc48c` — Enforce invitation agency isolation, test-inbox alerts, and user creation on accept
- `6cab364` — Phase 2 (I5, I8, I9, I10): alternate email reply, downtime due check, test clock, and follow-up types
- `9208913` — Phase 3 (B2, B3, B4, B6): lead matching, email dedupe, thread linking, and bulk import
- `bbfeac0` — Phase 4 (C2–C10): calendar matching, transcript merge/dedupe, budget clash, chunking, and hallucination filter
- `7219eaa` — Phase 5 (D2–D8): scope clashes, not-included/questions, versions, locks, and 409 conflict
- `0d5b385` — Phase 6 (E4, E5): over-limit discount approval and scope-change new estimate
- `2cb2d4d` — Phase 7 (N1–N10, N12): whole-system guards, AI retry cap, prompt-injection filter, working hours, and reply gate

## Checklist
- [ ] **Auth & tenant isolation:** Every query in `app/*.py` filters by `current_user["agency_id"]` and uses `connect_api` (non-owner `consulto_app` role) where RLS applies.
- [ ] **Secrets & `.env`:** No secrets, keys, or `.env` values are committed or logged; `TOKEN_ENCRYPTION_KEY` is required at startup.
- [ ] **Migrations:** `migrations/006_integrations_unique.sql`, `migrations/007_drop_duplicate_integrations_constraint.sql`, and `migrations/008_scope_versions_and_locks.sql` are safe for production.
- [ ] **Test-mode safety:** `EMAIL_MODE=test` / `TEST_RECIPIENTS` and `TEST_DATABASE_URL` guards cannot be bypassed in tests or production.
- [ ] **Tests:** All 47 tests in `.\.venv\Scripts\python.exe -m unittest` pass against `TEST_DATABASE_URL`.
