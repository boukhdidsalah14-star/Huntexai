# Environment variables (backend)

Never commit values. Set them in the Render dashboard.

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes (prod) | Postgres URL. SQLite default is for development only. |
| `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` | yes | JWT verification for all `/me/*`, `/market/*`, `/launch/*`, `/billing/*` routes. |
| `SOLANA_RPC_URL` | required before production transaction verification | Dedicated Solana RPC endpoint (buyer-owned provider such as Helius/QuickNode). If unset, the backend falls back to Solana shared public RPC for development/testing; it is rate-limited and not a production guarantee. |
| `JUPITER_API_KEY` | recommended | Jupiter swap API rate limits. |
| `BIRDEYE_API_KEY` | optional | Enables Birdeye as a trending provider. Without it Birdeye reports itself unavailable. |
| `GOPLUS_API_TOKEN` | optional | Bearer token for GoPlus token security if the public request is rejected. GoPlus documents a free 30-calls/minute tier; HUNTX caches results and caps requests locally. Used for read-only Ethereum and BNB Chain Rug Shield scans. |
| `HUNTX_SMART_WALLET_LABELS_JSON` | optional | JSON object mapping public Solana wallet addresses to source-backed labels for the Step 6 scanner. Leave unset until the label source and maintenance process are verified. |
| `X_BEARER_TOKEN` | optional | Official X API search; X now uses pay-per-use credits and requires authorised access. |
| `ETHPLORER_API_KEY` | optional | Higher-quota Ethplorer/Binplorer wallet indexing for Ethereum and BNB Chain. If unset, HUNTX uses the public `freekey` with strict shared limits and honest RPC-only fallback when the indexer is unavailable. |
| `OPENAI_API_KEY` | optional | Hosted AI assistant responses. ChatGPT subscriptions do not include API usage. |
| `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` | optional | Broader web-search providers. |
| `ZEROX_API_KEY` | required for EVM swap quotes | 0x Swap API access for Ethereum and BNB Smart Chain routes. |
| `ETHEREUM_RPC_URL`, `BSC_RPC_URL` | required for EVM transaction verification | Buyer-owned RPC endpoints with transaction tracing support. |
| `CRON_SECRET` | required for scheduled alerts/signals | Shared secret (minimum 16 characters) used by the GitHub Actions scheduler. |
| `TRON_PAYMENT_ADDRESS` | required to open billing | Explicit merchant TRON mainnet address. There is no hardcoded receiver; billing remains closed until the owner configures and verifies this address. |
| `USDT_PLAN_PRICE` | required to open billing | Price per subscription period in USDT, with two decimal places. No default is assumed. |
| `USDT_PLAN_DAYS` | no | Days of premium per verified USDT payment (default 30). |
| `TRON_API_URL` | no | HTTPS TronGrid-compatible API base (default `https://api.trongrid.io`). |
| `TRONGRID_API_KEY` | optional | TronGrid API key to improve request quota/reliability. |
| `PAYMENT_WALLET_ADDRESS`, `PLAN_PRICE_USDC`, `PLAN_DAYS`, `PAYMENT_MINT` | legacy USDC fallback | Retained for the older Solana Pay endpoints; the mobile subscription screen uses the USDT TRC-20 flow. |
| `RATE_LIMIT_PER_MIN`, `RATE_LIMIT_TRADING_PER_MIN` | no | Defaults 120 and 20. |
| `TRUSTED_PROXY_HOPS` | verify before production | Number of reverse proxies appending to `X-Forwarded-For`. Default 0 limits by socket peer, which behind a proxy makes all users share one limit. Confirm the value from real request headers on the host; too high a value lets clients forge their address. |

Owner setup still required: `EXPO_PUBLIC_EAS_PROJECT_ID` in the mobile build environment, an EAS project with FCM/APNs credentials, and `PHANTOM_SDK_KEY` as a GitHub Actions secret for Phantom wallet connection. The app registers device Expo tokens to `/me/push/register`. The backend dispatches notifications for newly saved premium signals, trial signals, and verified wallet swap confirmations. Actual remote delivery requires valid EAS/FCM/APNs configuration.
 
The scheduled GitHub Actions workflow calls `/internal/alerts/run` and `/internal/signals/run` every 15 minutes. To activate it, set the Render `CRON_SECRET`, add the same value as the GitHub Actions secret `CRON_SECRET`, and set the repository variable `ALERTS_SCHEDULER_ENABLED=true`. The workflow runs from the default branch. Trial signal notifications use each trial user's saved IANA timezone and the 10:00 / 19:00 local-time windows. Premium background signal checks use the 1-hour timeframe. Stop-loss/take-profit and P/L step alerts remain notifications only; they do not place orders.

