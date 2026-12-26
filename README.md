# HUNTX AI

HUNTX AI is a Solana-focused memecoin research and trading application built with Expo / React Native and a FastAPI backend. This repository contains the mobile app, API, original spider crawler, background worker, build workflows and buyer handover.

## Product
- Separate research screens with the original spider-crawler preserved at `web/spider-crawler.html`; `mobile/crawlerHtml.js` is the bundled copy.
- Market discovery, token search, in-app X search surface, charts, public wallet research and signal history.
- Ten-day research trial and two scheduled high-priority signal slots at 10:00 and 19:00 in the user's local time zone.
- Phantom user-approved manual Jupiter swap flow.
- Buyer-wallet-authorized Ethereum and BNB Chain (BSC) buying and selling through a live 0x AllowanceHolder quote, signed and broadcast only in the buyer's own EVM wallet, with server-side risk/slippage checks, on-chain verification and 1% fee collection.
- Separate managed Spider Wallet code for optional autonomous Solana trading, with configurable risk limits, explicit opt-in, pause control and SOL withdrawal.
- Hosted Stripe subscription checkout and customer billing portal.
- Remote Expo push notifications for signals, trial slots, confirmed Spider Wallet trades, system alerts and estimated position P/L.
- Separate HUNTX AI assistant screen with Jarvis / Ultron / Analyst personas, orb / face modes and spoken replies.

## Engineering candidate
- Active engineering branch: `feature/customer-ready-platform-2026-12-25`
- Release baseline: `release/android-test-2026-12-25`
- Keep this candidate separate until review and explicit release approval.
- Android test APK workflow, iOS Simulator workflow and backend checks are run through GitHub Actions.
- The current Android test workflow forces `EXPO_PUBLIC_TEST_MODE=true`; it is not a production trading build.
- The iOS result is a simulator build, not App Store / TestFlight distribution.

## Implemented integration code vs live production status
The code now contains the following provider integrations and workflows, but they are not live until buyer/operator credentials, accounts, policy setup and deployment are supplied and tested:

| Feature | Code in repository | Still required before production |
|---|---|---|
| Billing | Stripe Checkout, signed webhook verification, subscription records, billing portal and entitlement sync | Stripe account, product/price, webhook secret, return URLs, tax/refund setup and end-to-end payment test |
| Spider Wallet | Privy-managed Solana wallet provisioning, Jupiter execution worker, server risk checks, on-chain confirmation, emergency pause and SOL withdrawal | Privy app credentials, restrictive Solana policy, Jupiter/RPC credentials, always-on Render worker, funded test wallet, security review and live transaction tests |
| Phantom | User-approved Jupiter swap preparation, Phantom signing and on-chain trade verification | Phantom SDK key, production RPC/provider config and a controlled funded-wallet end-to-end test |
| EVM trading (Ethereum / BNB Chain) | 0x AllowanceHolder Swap API v2 quote preparation, server-side risk/slippage checks, buyer-wallet EIP-1193 signing page, confirmed receipt/sender/calldata/value/Transfer-log verification, 1% fee transfer verification | 0x API key, Ethereum and BSC RPC URLs, owner fee wallets, funded EVM test wallet, MetaMask/wallet-browser mainnet acceptance test |
| Notifications | Expo token registration, timezone storage, trial/premium signal, trade, system and estimated P/L push logic | EAS project, FCM/APNs setup, Expo credentials and running push worker/device acceptance test |
| AI assistant | Premium Responses API chat, persona selection, daily usage limit and device speech output | OpenAI API key/model configuration, cost controls and device voice QA; voice input uses OS keyboard dictation in this candidate |
| X search | In-app X search endpoint and UI surface | Buyer-owned authorized X API bearer token and provider acceptance |
| Mobile releases | Android test APK and iOS simulator pipelines | Production signing credentials, EAS / store accounts, privacy disclosures and physical-device QA |

