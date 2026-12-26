# HUNTX AI — Buyer Technical Handover

**Purpose:** explain the current engineering candidate, what code has been implemented, what still requires provider setup and live acceptance, and what is included in a software-asset acquisition. This is not a certification of production readiness.

## Product and architecture

HUNTX AI is a memecoin research and trading app with Solana manual/automated trading and buyer-wallet-authorized Ethereum and BNB Chain trading:
- Mobile: Expo / React Native in `mobile/`.
- API: FastAPI in `backend/app/`.
- EVM execution (Ethereum / BNB Chain): `backend/app/evm.py` and the API-served buyer-wallet page `backend/app/evm_trade.html` (`/evm-trade.html`).
- Market research and signals: `backend/app/crawler.py`.
- Original crawler source of truth: `web/spider-crawler.html`.
- Embedded mobile crawler: `mobile/crawlerHtml.js`.
- Background executor and push scheduler: `backend/app/spider_worker.py`.
- Render API and worker blueprint: `backend/render.yaml`.

Preserve the original spider crawler. Do not replace it with a new visualization during future UI work.

## Implemented product code

### Research, trial and signals
- Market/token discovery, public wallet overview, chart and signal endpoints.
- Ten-day research trial foundations.
- Trial signal delivery slots at 10:00 and 19:00 local time.
- Configurable risk policy: maximum USD per trade, maximum open positions, daily loss limit and daily profit target.
- Signal and trade history paths.

### Phantom manual trading
- Phantom connection UI and Jupiter order preparation.
- User-approved signed transaction submission.
- Backend on-chain verification of signature, wallet signer, token balance delta and SOL balance delta before recording a confirmed trade.
- This code path has not yet been proven with a controlled funded wallet in the target production deployment. The distributed Android test APK disables real-money execution.

### Ethereum and BNB Chain buyer-wallet trading
- `GET /trading/evm/status` reports per-chain configuration. `POST /me/trading/evm/handoff` and `POST /trading/evm/handoff/exchange` create a short-lived, single-use session for the wallet page.
- `POST /me/trading/evm/order` validates premium access, the user's risk limits (pending EVM BUY orders count toward the open-position limit), a server-side slippage cap and on-chain token decimals/balance, then requests a live 0x AllowanceHolder Swap API v2 quote. It returns an unsigned swap transaction and the 1% fee preview before any wallet approval. SELL orders first require the buyer wallet to approve exactly the token amount sold, then request a fresh quote.
- The buyer's own EVM wallet (injected EIP-1193 provider, for example MetaMask opened through the mobile app's deep link) signs and broadcasts every transaction and the separate 1% fee transfer. HUNTX never receives or stores a private key or seed phrase.
- `POST /me/trading/evm/confirm` verifies the confirmed receipt status, sender wallet (`tx.from` must equal the connected buyer wallet), target, calldata, value, chain, slippage-protected minimum token output and token `Transfer` logs before recording a trade. Reverted, tampered or wrong-sender transactions are rejected and never charged.
- Confirmed fee basis: BUY = actual native value spent excluding gas; SELL = actual native proceeds from the wallet's block balance change plus the confirmed gas cost (gas excluded). A configured ERC-20/BEP-20 fee currency converts the confirmed native value with a live 0x quote, then takes 1%. The pending EVM fee returns a separate unsigned native/token transfer; `POST /me/fees/evm/collect` verifies the fee transaction to the owner fee wallet and marks it `COLLECTED`.
- Unit tests are in `backend/tests/test_evm.py`. Live mainnet EVM execution and fee collection with a funded wallet have not been verified in this workspace and remain a buyer acceptance test.

