# HUNTX AI

HUNTX AI is a cross-platform memecoin research and market-intelligence app for Solana, Ethereum and BNB Smart Chain, built with Expo React Native and a FastAPI backend.

## Product scope

- Dark interface with purple and light-blue accents.
- Original spider crawler in `web/spider-crawler.html`, bundled into the mobile app. Preserve this implementation; do not replace it with a redesign.
- Public token discovery and market research using DEX Screener and GeckoTerminal endpoints.
- Solana, Ethereum and BNB Smart Chain token search, wallet research, portfolio tools and market views where source data is available.
- Signals, signal history, configurable risk settings and trade-history screens. Signal quality and availability depend on live data and configured services.
- HUNTX Command Center with selectable HUNTX Neural, JARVIS-inspired and Overlord-inspired presentation, orb/abstract-face display, text commands, native speech recognition and spoken replies. Hosted free-form AI chat requires a buyer-provided OpenAI API key; native voice features require a rebuilt app and real-device testing.
- Local notifications for supported in-app events. Remote push dispatch is wired for selected events but requires the buyer's EAS project and valid FCM/APNs setup and real-device delivery tests.
- Trial and premium entitlement logic, plus a USDC-on-Solana invoice, payment-verification, subscription-status and payment-history flow. Billing is not commercially live until the buyer configures their merchant wallet and plan, deploys the correct backend, and completes end-to-end payment tests.
- Solana wallet/token research and Step 6 token-risk evidence features. These are research tools, not a guarantee of contract safety.
- User-configurable trading risk settings. Wallet signing remains user-approved/manual. Unattended automated trading is deliberately not enabled and is not included as a production-ready claim.

## Original crawler and live-data demonstration

The mobile app embeds the original spider crawler from the repository; the crawler view is fed with backend discovery results. The backend has public endpoints:

- `GET /crawler/status` — reports the crawler mode and declared public source families; it is not proof of a successful scan.
- `GET /crawler/scan?limit=60` — performs an on-demand public-source scan and returns token data, scan timestamp, source count, per-source errors and `dataState`.
- `GET /crawler/search?q=pepe` — searches supported public DEX indexes for a query.
- `GET /integrations/status` — reports configured-variable presence only. It never exposes secret values and does not validate credentials or provider reachability.

A scan should be described as live only when its response reports `dataState: "LIVE"` and contains current token records with a recent `scannedAt` timestamp. If it returns `UNAVAILABLE`, empty results, or source errors, show that honestly. Cached responses are labelled `CACHED`. Public provider endpoints can be rate-limited or change without notice.

## Buyer-owned provider setup

The product is designed so a purchaser can connect their own accounts after transfer. Do not place provider secrets in Git, the mobile bundle, screenshots, or chat. Set them only in the buyer's hosting secret manager.

- Public DEX Screener and GeckoTerminal endpoints are used for market discovery without private API keys in the crawler path.
- Official X search requires the buyer's `X_BEARER_TOKEN` and suitable X API access.
- Hosted OpenAI chat requires the buyer's `OPENAI_API_KEY`.
- Broader web search can use the buyer's Brave key or configured SearXNG instance.
- Production blockchain reads and transaction verification should use a dedicated buyer-owned Solana RPC endpoint.
- Jupiter key is optional for the limited/keyless access path; the buyer should confirm current quotas and endpoint requirements.
- Remote push requires the buyer's Expo/EAS project and FCM/APNs credentials.
- Billing requires the buyer's merchant wallet and plan configuration.
- Optional market enrichment can use a buyer-owned Birdeye key.

See [docs/BUYER_API_HANDOVER.md](docs/BUYER_API_HANDOVER.md), [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md), and [docs/BUYER_DEMO_CHECKLIST.md](docs/BUYER_DEMO_CHECKLIST.md).

## Risk and data integrity

- Never fabricate token, social, signal, wallet, market or execution data.
- Show unavailable/stale status when providers do not return reliable data.
- Scores are heuristic research aids, not forecasts, guarantees, personalised recommendations or contract audits.
- Never request or store a user's main wallet recovery phrase or private key.
- Never represent a submitted or simulated action as a confirmed on-chain trade. Confirm execution only after transaction verification.
- Do not enable unattended real-money trading without a separately designed delegated-signer model, security review, risk enforcement, audit logging, extensive tests and explicit owner approval.
- User-defined maximum trade amount and other risk limits must not be replaced with a hard-coded $6 cap.

## Release and commercial readiness

- Android release APK and iOS simulator builds are checked through GitHub Actions. A simulator build is not an App Store/TestFlight release; iOS distribution requires Apple signing and distribution setup.
- The Android build requires a successful workflow run and verified APK artifact before it can be presented as a tested release.
- Backend CI success does not prove that third-party providers are reachable or that the deployed service is running the same branch.
- The Render production API currently tracks `main`; buyer-readiness branch changes must not be described as deployed until an explicitly approved deployment has completed.
- Production launch still requires buyer-owned provider credentials, deployment configuration, end-to-end device/provider tests, monitoring and security review.

Preview: https://huntx-ai-visual-preview.onrender.com

## Trading fees

The codebase includes a hybrid-subscription/fee-ledger design. A ledger entry marked `ACCRUED_NOT_COLLECTED` is not proof of an on-chain fee transfer. Review [docs/TRADING_AND_FEES.md](docs/TRADING_AND_FEES.md) and complete a buyer-owned live test before claiming fee collection is active.
