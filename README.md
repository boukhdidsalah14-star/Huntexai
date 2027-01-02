# HUNTX AI

## Current launch scope (supersedes older wallet/payment notes)

HUNTX launches as a research and intelligence app. The approved redesign and original Spider Crawler are preserved. The launch includes live market discovery, independent X/global/wallet/trend searchers, multichain token research, read-only contract-risk evidence, Vexor research chat, account sign-in, and a 48-hour trial with up to two qualified signals per local day whenever fresh evidence is available.

Public wallet-address research is included; connected wallets, Phantom, self-custody/Spider Wallet, portfolio wallet sync, signing, manual swaps, automated trading and payment checkout are not part of this release. Subscription/payment processing is deferred. Keep the backend trading gate closed.


HUNTX AI is a cross-platform memecoin research and market-intelligence app for Solana, Ethereum and BNB Smart Chain, built with Expo React Native and a FastAPI backend.

## Product scope

- Dark interface with purple and light-blue accents.
- Original memecoin/market spider crawler in `web/spider-crawler.html`, bundled into the mobile app. Preserve this implementation; do not replace it with a redesign.
- Dedicated independent crawler HTML for X social search, global search, wallet research, and Trend-to-Memecoin discovery. Each is bundled into the mobile app and has its own search results/status presentation; the original Spider Crawler remains separate.
- Public token discovery and market research using DEX Screener and GeckoTerminal endpoints.
- Solana, Ethereum and BNB Smart Chain token search, wallet research, portfolio tools and market views where source data is available.
- Signals, signal history, configurable risk settings and trade-history screens. Signal quality and availability depend on live data and configured services.
- HUNTX Command Center with selectable HUNTX Neural, JARVIS-inspired and Overlord-inspired presentation, orb/abstract-face display, text commands, native speech recognition and spoken replies. Hosted free-form AI chat requires a buyer-provided OpenAI API key; native voice features require a rebuilt app and real-device testing.
- Local notifications for supported in-app events. Remote push dispatch is wired for selected events but requires the buyer's EAS project and valid FCM/APNs setup and real-device delivery tests.
- Trial and premium entitlement logic, plus a USDT-on-TRON (TRC-20) invoice, payment-verification, subscription-status and payment-history flow. Premium remains locked until the backend verifies the official USDT contract, exact invoice amount, merchant destination, finalized transaction receipt and transaction uniqueness. Billing is not commercially live until the buyer configures and verifies their merchant wallet and plan, deploys the correct backend, and completes end-to-end payment tests.
- Read-only public wallet research across Solana, Ethereum and BNB Smart Chain. EVM token balances and indexed token operations use Ethplorer/Binplorer's public free endpoint when available, with a native-RPC-only fallback clearly labelled when the indexer is unavailable. Solana wallet/token research and Step 6 token-risk evidence features are also included. These are research tools, not a guarantee of contract safety.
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
- Official X search requires the buyer's `X_BEARER_TOKEN` and suitable X API access; X now uses pay-per-use credits, so the dedicated X crawler correctly reports unavailable until access is configured.
- EVM wallet token holdings and recent indexed token operations use the keyless Ethplorer/Binplorer `freekey` as a low-quota fallback. Set `ETHPLORER_API_KEY` for a higher-quota account-owned key. The app falls back to public RPC and labels partial data if the indexer is unavailable.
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


## Public trend intelligence (new)

The research API also exposes:

- `GET /intelligence/trends?limit=20` — scans a small, explicitly configured set of public RSS feeds and returns article-linked narrative candidates.
- `GET /intelligence/trends?limit=20&refresh=true` — bypasses the 10-minute in-memory cache and requests the configured feeds again.
- `GET /intelligence/memecoin-search?q=capybara` — runs the separate Trend-to-Memecoin crawler across public Google News RSS, Wikipedia, Hacker News and Bluesky; returns background, evidence, recent activity, and clearly labelled creative coin concepts.

The Trend-to-Memecoin crawler has its own HTML shell at `web/trend-to-memecoin-crawler.html`, bundled for the mobile app at `mobile/trendMemecoinCrawlerHtml.js`. It is separate from the original Spider Crawler and RSS Trend Radar.

The trend crawler is deliberately independent from token market scanning. It records article titles, source names, links, publication timestamps, source errors, and article-level mention counts. It does not claim full web or social coverage, does not call a trend viral, and does not automatically convert a narrative into a token signal. If feeds fail or do not provide enough repeated evidence, the response is `UNAVAILABLE` or contains no trend candidates rather than invented results.

The mobile app includes a Trend Radar screen under More. Access follows the existing standard-access entitlement.

## Claude Code project skills

Reusable project instructions live under `.claude/skills/`:

- `huntx-design-director` — visual identity, information hierarchy, and mobile-first screen design.
- `react-native-premium-ui` — Expo/React Native UI implementation and regression-safe refactoring.
- `spider-crawler-engineer` — preserve the original crawler and synchronize its embedded mobile copy.
- `crypto-data-engineer` — free provider adapters, rate limits, caching, provenance, and honest data states.
- `ai-research-engineer` — evidence-backed trends, wallet research, signals, and assistant context.
- `huntx-quality-control` — CI, security, regression, and release verification.

Root-level `AGENTS.md` defines the project-wide safety and development rules. These skills are instructions for Claude Code-compatible agents; they do not themselves execute code or prove features work.
