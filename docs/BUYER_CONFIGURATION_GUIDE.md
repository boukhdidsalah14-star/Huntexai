# HUNTX AI — Buyer Configuration Guide

This guide lists each external account the buyer must own, the environment
variables it supplies, where to get the key, which service uses it, how to test
it, and what the app does while it is missing.

Canonical money unit: all HUNTX money values are **USD in dollars** (for example
`200` means `$200.00`). Provider values in cents are converted once at the
provider boundary (`backend/app/money.py`, `mobile/currency.js`). Never multiply
or divide a stored USD value by 100.

## 1. Solana RPC provider
Account: Helius, QuickNode, Triton or any Solana mainnet RPC. Variable: `SOLANA_RPC_URL`. Used by wallet research, transaction verification and the Spider Wallet worker. Test: `curl -s "$SOLANA_RPC_URL" -H 'content-type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"getHealth"}'` returns `"ok"`. When missing, public fallback endpoints may serve read-only research; execution and verification fail with a clear error.

## 2. Jupiter (swap routes and execution)
Account: Jupiter API key (portal.jup.ag). Variables: `JUPITER_API_KEY`, optional `JUPITER_SWAP_V2`. Used by manual Phantom swaps and Spider Wallet automatic execution. Test: prepare one small BUY order and confirm the quote endpoint returns a route. When missing, quote/swap endpoints return `not configured`; no order is created.

## 3. Privy (Spider Wallet managed wallet)
Account: Privy app with a restricted Solana signing policy. Variables: `PRIVY_APP_ID`, `PRIVY_APP_SECRET`, `PRIVY_SOLANA_POLICY_ID`, `SOLANA_CAIP2`. Used by `POST /me/spider-wallet/create`, automation signing and SOL withdrawals. Test: create a wallet for a test account, verify the public address, then run one funded swap on a dedicated test wallet. When missing, wallet creation returns an explicit configuration error and automation stays DISARMED.

The policy must allow only Jupiter swap instructions and user-authorized SOL withdrawals. HUNTX never stores raw private keys or seed phrases.

## 4. Phantom (manual user-approved wallet)
Account: Phantom developer portal app and SDK key. Variable: `EXPO_PUBLIC_PHANTOM_SDK_KEY` (build secret). Used by the mobile app manual connect/sign flow. Test: connect on device, prepare a small order, approve in Phantom, confirm the backend records the on-chain trade. When missing, the connect button is disabled and shows `PHANTOM SETUP REQUIRED`. Phantom is separate from Spider Wallet. Manual trades always need Phantom approval.

## 5. Market data providers
No paid account is required for the public DEX Screener / GeckoTerminal discovery path. Used by RADAR scan, candles, signals and chart. Test: open RADAR and run SCAN; confirm `LIVE` status with real tokens. When missing or rate-limited, screens show `DATA PENDING`, `UNAVAILABLE` or `CACHED/DELAYED`; no fake tokens or candles are generated.

## 6. X API (in-app social research)
Account: X developer account with bearer token access. Variable: `X_BEARER_TOKEN`. Used by RADAR → X POSTS search and global search. Test: `GET /crawler/x-search?q=solana` returns posts instead of `not configured`. When missing, the endpoint returns an honest `not configured` status; the app stays in-app and does not redirect to twitter.com.

## 7. OpenAI (Spider AI assistant)
Account: OpenAI API key with a spending budget. Variables: `OPENAI_API_KEY`, `OPENAI_MODEL`. Used by `POST /me/assistant/chat` (JARVIS / ULTRON / ANALYST personas). Test: send one message from SPIDER AI and confirm a real provider reply. When missing, the assistant reports that the provider is not configured; no canned answers are presented as live.

## 8. Stripe (subscriptions)
Account: Stripe account, recurring product/price, webhook endpoint. Variables: `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_ID`, `HUNTX_BILLING_SUCCESS_URL`, `HUNTX_BILLING_CANCEL_URL`, `HUNTX_BILLING_RETURN_URL`. Used by checkout, signed webhook, billing portal and entitlements. Test in Stripe test mode: checkout, replay a webhook (must be idempotent), simulate a failed payment, cancel, and verify entitlement expiry. When missing, checkout returns `not configured`; the 10-day trial and research access still work, premium stays locked.

## 9. Expo push + APNs / FCM
Account: EAS project, Apple APNs key, Google FCM service account. Variables: `EXPO_PUBLIC_EAS_PROJECT_ID` (mobile), `EXPO_ACCESS_TOKEN` (worker). Used by device registration, trial/no-duplicate signal slots at 10:00 and 19:00 local time, trade and system alerts. Test on a physical device: grant permission, verify token registration in the database, trigger a notification. When missing, the app reports `LOCAL ALERTS ENABLED · REMOTE PUSH NEEDS THE BUYER'S EAS PROJECT ID`. Push delivery is not claimed.

## 10. Render (API + worker hosting) and Neon/Postgres
Account: Render account (paid API instance and worker recommended) + Postgres (Neon). Variables: `DATABASE_URL` plus all API/worker variables above. `backend/render.yaml` defines `huntx-ai-api` (web) and `huntx-spider-worker` (worker). Test: deploy, open `/health`, verify the worker heartbeat in the logs. When missing, the code runs locally with SQLite; no production deployment is claimed.

## 11. Background worker setup
Both workers default to off. Set `SPIDER_WORKER_ENABLED=true` and `PUSH_WORKER_ENABLED=true` only after credentials, funding, policy and tests are complete. `python -m app.spider_worker` is the worker entry point. It recovers pending orders after restart and refuses duplicate orders and duplicate daily signal slots. Automation stays DISARMED until the user explicitly enables it and the backend reports it enabled.

## 12. Database and migrations
`Base.metadata.create_all(engine)` creates the current schema. Back up any existing database before upgrading. No destructive migration is performed by this project.

## 13. Android / iOS builds
- Android test APK: `.github/workflows/android-apk.yml` forces `EXPO_PUBLIC_TEST_MODE=true` (no live wallet action).
- iOS: `.github/workflows/ios-simulator.yml` produces a simulator build only.
- Store signing, EAS credentials, Apple Developer and Google Play accounts are buyer-owned.

## 14. Dependency audit status (as of the completion commit)
- Backend: `pip-audit -r backend/requirements.txt` reports no known vulnerabilities with FastAPI 0.168.5, Starlette 1.11.2 and PyJWT 2.15.1.
- Mobile: `npm audit` still reports 26 findings (1 critical, 7 high, 18 moderate) with the safe `@xmldom/xmldom` override in `mobile/package.json`. An `image-size` 2.4.0 override was tried and removed because it breaks Metro asset bundling in the Android release build. The `image-size` finding is in Metro's nested 1.2.1 copy (JXL/HEIF/ICNS parsers not used for local app assets). The remaining findings are in the Expo SDK 52 build toolchain (the offered fix is a major upgrade to Expo 58) and in `@solana/web3.js` transitive packages with no non-major fix. Treat these as known residual risk. Plan an Expo SDK 58 migration and a Phantom / Solana SDK review, then re-run Android, iOS and `npm audit` before store release.

## What still needs external verification
Real mainnet trading, live Stripe payments, physical-device push delivery, TestFlight/Play Store release and an independent security audit are **not** verified by code or unit tests. Complete those with funded test accounts before enabling real money.

Mobile quick-buy eligibility and chart markers were verified by JS/JSX checks and backend unit tests only; they were **not** viewed on a device or emulator. Check them on Android and iOS before release.
