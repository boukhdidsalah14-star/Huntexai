# Environment variables (backend)

Never commit values. Set them in the Render dashboard.

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes (prod) | Postgres URL. SQLite default is for development only. |
| `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` | yes | JWT verification for all `/me/*`, `/market/*`, `/launch/*`, `/billing/*` routes. |
| `SOLANA_RPC_URL` | required before production transaction verification | Dedicated Solana RPC endpoint (buyer-owned provider such as Helius/QuickNode). If unset, the backend falls back to Solana shared public RPC for development/testing; it is rate-limited and not a production guarantee. |
| `JUPITER_API_KEY` | recommended | Jupiter swap API rate limits. |
| `BIRDEYE_API_KEY` | optional | Enables Birdeye as a trending provider. Without it Birdeye reports itself unavailable. |
| `HUNTX_SMART_WALLET_LABELS_JSON` | optional | JSON object mapping public Solana wallet addresses to source-backed labels for the Step 6 scanner. Leave unset until the label source and maintenance process are verified. |
| `X_BEARER_TOKEN` | optional | Official X API search. |
| `PAYMENT_WALLET_ADDRESS` | for billing | Merchant Solana wallet that receives payments. Billing returns 503 until set. |
| `PLAN_PRICE_USDC` | for billing | Price per period, e.g. `30`. No default is assumed. |
| `PLAN_DAYS` | no | Days of premium per payment (default 30). |
| `PAYMENT_MINT` | no | Token mint accepted (default mainnet USDC). |
| `RATE_LIMIT_PER_MIN`, `RATE_LIMIT_TRADING_PER_MIN` | no | Defaults 120 and 20. |

Owner setup still required: `EXPO_PUBLIC_EAS_PROJECT_ID` in the mobile build environment, an EAS project with FCM/APNs credentials for remote push delivery, and (if a hosted LLM is later selected) an approved AI provider credential. The app registers device Expo tokens to `/me/push/register`. The backend dispatches notifications for newly saved premium signals and verified wallet swap confirmations. Actual delivery requires EAS project ID and FCM/APNs credentials. Stop-loss/take-profit and P/L step alerts run when a scheduler calls `/internal/alerts/run` with `CRON_SECRET` (16+ characters).

## Payment flow (USDC on Solana, Solana Pay reference)
1. App calls `POST /billing/invoice` -> receives `reference`, `pay_to`, `amount`.
2. User pays from their wallet including `reference` as a read-only account key.
3. App calls `POST /billing/verify`. The server only grants premium after a *finalized* transaction that includes the reference and increases the merchant's balance of the configured mint by at least the invoice amount. A transaction signature can pay only one invoice; verifying twice does not extend premium twice.


## Integration readiness check

After deploying the backend, open `/integrations/status`. It reports whether each integration's environment variable is present without exposing any secret value. A configured flag means only that a value exists; it does not validate the credential or prove the provider is reachable.

Production currently needs owner-supplied credentials for live X search (`X_BEARER_TOKEN`) and OpenAI chat (`OPENAI_API_KEY`). For broader global search, configure either `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL`. A dedicated Solana RPC endpoint must be configured before production transaction verification; without it, the backend falls back to shared public RPC for development/testing only. The buyer should add their own provider URL as `SOLANA_RPC_URL`. Optional enrichments include `BIRDEYE_API_KEY` and `JUPITER_API_KEY`. Remote push also requires an EAS project and valid FCM/APNs credentials configured through Expo.

Never paste provider secrets into chat, source files, mobile app configuration, or Git commits. Set them in Render → `huntx-ai-api` → Environment. X API search availability depends on the access tier and quota granted by X.
