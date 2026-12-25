# HUNTX AI

HUNTX AI is a Solana-focused memecoin research and trading application built with Expo / React Native and a FastAPI backend. This repository contains the mobile app, API, original spider crawler, background worker, build workflows and buyer handover.

## Product
- Separate research screens with the original spider-crawler preserved at `web/spider-crawler.html`; `mobile/crawlerHtml.js` is the bundled copy.
- Market discovery, token search, in-app X search surface, charts, public wallet research and signal history.
- Ten-day research trial and two scheduled high-priority signal slots at 10:00 and 19:00 in the user's local time zone.
- Phantom user-approved manual Jupiter swap flow.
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
- Mobile dependency audit after the safe `@xmldom/xmldom` override: 26 remaining findings (1 critical, 7 high, 18 moderate). An `image-size` 2.4.0 override was tried and removed because v2 exports an object and breaks Metro asset bundling during the Android release build (Metro calls `require("image-size")` as a function). The `image-size` finding is in Metro's nested 1.2.1 copy and covers JXL/HEIF/ICNS parsers that Metro does not use for local app assets. The other findings are in the Expo SDK 52 build toolchain (fix needs Expo 58, a major SDK migration) and in `@solana/web3.js` transitive packages (`bigint-buffer`, `jayson`, `rpc-websockets`, `uuid`) with no non-major fix available. They are tracked as residual risk and need a planned SDK upgrade plus build verification; do not treat the mobile audit as clean.
- Test Stripe checkout, webhook replay/idempotency, renewal, failed payment, cancellation and entitlement revocation with a test account.
- Test Privy wallet provisioning, Jupiter order, server signing policy, on-chain confirmation, emergency pause, risk stops and SOL withdrawal with a dedicated funded test wallet.
- Test Phantom manual swaps with a controlled wallet.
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
- Backend tests: 24 passed (`backend/tests/test_core.py`, `test_money.py`). `pip-audit` clean. Mobile checks: prettier parse, `check-jsx`, `check-currency`, `sync-crawler --check` all pass.
- Original crawler files stay byte-for-byte unchanged.