### Spider Wallet autonomous trading
- Separate per-user Privy-managed Solana wallet provisioning; wallet identifiers and public addresses are stored, not raw private keys.
- A separate Render background worker polls real OHLCV-based signals, checks configured risk limits, obtains Jupiter swap routes, requests managed signing, waits for on-chain confirmation and records verified executions.
- Duplicate signal protection, order state tracking, token-balance accounting, 5% signal-to-route price-deviation rejection, daily loss/profit and open-position checks.
- Explicit user opt-in, automation pause, premium-entitlement expiry pause and user-confirmed SOL withdrawal to an external Solana address.
- The wallet is managed by the configured signing provider, not a Phantom self-custody wallet. The buyer must create a restrictive Solana signing policy that allows only the required swap instructions and user-authorized withdrawal behavior.
- SPL token withdrawals are not implemented; the current withdrawal endpoint transfers SOL only.

### Platform trading fees (mandatory)
- 1% platform fee (100 bps) on every confirmed BUY and SELL, calculated from actual confirmed execution values, rounded down to the fee currency unit, never charged on failed/reverted/cancelled transactions and never charged twice.
- Solana manual Phantom trades: fee preview disclosed before Phantom approval; after the swap is confirmed, the actual fee is fixed from confirmed on-chain values and collected through a separate Phantom-signed SOL transfer that the backend broadcasts, confirms and verifies on-chain (fee wallet balance increase) before recording `COLLECTED`.
- Solana Spider Wallet automated trades: the worker calculates the fee from confirmed trade values, sends the SOL transfer through the Privy-managed wallet and records it `COLLECTED` only after on-chain verification. Pending Spider fees are retried in reconciliation.
- Ethereum and BNB Chain: buyer-wallet-authorized trade execution is implemented (`POST /me/trading/evm/order`, `POST /me/trading/evm/confirm`, `POST /me/fees/evm/collect`) with the API-served trade page `/evm-trade.html`. The server prepares an unsigned 0x AllowanceHolder quote; the buyer's wallet signs and broadcasts it; the backend verifies the confirmed receipt, sender, target, calldata, value and token `Transfer` logs, records the trade, calculates the 1% fee from confirmed values (native ETH/BNB, or converted with a live quote for a configured token fee currency) and verifies the separate fee transfer before marking it `COLLECTED`. Missing configuration reports `NOT_CONFIGURED`. Live mainnet EVM trading is still a buyer acceptance test.
- `platform_fees` table stores fee transaction ID, trade transaction ID, chain, trade ID, side, source, executed USD value, fee amount, fee USD, currency, token contract, receiving wallet, status, verification flag and timestamps, with unique constraints preventing duplicate charges.
- Reporting: `GET /fees/status`, `GET /me/fees` and `GET /admin/fees` (admin access requires `ADMIN_USER_IDS` or `ADMIN_EMAILS`). Mobile AUTO and ACCOUNT screens disclose fees and show fee history/totals.
- Receiving wallets are owner-supplied public addresses (`SOLANA_FEE_WALLET_ADDRESS`, `ETH_FEE_WALLET_ADDRESS`, `BSC_FEE_WALLET_ADDRESS`). Missing or invalid configuration reports `NOT_CONFIGURED`; when Solana fee configuration is missing, new Solana orders and Spider Wallet automation are blocked. No address is invented or borrowed from another chain.
- Backend tests cover all three chains, BUY and SELL, rounding, failed transactions, duplicate prevention, confirmed on-chain collection and reporting (`backend/tests/test_fees.py`). Live mainnet fee collection with the owner's funded wallets has not been verified here and must be accepted by the buyer.

### Billing and subscriptions
- Stripe hosted Checkout session creation.
- Stripe webhook signature and timestamp verification, event idempotency, subscription state tracking, paid-entitlement synchronization and payment-failure handling.
- Stripe customer billing portal for subscription management/cancellation.
- The merchant account, price ID, webhook endpoint/secret, return URLs, customer portal configuration and end-to-end payment tests remain buyer/operator setup.

### Remote notifications
- Expo push-token registration and per-device IANA time zone storage.
- Background delivery logic for the two trial signal slots, premium market signals, confirmed Spider Wallet trades, system alerts and estimated position P/L.
- Push worker shares the background worker process and remains disabled until `PUSH_WORKER_ENABLED=true`.
- Buyer must create/configure an EAS project, APNs/FCM credentials and Expo access token as needed, then test physical devices.