The background worker is defined in `backend/render.yaml` as a separate Render worker. Both `SPIDER_WORKER_ENABLED` and `PUSH_WORKER_ENABLED` default to false. Do not turn them on until the provider policies and operational checks are complete.

## Safety and accuracy
- No fixed hidden trade cap: users set their own max trade, max open positions, daily loss and daily profit limits.
- Spider Wallet is separate from Phantom. HUNTX does not collect the user's Phantom seed phrase or store raw wallet private keys.
- Spider Wallet is a managed wallet; its provider policy must restrict allowed programs and transfers. Users should fund it only with amounts they can afford to lose.
- A submitted transaction is not a confirmed trade. The app records execution only after on-chain confirmation and balance-effect checks.
- The withdrawal flow currently supports SOL withdrawals; SPL token withdrawal is not implemented.
- Signal setups are research indicators, not forecasts or guaranteed profitable advice.
- Never fabricate market, social, signal, wallet, subscription or trade data. Surface unavailable or stale provider states clearly.

## Verification still required
- Current code and tests must pass the latest Android, iOS and backend workflows on the PR #16 head commit.
- Backend dependency audit: `pip-audit -r backend/requirements.txt` reports 0 known vulnerabilities after upgrading FastAPI to 0.168.5 and PyJWT to 2.15.1.
- Mobile dependency audit: 28 findings (1 critical, 8 high, 19 moderate). Two overrides were tried and reverted because they break the native builds: `image-size` 2.4.0 exports an object and breaks Metro asset bundling in the Android release build, and `@xmldom/xmldom` 0.9 rejects the mime type used by `@expo/plist` during iOS prebuild. Only the existing `@babel/helpers` override remains. The findings are in the Expo SDK 52 build toolchain and Metro's nested `image-size` 1.2.1 (JXL/HEIF/ICNS parsers not used for local app assets), fixable only by a major Expo 58 migration, and in `@solana/web3.js` transitive packages (`bigint-buffer`, `jayson`, `rpc-websockets`, `uuid`) with no non-major fix available. They are tracked as residual risk and need a planned SDK upgrade plus build verification; do not treat the mobile audit as clean.
- Test Stripe checkout, webhook replay/idempotency, renewal, failed payment, cancellation and entitlement revocation with a test account.
- Test Privy wallet provisioning, Jupiter order, server signing policy, on-chain confirmation, emergency pause, risk stops and SOL withdrawal with a dedicated funded test wallet.
- Test Phantom manual swaps with a controlled wallet.
- Test Ethereum and BNB Chain BUY and SELL with a controlled EVM wallet (MetaMask or another injected-wallet browser): fee disclosure before wallet approval, confirmed trade verification, separate 1% fee transfer verification, idempotency and NOT_CONFIGURED behavior.
- Test push delivery on physical Android and iOS devices, including trial schedule/time zones and expired subscriptions.
- Test assistant cost/rate limits and voice output on devices.
- Complete independent security review, physical-device QA, accessibility and app-store compliance.

## Sale documents
- [Buyer Technical Handover](docs/BUYER_TECHNICAL_HANDOVER.md)
- [Sale and Buyer Due-Diligence Pack](docs/SALE_AND_BUYER_DUE_DILIGENCE.md)
- [Sale Listing](docs/SALE_LISTING.md)
- [Transaction Data-Room Index](docs/TRANSACTION_DATA_ROOM_INDEX.md)

This is a software asset / engineering candidate, not a claim of current revenue, profitable trading performance, store approval, or production security certification. The purchaser receives the code and documented integrations; external accounts, credentials, signing policies and commercial arrangements must be owned by the purchaser.

## 2026-12-25 redesign and canonical money unit

