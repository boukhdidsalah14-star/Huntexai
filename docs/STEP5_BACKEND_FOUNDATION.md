# Step 5 — Backend security and reliability foundation

## Implemented in this stage

- Added a request-body limit middleware before FastAPI parsing.
- Default non-trading request body limit: 1 MiB (`MAX_REQUEST_BODY_BYTES`).
- Trading request body limit: 64 KiB (`MAX_TRADING_BODY_BYTES`).
- Limits apply to both declared Content-Length and streamed/chunked request bodies.
- Oversized requests receive HTTP 413 before route handlers or JSON parsing run.
- Rate limiting always applies a client-IP bucket, so arbitrary/rotating Authorization headers cannot bypass the primary limit; `/me/` routes also receive a SHA-256 token bucket without storing raw tokens.
- Rate-limit key-capacity handling now prunes expired buckets and fails closed for new identities if the bounded map remains full; it no longer clears all active limits.
- Middleware order was corrected so rate limiting runs before request-body buffering.
- Existing per-process sliding-window limits remain configurable:
  - `RATE_LIMIT_PER_MIN` (default 120)
  - `RATE_LIMIT_TRADING_PER_MIN` (default 20)
- Added regression tests for declared and chunked oversized requests, accepted body replay, and rate-limit policy.

## Existing protections confirmed during the audit

- Account-scoped emergency stop blocks new BUY orders while leaving SELL available to reduce exposure.
- Append-only audit log table and account-scoped audit retrieval endpoint exist.
- Existing rate limiter has a bounded key count and separate trading bucket.
- Trade endpoints re-check premium entitlement and risk policy server-side.
- Existing test coverage includes emergency-stop behavior and secret-like audit field redaction.

## Deployment and scaling notes

- The limiter is process-local. A multi-instance deployment must also apply a shared edge or Redis-compatible rate limiter; otherwise each instance has an independent counter.
- Request limits are enforced in the application. The hosting edge should also have a maximum request size and connection timeout configured.
- Defaults can be tuned through environment variables listed above. Keep trading payloads small; signed transactions are currently capped by the existing endpoint validation.

## Intentionally not migrated automatically

The current schema is declared across `backend/app/main.py`, `backend/app/ext_routes.py`, and `backend/app/trading_routes.py`; `Base.metadata.create_all(engine)` runs during API import/startup, and `main.py` also runs a hand-written compatibility alteration for `signal_history`. There is no Alembic configuration or migration history in the repository, and `alembic` is not a backend dependency. The declared tables include core account/trading/audit tables (`users`, `risk_policies`, `trade_intents`, `signal_history`, `trial_signal_deliveries`, `trade_records`, `emergency_stops`, `audit_logs`), plus billing/push/preferences/portfolio tables and paper-trading/delegated-authorization tables.\n\nA production schema comparison cannot be completed from repository access alone: the deployed database connection and live catalog were not exposed to this audit, and no database credentials were requested or accessed. Therefore no Alembic baseline or production DDL was guessed or applied. Before adding Alembic, obtain a provider-generated backup/snapshot, inspect the live schema and indexes, compare it with `Base.metadata`, then create and test a baseline migration against a restored copy. Only after that review should the live database be stamped/upgraded in a controlled maintenance window. Until then, retain the existing startup behavior and document the migration as a release blocker for schema-changing work.

## Verification

- Run `cd backend && pytest`.
- Added regression coverage for key-capacity exhaustion and expired-bucket reclamation.
- Run the existing Android and iOS CI workflows to confirm the backend middleware change did not affect app builds.
- These tests do not prove multi-instance rate limiting or production edge configuration; those require deployment-level validation.
