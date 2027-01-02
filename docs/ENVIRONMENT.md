# HUNTX environment configuration

Never commit environment values. Store server secrets in Render's environment settings. Do not paste secrets into chat or embed backend credentials in the mobile app.

## Current research launch

The launch is research-only. Do not enable wallet signing, swaps, transfers, automated trading, or payment checkout. Paid API keys can be added later when needed; first verify the public/free integrations and record their actual limits.

| Variable | Required now? | Purpose / handling |
|---|---|---|
| `DATABASE_URL` | Yes for persistent production data | Postgres connection. SQLite is for development/testing only. |
| `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` | Yes if using the configured Neon JWT auth flow | JWT verification for protected API routes. Verify the deployed auth configuration before launch. |
| `X_BEARER_TOKEN` | No | Official X API search. X must report unavailable if access or quota is missing. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | No | Hosted Vexor AI. Without a key, fallback responses must be labelled non-AI. |
| `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` | No | Broader global web search; public fallback coverage is limited. |
| `SOLANA_RPC_URL` | Recommended before production-scale reads | Dedicated Solana RPC; shared public RPC is rate-limited and not a production guarantee. |
| `ETHPLORER_API_KEY` | No | Higher-quota EVM wallet indexing; public fallback may be partial. |
| `GOPLUS_API_TOKEN` | No | Optional GoPlus EVM token-security access if public requests are rejected. |
| `BIRDEYE_API_KEY` | No | Optional market-data enrichment. |
| `JUPITER_API_KEY` | No for research-only launch | Higher Jupiter quotas; wallet/swap functions remain deferred. |
| `TRUSTED_PROXY_HOPS` | Verify before production | Configure only after confirming actual proxy headers; incorrect values can weaken IP-based rate limiting. |
| `RATE_LIMIT_PER_MIN` | No | General API rate limit (default is defined in application settings). |

## Notifications

Local notifications can be tested in the app. Remote push requires an owner-controlled Expo/EAS project, `EXPO_PUBLIC_EAS_PROJECT_ID`, valid FCM/APNs credentials and real-device delivery tests. Do not claim remote push is operational until those tests pass.

If a scheduled notification workflow is enabled in the future, verify its current implementation and documented schedule against the deployed commit first. The intended signal policy is rolling eligibility based on fresh evidence, up to two qualified signals per trial user per local day; never force weak signals or claim fixed delivery times without verifying the deployed scheduler.

## Billing — deferred

The codebase may contain a USDT TRC-20 invoice flow, but checkout and payment activation are not part of the current launch. Keep billing closed. Do not set `TRON_PAYMENT_ADDRESS` or `USDT_PLAN_PRICE` and do not accept customer funds until the owner has selected a provider, verified legal/payment eligibility, confirmed the official USDT TRC-20 contract and merchant destination, and completed end-to-end payment tests.

## Wallet and automated trading — deferred

Keep `AUTO_TRADING_ENABLED` unset/false. Do not provision a signing worker, Turnkey credentials, wallet allowlists or production transaction keys. Do not ask users for seed phrases or private keys. Public address research is read-only. Any future wallet or trading release requires a separate architecture/security review, explicit owner approval, transaction safeguards and live-chain testing.

## Production acceptance

- Confirm the exact Git commit deployed to Render.
- Verify `/health` and the real data endpoints.
- Test auth, database persistence, trial expiry and signal daily limits.
- Test each public provider and show LIVE/CACHED/PARTIAL/UNAVAILABLE truthfully.
- Add monitoring, backups and restore drills.
- Never treat environment-variable presence as proof of provider health.