- Five-tab floating dark-glass navigation: RADAR, SIGNALS, AUTO (elevated ⚡), SPIDER AI, WALLET. ACCOUNT and ALERTS moved to top-right header icons.
- HUNTX design tokens applied to the mobile app and web preview: `#06060A` background, `#0E0E16` cards, `#141420` inputs, `#1F1F2E` borders, `#00D9F5` cyan, `#7C3AED` violet, `#00F5A0` profit, `#FF3B6B` loss, `#F59E0B` warning, `#F8FAFC` text, `#64748B` muted.
- RADAR now has in-app TOKENS / WALLETS / X POSTS research search, GAINERS / LOSERS / NEW / SCAN sections, a custom candlestick chart with zoom and horizontal scrolling, and quick links to the original spider feed, X research and global search.
- AUTO shows a backend-driven ARMED / DISARMED banner, a 2×2 risk settings area and the separate managed Spider Wallet. Automation stays off by default.
- WALLET separates MY SPIDER WALLET from SPY / TRACK WALLET. Phantom remains the separate manual user-approved wallet.
- SIGNALS shows the amber PREMIUM LOCKED state when the account is not entitled.
- Money unit: every `*_usd` value is USD in dollars (`200` = `$200.00`). The backend helper is `backend/app/money.py`; the mobile helper is `mobile/currency.js`. Tests: `backend/tests/test_money.py`, `npm run check:currency`.
- The original spider crawler (`web/spider-crawler.html`, `mobile/crawlerHtml.js`) is byte-for-byte unchanged.
- Buyer setup: see `.env.example` and [Buyer Configuration Guide](docs/BUYER_CONFIGURATION_GUIDE.md).

## 2026-12-25 completion pass

- SPIDER AI assistant replies now carry validated Solana mint addresses (`token_mints`, extracted server-side). The app loads live token details from `/crawler/search` and shows an inline token card inside the assistant message.
- QUICK BUY appears on a token card only when the account is premium and signed in, Phantom is connected and the SDK key is configured, a positive buy amount is set at or below the saved per-trade maximum, the order is not busy, and the live market index returned the token. It only prepares a Jupiter order for Phantom approval; server risk limits still apply. Otherwise the card shows the exact blocker.
- Candlestick chart markers: confirmed BUY / SELL records from `/me/trades` and saved LONG / EXIT signals from `/me/signals/history` are mapped to the nearest candle inside the visible time range. No marker is drawn without a matching account record.
- Risk settings use a compact 2×2 grid. Daily loss and profit displays use `formatUsd` (for example `$10.00`).
- `GET /me/trading/check` now uses the same risk guard as order creation, so pending BUY orders count toward the open-position limit.
- WALLET adds SHARE / COPY ADDRESS through the device share sheet. Verified 24-hour P/L remains shown as unavailable because the backend has no verified source for it.
- Android back button closes the auth modal, the selected trade chart, header screens (ALERTS / ACCOUNT and old RADAR subscreens) and the token chart overlay.
- Misleading copy about Stripe and unattended automation was corrected to reflect real configuration requirements.
- Backend tests: 48 passed (`backend/tests/test_core.py`, `test_money.py`, `test_fees.py`). `pip-audit` clean. Mobile checks: prettier parse, `check-jsx`, `check-currency`, `sync-crawler --check` all pass.
- Original crawler files stay byte-for-byte unchanged.

## 2026-12-25 platform trading fees (mandatory)

HUNTX AI collects a **1% platform fee (100 bps)** on every confirmed BUY and every confirmed SELL. The fee is calculated from the actual confirmed execution value, never from a requested quote amount. Failed, reverted or cancelled transactions are never charged. A trade can be charged only once.

### Fee rules
- BUY fee: 1% of the actual confirmed buy amount.
- SELL fee: 1% of the actual confirmed sell proceeds.
- Applies to manual Phantom trades and Spider Wallet automated trades on Solana, to Ethereum / BNB Chain buyer-wallet trades, and to the EVM fee verification endpoint.
- Network gas and router fees are separate and are never treated as part of the HUNTX 1% fee.
- Fees are rounded down to the fee currency's smallest unit so HUNTX never overcharges.
- The 1% fee never replaces or bypasses slippage controls, user risk limits, premium entitlement or wallet authorization.