## Payment flow (USDT on TRON, TRC-20)
1. The app calls `GET /billing/tron/plan`. Billing remains closed unless both `TRON_PAYMENT_ADDRESS` and `USDT_PLAN_PRICE` are explicitly configured.
2. The app calls `POST /billing/tron/invoice`. The backend creates a unique exact USDT amount and a 24-hour invoice for the configured merchant address.
3. The user sends exactly that amount using the official USDT TRC-20 contract on TRON mainnet only, then submits the transaction hash to `POST /billing/tron/submit`.
4. The backend checks the solidified TRON receipt, successful execution, official USDT contract, recipient, exact amount and invoice time window before activating premium. One transaction cannot pay two invoices.
5. The mobile app does not set payment wallet or plan price. Do not open billing until the owner has supplied and verified the merchant address and price.

The older Solana Pay endpoints (`/billing/plan`, `/billing/invoice`, `/billing/verify`) remain for compatibility, but the mobile subscription screen uses USDT TRC-20.


## Integration readiness check

After deploying the backend, open `/integrations/status`. It reports whether each integration's environment variable is present without exposing any secret value. A configured flag means only that a value exists; it does not validate the credential or prove the provider is reachable.

Production currently needs owner-supplied credentials for live X search (`X_BEARER_TOKEN`) and OpenAI chat (`OPENAI_API_KEY`). For broader global search, configure either `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL`. A dedicated Solana RPC endpoint must be configured before production transaction verification; without it, the backend falls back to shared public RPC for development/testing only. The buyer should add their own provider URL as `SOLANA_RPC_URL`. Optional enrichments include `BIRDEYE_API_KEY` and `JUPITER_API_KEY`. Remote push also requires an EAS project and valid FCM/APNs credentials configured through Expo.

Never paste provider secrets into chat, source files, mobile app configuration, or Git commits. Set them in Render → `huntx-ai-api` → Environment. X API search availability depends on the access tier and quota granted by X.

## Additional optional variables

| Variable | Purpose |
|---|---|
| `HUNTX_OWNER_USER_IDS` | Comma-separated account IDs given premium access without a subscription. Review it at handover and remove the seller's ID. |
| `PAYMENT_WEBHOOK_SECRET` | Authenticates the billing webhook. Leave unset if no webhook sender is used. |
| `OPENAI_MODEL`, `OPENAI_MODEL_<PERSONA>`, `OPENAI_REASONING_EFFORT` | Choose the assistant model. Check the provider offers the default before launch. |
| `ASSISTANT_TRIAL_DAILY_LIMIT` | Daily assistant messages for trial users (default 20). |
| `MAX_REQUEST_BODY_BYTES`, `MAX_TRADING_BODY_BYTES` | Request size limits (defaults 1 MiB and 64 KiB). |

## Auto trading (leave unset until approved)

The code includes a separate Solana execution worker (`python -m app.auto_worker`), but the current Render Blueprint intentionally provisions only the API web service. A buyer/operator must separately provision and monitor an always-on worker process before the API heartbeat can report unattended execution as available. The worker requires a buyer-owned Turnkey sub-organization and restrictive signing policies for each assigned wallet. Do not enable the operator switch until the worker, policies, revocation, emergency-stop behavior, logs and recovery process have been independently reviewed and explicitly approved. Simulated-provider CI tests are not evidence of a live-money transaction.

| Variable | Purpose |
|---|---|
| `AUTO_TRADING_ENABLED` | Operator switch. `true` to allow. |
| `AUTO_TRADING_WALLETS` | `userId=organizationId=solanaAddress` entries. The only source of wallet ownership. |
| `TURNKEY_API_PUBLIC_KEY`, `TURNKEY_API_PRIVATE_KEY` | Delegated API user's P-256 key. |
| `AUTO_WORKER_INTERVAL_SEC` | Worker cycle, default 30, minimum 10. |

Automatic-buy risk thresholds (optional, on the worker):

| Variable | Default | Meaning |
| --- | --- | --- |
| `AUTO_MIN_TOKEN_AGE_MINUTES` | 60 | Minimum age of the pool. |
| `AUTO_MIN_LIQUIDITY_USD` | 10000 | Floor applied on top of the user's minimum. |
| `AUTO_MAX_ROUND_TRIP_LOSS_PCT` | 8 | Maximum quoted loss from buying then selling. |