### X search
- In-app X search route is present and reads `X_BEARER_TOKEN` from the backend environment.
- Buyer must obtain authorized X API access and configure the bearer token in Render. Without it, the endpoint intentionally returns an integration-not-configured response.

### HUNTX AI assistant
- Separate mobile assistant page with Jarvis, Ultron and Analyst personas.
- Orb/face display modes.
- Premium backend chat endpoint using the OpenAI Responses API, server-side API key, 60-message daily limit and no persistent provider-side response storage.
- Device speech output through Expo Speech. Voice input in this candidate uses the phone's keyboard dictation; native in-app speech recognition is not included.
- Buyer must configure the OpenAI API key/model and usage budget.

## Build and test status

- Android test APK pipeline has previously completed successfully. The current candidate adds native speech output and additional screens, so use the latest Actions run for acceptance; older APKs do not contain these changes.
- iOS Simulator workflow has previously completed successfully; the latest candidate must be rechecked.
- Backend checks have passed for earlier feature commits, including wallet, push and billing code. The latest commit must be checked again.
- The previous mobile dependency audit reported 28 vulnerabilities (1 critical, 8 high, 19 moderate). Inspect the newest audit result and resolve production-relevant findings.
- No physical-device acceptance, production store signing, independent security audit or funded-wallet mainnet test is claimed.

## Required buyer configuration

The following environment variables are declared in the Render Blueprint as buyer-supplied secrets or settings:

### Stripe (API service)
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_PRICE_ID`
- `HUNTX_BILLING_SUCCESS_URL`
- `HUNTX_BILLING_CANCEL_URL`
- `HUNTX_BILLING_RETURN_URL`

Configure Stripe to send the required checkout, customer subscription, invoice paid and invoice payment failed events to `/webhooks/stripe`. Enable/configure the customer billing portal.

### Platform fee wallets and reporting (API and worker)
- `SOLANA_FEE_WALLET_ADDRESS` (required for Solana fee collection; public address)
- `ETH_FEE_WALLET_ADDRESS`, `ETH_RPC_URL`, optional `ETH_FEE_TOKEN_ADDRESS`, `ETH_FEE_CURRENCY`, `ETH_FEE_DECIMALS`
- `BSC_FEE_WALLET_ADDRESS`, `BSC_RPC_URL`, optional `BSC_FEE_TOKEN_ADDRESS`, `BSC_FEE_CURRENCY`, `BSC_FEE_DECIMALS`
- `ZEROX_API_KEY` (required for Ethereum / BNB Chain trade execution), optional `ZEROX_API_URL` (default `https://api.0x.org`), `EVM_MAX_SLIPPAGE_BPS` (default `100`), `EVM_CONFIRMATIONS` (default `1`)
- Optional Solana SPL fee token: `SOLANA_FEE_TOKEN_MINT`, `SOLANA_FEE_CURRENCY`, `SOLANA_FEE_DECIMALS`
- `ADMIN_USER_IDS` or `ADMIN_EMAILS` for `/admin/fees` reporting

Use the actual receiving addresses supplied by the project owner. Never commit wallet private keys or secrets; receiving addresses are public configuration values. Missing or invalid configuration reports `NOT_CONFIGURED` and no fee is claimed as collected.

### Privy / Jupiter / Solana (API and worker)
- `PRIVY_APP_ID`
- `PRIVY_APP_SECRET`
- `PRIVY_SOLANA_POLICY_ID`
- `JUPITER_API_KEY`
- `SOLANA_RPC_URL`

Create a restrictive Solana signing policy before provisioning wallets. Test allowed Jupiter swaps, SOL withdrawals, forbidden programs, unauthorized recipients, spend caps, and emergency pause. Do not place user main Phantom keys or seed phrases in HUNTX.