### Receiving wallets and currencies (owner-supplied, no invented addresses)
- Solana: `SOLANA_FEE_WALLET_ADDRESS` (public address). Currency: native SOL by default. Optional SPL fee token: `SOLANA_FEE_TOKEN_MINT` plus `SOLANA_FEE_CURRENCY` and `SOLANA_FEE_DECIMALS`.
- Ethereum: `ETH_FEE_WALLET_ADDRESS` (public address), `ETH_RPC_URL`. Currency: native ETH by default. Optional ERC-20 fee token: `ETH_FEE_TOKEN_ADDRESS`, `ETH_FEE_CURRENCY`, `ETH_FEE_DECIMALS`.
- BNB Chain: `BSC_FEE_WALLET_ADDRESS` (public address), `BSC_RPC_URL`. Currency: native BNB by default. Optional BEP-20 fee token: `BSC_FEE_TOKEN_ADDRESS`, `BSC_FEE_CURRENCY`, `BSC_FEE_DECIMALS`.
- No wallet secret or private key is stored or committed. Receiving addresses are public configuration values.
- If an address or required fee-token setting (or EVM RPC URL) is missing or invalid, that chain reports `NOT_CONFIGURED`. No fee is claimed as collected. When the Solana fee wallet is missing, new Solana manual orders and Spider Wallet automation are blocked with `NOT CONFIGURED`.

### Collection and recording
- Solana manual Phantom trades: the order response shows the 1% fee (amount, USD value, receiving wallet) before Phantom approval. After the confirmed swap, the backend calculates the fee from actual confirmed SOL spent (BUY, excluding network gas) or actual confirmed SOL proceeds (SELL), records a `PENDING` fee, and returns an unsigned SOL fee-transfer transaction. The user signs it in Phantom; the backend broadcasts, confirms and verifies the fee wallet balance increase on-chain, then marks the fee `COLLECTED`.
- Solana Spider Wallet automated trades: after the confirmed trade, the worker calculates the fee from actual confirmed values and sends a SOL fee transfer through the Privy-managed wallet to the configured fee wallet. The fee is marked `COLLECTED` only after on-chain verification. Pending Spider fees are retried by worker reconciliation.
- Ethereum / BNB Chain: buyer-wallet-authorized trade execution is implemented (`POST /me/trading/evm/order`, `/me/trading/evm/confirm`, `/me/fees/evm/collect`) with a wallet trade page at `/evm-trade.html`. The server prepares an unsigned 0x AllowanceHolder swap quote after premium, risk and slippage checks; the buyer's own EVM wallet signs and broadcasts it. On confirmation the backend verifies the receipt, sender wallet, transaction target, calldata, value and token `Transfer` logs, records the trade, calculates the 1% fee from confirmed values (native ETH/BNB, or converted with a live quote when a token fee currency is configured), and returns a separate unsigned fee transfer. `POST /me/fees/evm/collect` verifies the confirmed fee transfer (native or token `Transfer` logs) before marking it `COLLECTED`. The legacy verified-hook path still works when no trade fee row exists.
- Database table `platform_fees` records: transaction ID (`fee_tx_id`), trade transaction ID (`trade_tx_id`), chain, trade ID, side, source, actual executed USD value, fee amount, fee USD, currency, token contract, receiving wallet, status, on-chain verification flag and timestamps. Unique constraints prevent charging the same trade or fee transaction twice.
- Reporting: `GET /fees/status` (public configuration status), `GET /me/fees` (user fee history and total collected fees), `GET /admin/fees` (all-user totals; requires `ADMIN_USER_IDS` or `ADMIN_EMAILS`). Only `COLLECTED` fees count toward totals; `PENDING` fees are shown separately.
- Mobile: AUTO discloses the 1% fee per order before Phantom approval and shows chain configuration status; AUTO also has the ETHEREUM / BNB CHAIN · BUYER WALLET section that opens the secure EVM trade page in the buyer's wallet browser; ACCOUNT shows total collected fees and fee history; SPIDER AI QUICK BUY cards state that the 1% fee applies.
- Tests: `backend/tests/test_fees.py` covers all three chains, BUY and SELL, rounding, failed/reverted transactions, duplicate prevention, confirmed on-chain fee collection, NOT CONFIGURED behavior and reporting. `backend/tests/test_evm.py` covers EVM order preparation, 1% fee preview, slippage/risk controls, SELL allowance flow, buyer-wallet sender verification, reverted/tampered transaction rejection, confirmed BUY/SELL trade recording, gas-excluded SELL proceeds, native and BEP-20 fee calculation/collection, single-use handoff sessions and cancellation.

