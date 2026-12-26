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
- Mobile: `npm audit` reports 28 findings (1 critical, 8 high, 19 moderate). Two overrides were tried and reverted because they break the native builds: `image-size` 2.4.0 breaks Metro asset bundling in the Android release build, and `@xmldom/xmldom` 0.9 breaks `@expo/plist` during iOS prebuild. Only the existing `@babel/helpers` override remains. The findings are in the Expo SDK 52 build toolchain and Metro's nested `image-size` 1.2.1 (JXL/HEIF/ICNS parsers not used for local app assets, fix needs the major Expo 58 upgrade), and in `@solana/web3.js` transitive packages with no non-major fix. Treat these as known residual risk. Plan an Expo SDK 58 migration and a Phantom / Solana SDK review, then re-run Android, iOS and `npm audit` before store release.

## 15. Platform trading fees (mandatory — 1% on every confirmed BUY and SELL)

HUNTX collects a 1% platform fee (100 bps) on every confirmed BUY and SELL. Fees are calculated from the actual confirmed on-chain execution value, never from requested quote amounts. Failed, reverted or cancelled transactions are never charged. Each trade is charged at most once. Network gas and router fees are separate from the HUNTX fee.

### Receiving-wallet and currency variables (owner-supplied)
Use the real public receiving addresses supplied by the project owner. Do not invent, substitute or reuse an address from another chain.

| Chain | Required variable(s) | Default currency | Optional token configuration |
|---|---|---|---|
| Solana | `SOLANA_FEE_WALLET_ADDRESS` | SOL (native) | `SOLANA_FEE_TOKEN_MINT`, `SOLANA_FEE_CURRENCY`, `SOLANA_FEE_DECIMALS` |
| Ethereum | `ETH_FEE_WALLET_ADDRESS`, `ETH_RPC_URL` | ETH (native) | `ETH_FEE_TOKEN_ADDRESS`, `ETH_FEE_CURRENCY`, `ETH_FEE_DECIMALS` |
| BNB Chain (BSC) | `BSC_FEE_WALLET_ADDRESS`, `BSC_RPC_URL` | BNB (native) | `BSC_FEE_TOKEN_ADDRESS`, `BSC_FEE_CURRENCY`, `BSC_FEE_DECIMALS` |

Admin fee reporting: `ADMIN_USER_IDS` (comma-separated user IDs) or `ADMIN_EMAILS` (comma-separated emails).

Ethereum / BNB Chain trade execution: `ZEROX_API_KEY` (required for live EVM order preparation), optional `ZEROX_API_URL` (default `https://api.0x.org`), `EVM_MAX_SLIPPAGE_BPS` (default `100`), `EVM_CONFIRMATIONS` (default `1`). The wallet trade page is served by the API at `/evm-trade.html`. Mobile uses `EXPO_PUBLIC_EVM_TRADE_URL` only if you want to override that default API URL.

Receiving addresses are public configuration values. Never commit private keys or wallet secrets. The configured RPC URLs are used only to verify fee transfers.

### What happens when configuration is missing
- A chain reports `NOT_CONFIGURED` on `GET /fees/status` when its fee wallet address (or, for EVM, its RPC URL; or, when a token is configured, its currency/decimals) is missing or invalid.
- No fee is claimed as collected for that chain. Mobile shows `NOT_CONFIGURED`.
- When Solana fee configuration is missing, new manual Solana orders, Spider Wallet automation activation and Spider Wallet executions are blocked until the owner configures `SOLANA_FEE_WALLET_ADDRESS`.

### How fees are calculated and collected
- Rule: BUY fee = 1% of the actual confirmed buy amount; SELL fee = 1% of the actual confirmed sell proceeds; rounded down to the fee currency's smallest unit. USD reporting uses the confirmed fee amount multiplied by the stored SOL/USD reference, rounded for display.
- Solana manual Phantom trades: `POST /me/trading/order` returns a `platform_fee` preview (1%, fee amount, USD value, receiving wallet) shown in the app before Phantom approval. After the confirmed swap, the backend computes the fee from actual confirmed values (excluding network gas), stores a `PENDING` fee and returns an unsigned SOL fee-transfer transaction. The user signs it in Phantom; `POST /me/trading/fees/collect` broadcasts it, waits for confirmation, verifies the fee-wallet balance increase on-chain and marks it `COLLECTED`.
- Solana Spider Wallet trades: after trade confirmation the worker computes the 1% fee from confirmed values, signs and sends a SOL transfer through the Privy-managed wallet to the fee wallet, verifies it on-chain and records it `COLLECTED`. Pending fees are retried during worker reconciliation.
- Ethereum / BNB Chain buyer-wallet trades: `POST /me/trading/evm/order` returns a `platform_fee` preview (1%, fee amount, USD value, receiving wallet) and an unsigned 0x AllowanceHolder swap transaction after premium, risk and slippage checks. The buyer's own EVM wallet (MetaMask or another injected EIP-1193 wallet) signs and broadcasts it. After the swap is confirmed, `POST /me/trading/evm/confirm` verifies the receipt, sender wallet, target, calldata, value and token `Transfer` logs, records the trade, calculates the 1% fee from confirmed values (native ETH/BNB spent or proceeds excluding gas; token fee configuration converts confirmed value with a live 0x quote), stores a `PENDING` fee and returns a separate unsigned fee transfer. The buyer wallet sends that transfer, and `POST /me/fees/evm/collect` verifies it to the configured fee wallet (native transfer or ERC-20/BEP-20 `Transfer` logs) before marking it `COLLECTED`. The legacy verified-hook path still works if a fee row does not exist yet.
- Reporting: the `platform_fees` table stores fee transaction ID, trade transaction ID, chain, trade ID, side, source, executed USD value, fee amount, fee USD, currency, token contract, receiving wallet, status, verification flag and timestamps. `GET /me/fees` gives the signed-in user's fee history and total collected fees; `GET /admin/fees` gives all-user totals for configured admins. Only `COLLECTED` rows are included in totals; `PENDING` rows are reported separately.

