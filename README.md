# HUNTX AI

HUNTX AI is an owner-operated crypto research and memecoin intelligence app for Solana, Ethereum and BNB Smart Chain. It uses Expo React Native for mobile and FastAPI for the backend.

## Current launch scope

HUNTX launches as a research product. Preserve the approved purple UI and the original Spider Crawler. Current product scope includes:

- Original Spider Crawler with live discovery records when public providers return data.
- Independent X/social, global web, public wallet-address and Trend-to-Memecoin crawlers, each with its own HTML interface and result/status handling.
- Multichain memecoin discovery and market research, including new pools, search, market movers, pair details and chart data where available.
- Rug Shield read-only token/contract risk evidence for supported chains.
- Evidence-based signals and persisted signal history, including source/freshness metadata and entry/risk levels.
- Vexor research assistant with text/voice UI. Hosted AI responses require an owner-controlled OpenAI API key; fallback responses must not be presented as hosted AI.
- Account sign-in and a 48-hour trial with up to two qualified, evidence-backed signals per local day when fresh evidence qualifies. Never force weak signals.
- Planned premium entitlement: up to 20 qualified signals per day. Paid access is not commercially active until subscription/payment processing is deliberately enabled and end-to-end tested.

## Explicitly deferred

The following must remain disabled or marked **Launching soon** in this release:

- Spider Wallet, Phantom and connected-wallet integrations.
- Wallet creation/import, transfers, swaps, transaction signing and portfolio wallet sync.
- Automated trading and unattended execution.
- Subscription checkout, merchant billing and payment activation.
- Remote push notifications until owner-controlled EAS/FCM/APNs setup and real-device delivery tests are complete.

Public wallet-address research remains read-only. Never ask a user for a seed phrase or private key. Do not enable real-money trading or accept customer payments as part of the current release.

## Data sources and truthful status

- Public DEX Screener and GeckoTerminal endpoints support market discovery where available.
- Trend discovery uses a limited set of public sources such as RSS/news feeds, Wikipedia, Hacker News and Bluesky; it is not exhaustive web or social coverage.
- GoPlus may provide read-only EVM token-security evidence where reachable.
- Public RPC and indexer sources may be rate-limited, incomplete or unavailable.
- Official X search requires suitable owner-controlled X API access. Hosted Vexor AI requires an owner-controlled OpenAI API key. Broader web search may require Brave or SearXNG configuration.

Never fabricate token, social, wallet, market, security or signal data. Mark results LIVE only when current source data is actually returned. Label cached, partial, stale or unavailable data clearly. A configured environment variable is not proof that a provider is reachable or that a credential is valid.

## Useful API endpoints

- `GET /health` — service health.
- `GET /crawler/status` — crawler configuration/status; not proof of a successful scan.
- `GET /crawler/scan?limit=60` — on-demand public-source market scan, timestamp, source count/errors and data state.
- `GET /crawler/search?q=pepe` — supported public DEX index search.
- `GET /integrations/status` — environment-variable presence only; does not validate keys or provider reachability.
- `GET /intelligence/trends?limit=20` — limited public RSS trend candidates.
- `GET /intelligence/memecoin-search?q=capybara` — independent Trend-to-Memecoin research with linked evidence and timestamps.

A scan should be called live only when it returns `dataState: "LIVE"`, current non-empty token records and a recent `scannedAt`. `CACHED`, `PARTIAL` and `UNAVAILABLE` must be communicated honestly.

## Deployment and release checks

- Repository: `boukhdidsalah14-star/Huntexai`; default branch: `main`.
- Backend CI runs module compilation, API/crawler tests, PostgreSQL migration checks, PostgreSQL tests and a dependency audit.
- Mobile quality CI validates crawler bundles, JSX, wallet-disabled regression guards, trial reminders, Rug Shield, signal history, billing wiring and Expo configuration.
- Android release APK and iOS simulator builds are checked through GitHub Actions. A simulator build is not an App Store/TestFlight release; iOS distribution requires Apple signing and device testing.
- Render API and web preview track `main`. Verify the exact deployed commit before claiming a code change is live. Mobile-only UI changes are delivered through the Android/iOS app build, not the Render API deployment.
- CI success does not prove third-party providers are reachable or that the app works on a physical device.

## Operator launch checklist

1. Verify the latest Android build artifact and install it on a physical Android device.
2. Complete the iOS simulator build; arrange Apple signing/TestFlight separately if iOS distribution is planned.
3. Confirm the Render API health endpoint and exact deployed backend commit.
4. Run real, non-destructive tests for market scan/search, charts, each crawler, Rug Shield, auth, trial expiry and signal history.
5. Confirm provider failures and missing evidence are reported honestly.
6. Add monitoring, error alerts, database backups and a tested restore procedure.
7. Publish terms, privacy policy, risk disclosures, support contact and accurate pricing.
8. Run a small beta and monitor active users, retention, trial conversion, provider quotas and support issues.
9. Enable paid subscriptions only after selecting a payment provider and completing legal, payout and end-to-end payment verification.

## Project documentation

- [Buyer/API integration handover](docs/BUYER_API_HANDOVER.md)
- [Environment configuration](docs/ENVIRONMENT.md)
- [Launch verification checklist](docs/BUYER_DEMO_CHECKLIST.md)
- [Trading and fee design notes](docs/TRADING_AND_FEES.md)

Reusable Claude Code project skills live under `.claude/skills/`; root-level `AGENTS.md` defines project-wide engineering and safety rules.