## 2026-12-26 Ethereum and BNB Chain trade execution (buyer wallet authorization)

- New backend module `backend/app/evm.py`: Ethereum (chain 1) and BNB Chain (chain 56) configuration, 0x AllowanceHolder Swap API v2 quote client, ERC-20 decimals/balance reads, EIP-1193 helper encoders (approve/transfer), native price and token metadata from DexScreener, confirmed transaction verification and fee-transfer builders.
- New endpoints: `GET /trading/evm/status`, `POST /me/trading/evm/handoff`, `POST /trading/evm/handoff/exchange`, `POST /me/trading/evm/order`, `POST /me/trading/evm/cancel`, `POST /me/trading/evm/confirm`, and the self-contained buyer-wallet page `GET /evm-trade.html` (served by the API).
- Buyer wallet authorization: the server never signs or stores a private key. The wallet page uses the injected EIP-1193 provider (`window.ethereum`, for example MetaMask opened from the mobile app's MetaMask deep link). Every SELL first asks the wallet to approve exactly the token amount sold. The backend verifies `tx.from` equals the connected buyer wallet, the target, calldata, value and chain, and requires a successful confirmed receipt with the expected token `Transfer` logs.
- Order preparation rejects missing configuration with `NOT_CONFIGURED`, enforces a server-side slippage cap (`EVM_MAX_SLIPPAGE_BPS`, default 100 bps), checks the user's risk limits for BUY orders (pending EVM orders count toward the open-position limit), and validates that token received on BUY is at least the quote's slippage-protected minimum.
- Actual confirmed values: BUY fee basis is the confirmed native value spent (gas excluded); SELL fee basis is the confirmed native proceeds measured from the wallet's block balance change plus the confirmed gas cost (gas excluded). For a configured ERC-20/BEP-20 fee token the confirmed native value is converted with a live 0x quote, then 1% is taken in the fee token.
- Mobile: AUTO adds an ETHEREUM / BNB CHAIN · BUYER WALLET section with chain readiness, token contract, BUY USD and SELL token inputs, 1% fee notice, MetaMask deep link and a share link for a single-use handoff. The trade page shows the exact 1% fee and receiving wallet before the swap is sent, then guides the buyer through the separate 1% fee transfer.
- Configuration: `ZEROX_API_KEY` (required for EVM execution), optional `ZEROX_API_URL`, `EVM_MAX_SLIPPAGE_BPS`, `EVM_CONFIRMATIONS`, existing `ETH_RPC_URL`, `BSC_RPC_URL`, `ETH_FEE_WALLET_ADDRESS`, `BSC_FEE_WALLET_ADDRESS` and optional token fee settings. Missing values report `NOT_CONFIGURED`; no trade or fee is faked.
- Backend tests: 62 passed (`test_core.py`, `test_money.py`, `test_fees.py`, `test_evm.py`). Live mainnet EVM trading with a funded wallet has **not** been performed here; it remains a buyer acceptance test.
