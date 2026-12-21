# Step 5 — Backend security and reliability foundation

## Implemented in this stage

- Added a request-body limit middleware before FastAPI parsing.
- Default non-trading request body limit: 1 MiB (`MAX_REQUEST_BODY_BYTES`).
- Trading request body limit: 64 KiB (`MAX_TRADING_BODY_BYTES`).
- Limits apply to both declared Content-Length and streamed/chunked request bodies.
- Oversized requests receive HTTP 413 before route handlers or JSON parsing run.
- Rate-limit identity now uses a SHA-256 digest of the full bearer authorization header rather than retaining a token suffix in limiter keys.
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

The application currently creates tables through SQLAlchemy metadata and contains a small compatibility migration helper. Introducing Alembic against an already-running database requires a reviewed baseline and an explicit production stamp/upgrade plan. This stage does not run schema DDL against the live database or guess the deployed schema. Before introducing the first Alembic migration, take a database backup, inspect the actual deployed tables, and create a baseline migration that safely adopts the existing schema.

## Verification

- Run `cd backend && pytest`.
- Run the existing Android and iOS CI workflows to confirm the backend middleware change did not affect app builds.
- These tests do not prove multi-instance rate limiting or production edge configuration; those require deployment-level validation.
