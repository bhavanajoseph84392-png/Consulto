# Testing Policy: Test Data Only

1. Email: `EMAIL_MODE=test` only. Send only to addresses in `TEST_RECIPIENTS`.
2. Stripe: `sk_test_` keys only. Live keys are rejected by the code.
3. Trello: one dedicated test board only, selected by `TRELLO_MODE=test`. The board ID comes from the user.
4. CSV imports: fake lead files only. Never import a real client export.
5. Database: remove any test rows you create, in the same run.
6. Live pilot with real prospects must not start until the user confirms in writing.

## Test database

Tests use `TEST_DATABASE_URL` only. That database must be separate from the app database, and migrations `001`–`007` must be applied to it once by the owner.