### Background worker
- `SPIDER_WORKER_ENABLED` (default false)
- `PUSH_WORKER_ENABLED` (default false)
- `SPIDER_POLL_SECONDS`
- `SPIDER_MIN_LIQUIDITY_USD`
- `SPIDER_MIN_VOLUME_24H`
- `PUSH_SIGNAL_TIMEFRAME`
- `EXPO_ACCESS_TOKEN` (when required by the Expo push project)

Deploy exactly one worker instance for the current database-polling design. Keep both switches false until wallet policy and push credentials are configured and tested. The worker is a separate Render Blueprint resource; it is not running merely because the API service is deployed. The Blueprint file is at `backend/render.yaml` (select that custom path when creating/syncing the Blueprint). It defines one `0.5c-512mb` background-worker instance; this is a paid always-on compute plan, and the buyer should budget the recurring Render charge. The API service's free prototype plan should also be upgraded before commercial production.

### AI assistant
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default in Blueprint: `gpt-6-luna`)

Set provider budget alerts and review the per-user daily message limit.

### Mobile builds
- `EXPO_PUBLIC_EAS_PROJECT_ID` as a GitHub Actions repository variable for remote push registration.
- `EXPO_PUBLIC_PHANTOM_SDK_KEY`, `HUNTX_API_BASE`, and `HUNTX_AUTH_URL` as the corresponding build secrets/variables.
- Store signing credentials belong to the buyer's Google Play / Apple Developer / EAS accounts.

Never commit secrets or paste them into chat.

## Production acceptance checklist

1. Run current backend tests and both mobile build workflows on the final commit.
2. Complete dependency audit remediation and repeat the audit.
3. Verify migrations on a clean database and an upgraded database snapshot.
4. Test Stripe checkout, signature verification, duplicate webhooks, renewal, payment failure, cancellation and entitlement expiry.
5. Test Phantom manual BUY and SELL with a controlled wallet and confirm all recorded transactions on-chain, including the separate 1% platform fee transfer, on-chain fee verification, fee history/totals and `COLLECTED` status.
6. Test Ethereum and BNB Chain BUY and SELL in a funded MetaMask/EVM wallet from the trade page (including SELL allowance approval): fee disclosure before wallet approval, confirmed receipt/sender/calldata/Transfer-log verification, separate 1% fee transfer verification, idempotency, missing-configuration `NOT_CONFIGURED` and rejection of reverted or underpaid transactions.
7. Test Spider Wallet provisioning, balance display, policy enforcement, buy/sell, 1% platform fee collection, duplicate prevention, risk stops, pause, subscription expiry and SOL withdrawal on a dedicated funded test wallet. Confirm missing/invalid fee configuration reports `NOT_CONFIGURED` and blocks new Solana orders/automation.
8. Test token price deviation checks, failed and delayed RPC confirmation, worker restart and recovery from submitted-but-unconfirmed transactions.
9. Test remote push on physical Android and iOS devices, including time-zone boundaries, trial 10:00/19:00 schedule, signal alerts, trade alerts, system alerts and estimated P/L.
10. Test assistant persona switching, message limits, provider failure, voice output and device accessibility.
11. Complete privacy, security, legal, app-store and physical-device QA before enabling production real-money features.

## Transfer scope

The software-asset transfer may include repository history, source code, build workflows, deployment templates without secrets, tests, APK/simulator artifacts and these handover documents. Domains, hosting, databases, API provider accounts, app-store accounts, payment accounts, customer data and credentials are excluded unless individually listed in the signed asset purchase agreement.

Before sale, verify ownership and transfer rights for all code, designs, logos, fonts, images and third-party assets. The repository has no declared open-source license; a buyer should receive a properly prepared bill of sale/IP assignment and third-party license inventory.

## Honest sale representation

Describe HUNTX AI as a developed software product candidate with research, wallet, signal, billing, managed-wallet automation, notification and AI-assistant code implemented, plus a working build pipeline. Clearly state that provider credentials, policies, production worker deployment, funded-wallet tests, payment tests, physical-device QA, dependency remediation and independent security review remain outstanding. Do not claim revenue, profitable signals, production certification, store approval or verified live trading until those facts are independently evidenced.