### Acceptance tests before enabling real money
- Verify `GET /fees/status` shows `CONFIGURED` with the owner's exact addresses for the chains you enable.
- Run one small manual Phantom BUY and one SELL on mainnet with a controlled wallet. Confirm the trade is recorded, the separate 1% fee transaction is verified to the fee wallet, and the fee appears as `COLLECTED` with the right transaction ID, trade ID, chain, amount, currency, timestamp and receiving wallet.
- Run one Spider Wallet automated BUY and SELL on mainnet. Confirm the worker collects and records the 1% fee from confirmed trade values.
- Test a failed or cancelled trade and confirm no fee is recorded or collected.
- Test retry/idempotency and confirm no trade or fee transaction is recorded twice.
- Test missing/invalid fee configuration and confirm `NOT_CONFIGURED` is shown and no fee is claimed.
- Ethereum / BNB Chain: open AUTO → ETHEREUM / BNB CHAIN · BUYER WALLET with `ZEROX_API_KEY`, RPC URLs and owner fee wallets configured. Confirm `GET /trading/evm/status` shows `CONFIGURED` for the chain. Run one small BUY and one SELL on mainnet with a funded MetaMask wallet: approve the SELL allowance if asked, confirm the 1% fee is shown before wallet approval, confirm the trade is recorded only after receipt/Transfer-log verification, and confirm the separate 1% fee transfer is verified on-chain and appears as `COLLECTED`. Also test a rejected wallet signature, a reverted transaction and an underpaid fee transfer (no trade/fee claimed).

## 16. Ethereum and BNB Chain buyer-wallet trading (0x + EIP-1193 wallet)

HUNTX prepares unsigned Ethereum and BNB Chain swaps from the 0x AllowanceHolder Swap API v2, then the buyer's own EVM wallet signs and broadcasts every transaction. HUNTX never asks for or stores a private key or seed phrase. The server-side flow is implemented in `backend/app/evm.py` and the API endpoints `GET /trading/evm/status`, `POST /me/trading/evm/handoff`, `POST /trading/evm/handoff/exchange`, `POST /me/trading/evm/order`, `POST /me/trading/evm/cancel` and `POST /me/trading/evm/confirm`. The self-contained wallet trade page is served by the API at `/evm-trade.html` (mobile can override it with `EXPO_PUBLIC_EVM_TRADE_URL`).

Setup:
1. Create a 0x API account at `https://dashboard.0x.org/` and put its key in `ZEROX_API_KEY`. The default `https://api.0x.org` supports Ethereum and BNB Chain. Without the key, EVM order preparation returns `NOT_CONFIGURED`.
2. Set `ETH_RPC_URL` and `BSC_RPC_URL` to reliable mainnet RPC endpoints (the same endpoints are used for token checks, transaction verification and fee verification).
3. Set the owner-supplied public fee wallets `ETH_FEE_WALLET_ADDRESS` and `BSC_FEE_WALLET_ADDRESS`; optionally add an ERC-20/BEP-20 fee token per chain. Never put private keys in the environment.
4. Optional controls: `EVM_MAX_SLIPPAGE_BPS` (default 100 = 1%; orders cannot ask for more) and `EVM_CONFIRMATIONS` (default 1).
5. In the mobile app, open AUTO → ETHEREUM / BNB CHAIN · BUYER WALLET, enter the token contract and amount, and tap OPEN BUY / OPEN SELL. The app creates a single-use handoff code (5 minutes) and opens the trade page in MetaMask's in-app browser via a deep link. Other EVM wallet browsers can use the SHARE SINGLE-USE TRADE LINK option. A two-step approval is required for a SELL: first the wallet approves exactly the token amount sold, then a fresh quote prepares the swap.
6. On the trade page, connect the wallet, prepare the order, review the 1% fee disclosure, approve the swap in the wallet, wait for backend confirmation, then approve the separate 1% fee transfer. The trade and fee appear in HUNTX ACCOUNT only after on-chain verification.

Tests required before real money: one funded BUY and one funded SELL on Ethereum and on BNB Chain, rejected-signature test, reverted-transaction test, underpaid-fee test and missing-configuration test. Live mainnet EVM trading has not been tested in this workspace; code and unit tests alone do not prove live execution.

## What still needs external verification
Real mainnet trading, live Stripe payments, physical-device push delivery, TestFlight/Play Store release and an independent security audit are **not** verified by code or unit tests. Complete those with funded test accounts before enabling real money.

Mobile quick-buy eligibility and chart markers were verified by JS/JSX checks and backend unit tests only; they were **not** viewed on a device or emulator. Check them on Android and iOS before release.
