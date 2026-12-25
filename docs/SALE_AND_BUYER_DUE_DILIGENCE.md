# HUNTX AI — Sale and Buyer Due-Diligence Pack

**Purpose:** prepare the HUNTX AI source code and test build for a potential asset sale.  
**Repository:** https://github.com/boukhdidsalah14-star/Huntexai  
**Candidate branch:** release/android-test-2026-12-25  
**Current sale classification:** developed software prototype / codebase with a working test-build pipeline and partially implemented product workflows.

> This pack is a technical disclosure, not a valuation, legal opinion, investment offer, or claim that the app is production-ready.

## 1. What the buyer is acquiring

The repository contains an Expo / React Native mobile application, a FastAPI backend, a web preview/auth surface, the original spider crawler, build workflows, tests, and technical documentation.

The product concept is a Solana-focused memecoin research and trading companion branded HUNTX AI, with a dark interface, purple and light-blue accents, and an embedded spider-crawler experience.

The original crawler source of truth is web/spider-crawler.html. The mobile build embeds that crawler through mobile/crawlerHtml.js. Preserve both and use the crawler synchronization check before changing either.

## 2. Included assets

| Asset | Location | Notes |
|---|---|---|
| Mobile app | mobile/App.js | Expo / React Native app source |
| Mobile configuration | mobile/app.json, mobile/package.json | App identifiers, dependencies and Expo configuration |
| Original crawler | web/spider-crawler.html | Source of truth for the spider visualization |
| Embedded crawler | mobile/crawlerHtml.js | Mobile-bundled crawler content |
| Web preview | web/index.html | Browser-based preview and research surface |
| Web authentication page | web/auth.html | Authentication UI surface |
| Backend API | backend/app/main.py | FastAPI account, entitlement, risk and trading-intent routes |
| Market crawler API | backend/app/crawler.py | Market data, token search, chart and signal analysis routes |
| Wallet overview API | backend/app/wallet.py | Public wallet-read/overview functions |
| Backend tests | backend/tests/test_core.py | Unit and API smoke tests |
| CI workflows | .github/workflows | Android APK, iOS simulator, backend checks and dependency audit |
| Buyer handover | docs/BUYER_TECHNICAL_HANDOVER.md | Technical limitations and buyer setup |
| Phantom notes | docs/PHANTOM_SETUP.md | Wallet integration setup notes |

The repository currently has no declared open-source license. That is not a substitute for proof of ownership or chain of title. Before a sale, the seller should verify that they own or have transferable rights to all source code, artwork, logos, fonts, libraries, and other included assets. The buyer should receive a written bill of sale / IP assignment prepared for the applicable jurisdiction.

## 3. Verified build and test evidence

The following results were recorded for the release candidate:

- Android: standalone APK workflow completed successfully. The APK is a test-mode build; the workflow forces EXPO_PUBLIC_TEST_MODE=true and uses a temporary debug signing configuration. It is suitable for private testing, not a Play Store release.
- iOS: iOS Simulator build workflow completed successfully. This is not an App Store or TestFlight distribution build.
- Backend: backend checks completed successfully; the recorded suite contained 11 tests.
- Crawler: crawler synchronization / syntax and embedding checks passed.
- Mobile JSX: JSX safety check passed.
- Dependency audit: the audit ran and reported 28 vulnerabilities: 1 critical, 8 high, and 19 moderate. These findings are not resolved by the successful audit workflow and must be triaged and remediated before production.

Build records and downloadable artifacts are available from the repository Actions page. GitHub workflow artifacts expire, so download and archive the exact APK and relevant logs in the transaction data room before they expire. The previously verified test APK had SHA-256:
893d2800134cd82d5af0120c15ee1d2fa8abd754d892ece0ef1d69ff7c6b9737
Verify the hash against the exact APK file delivered to the buyer; do not rely on a filename alone.

## 4. Functionality represented in the current source

The codebase includes source paths for:
- Market/token discovery and search using public data providers.
- Token details and OHLCV chart requests for supported pools/timeframes.
- Public Solana wallet overview.
- Signal analysis and signal-history routes.
- Ten-day trial entitlement foundations and local-time recommendation slots at 10:00 and 19:00.
- User-configurable risk-policy settings.
- Phantom wallet connection UI and a Jupiter swap preparation / user-approval flow.
- Local notification permission and local reminder scheduling.
- Original embedded spider crawler and app navigation.

These are code paths, not a guarantee that every provider, remote service, or workflow is configured or operating in the currently hosted preview. A buyer must independently verify the deployed service, provider responses, authentication, and mobile behavior.

## 5. Explicitly excluded from production-ready claims

Do not advertise any of the following as operational today:

1. **Autonomous Spider Wallet trading:** no production-grade isolated wallet custody/signing service, unattended execution worker, queue, monitoring, emergency stop, or independently reviewed security model is delivered.
2. **Verified live manual trading:** the source contains a Phantom/Jupiter user-approval path, but no verified end-to-end funded-wallet trade has been demonstrated in the target deployment. The distributed Android test APK disables signing/submission.
3. **Payments and subscriptions:** checkout, webhook signature validation, refunds, subscription lifecycle, and payment-backed entitlement activation are not implemented.
4. **Remote push notifications:** local notifications are present; remote/background push delivery is not configured and verified.
5. **Jarvis-style AI chat/voice:** the separate chatbot and voice assistant are not implemented in this candidate.
6. **Live X provider access:** live X search depends on buyer-owned authorized credentials and provider configuration.
7. **Production store releases:** no verified Play Store or App Store signing/distribution package is included.
8. **Production security certification:** the dependency audit has unresolved findings; no independent penetration test, wallet security audit, or formal compliance review is included.
9. **Physical-device acceptance:** the Android APK has not completed a documented full physical-device QA pass, and iPhone distribution/device testing is not verified.
10. **Commercial performance:** no revenue, paying users, retention, conversion, profitable trading performance, signal accuracy, or business valuation is asserted.

The test APK must not be represented as a production trading app. Never imply that prepared, submitted, simulated, or failed transactions are confirmed trades.

## 6. Buyer setup after acquisition

The buyer should create and control their own provider accounts, legal entity, domains, cloud hosting, app-store accounts, credentials, and billing relationships. Configure secrets in provider secret stores, never in source control or chat.

Expected buyer-owned setup, depending on the product roadmap:
- Render service, custom domain, database, backups, monitoring and billing.
- Neon authentication/database ownership and production migration/recovery tests.
- Solana RPC and Jupiter provider accounts/credentials.
- Phantom developer configuration and SDK key.
- X API access if X search is retained.
- Expo/EAS project, Android signing custody, Google Play Console, Apple Developer account, App Store Connect, APNs and FCM.
- Payment provider, webhook secrets, subscription terms, tax/refund processes and customer support.
- AI model and voice provider credentials if the assistant is developed.
- A secure custody/signing provider and a separate security architecture project if autonomous trading is ever built.

Do not transfer the seller's personal provider accounts as a substitute for proper ownership transfer. Rotate all credentials after closing. Never request or retain a user's main Phantom seed phrase or private key.

## 7. Security and engineering work required before a production launch

These items are product/engineering work, not paperwork:
- Triage and remediate the 28 dependency audit findings; upgrade Expo / React Native in a controlled compatibility branch and re-run Android, iOS, crawler, and backend checks.
- Add end-to-end tests for authentication, account entitlements, token data freshness, chart data, wallet reads, signal history, and failure states.
- Verify the manual wallet-signing flow on testnet/devnet first, then conduct any mainnet verification only with explicit owner authorization and a controlled test wallet.
- Add idempotency, replay protection, order expiry enforcement, transaction simulation and strict on-chain post-trade verification before enabling any trade execution.
- Build any future automated trading service as a separately reviewed system with per-user wallet isolation, external signing/custody, explicit opt-in, user-defined limits, emergency stop, audit logs and monitoring.
- Add payment webhook verification and test the full subscription lifecycle before premium access is sold.
- Add remote push delivery and test device-token lifecycle and user consent.
- Complete physical-device QA, accessibility review, privacy/security review, and store compliance.

## 8. Suggested buyer demo sequence

Use the current test build and preview only to demonstrate what is actually present:
1. Open the app and show branding, navigation and the animated spider.
2. Open the crawler and explain that it visualizes returned discovery records; show a clear unavailable state if a provider is down.
3. Run a token search and open a token detail/chart only when live provider data is returned.
4. Show wallet overview using a public address only; do not expose a private key or seed phrase.
5. Show signal/history and risk settings as implemented UI/API foundations, while explaining the provider and account requirements.
6. Show the Phantom connection surface but do not execute a funded trade during a sales demo.
7. State clearly that the Android APK is test mode and does not execute real-money trades.

## 9. Transaction and transfer checklist

Before marketing:
- [ ] Confirm legal ownership and transfer rights for all code, designs, logos, images, fonts and third-party assets.
- [ ] Confirm there are no third-party secrets, customer records, private keys, seed phrases, or personal data in the repository, artifacts, logs or database export.
- [ ] Review repository contributors and commit history; obtain any needed contributor/IP assignments.
- [ ] Download and archive the exact APK, iOS simulator artifact, workflow logs, dependency audit report and test results.
- [ ] Prepare a clean source archive at the agreed commit and provide its commit SHA.
- [ ] Prepare an asset list and a list of excluded accounts/services.
- [ ] Have a qualified professional prepare the sale agreement and IP assignment.

At closing:
- [ ] Transfer repository ownership or deliver the agreed source archive and history.
- [ ] Transfer domains, hosting, database and provider accounts only through their official ownership-transfer processes, if included in the deal.
- [ ] Transfer build configuration templates without secrets.
- [ ] Rotate/revoke seller credentials and remove seller access after buyer acceptance.
- [ ] Deliver the agreed artifacts, hashes, test evidence and this technical pack.
- [ ] Record the exact commit, files, accounts, assets and liabilities included in the transaction.

## 10. Suggested honest sale description

HUNTX AI is a developed Solana-focused memecoin research and trading-app software asset. The package includes an Expo/React Native mobile codebase, FastAPI backend, embedded spider-crawler experience, market and wallet research workflows, signal/risk-control foundations, and automated build/test workflows. An Android test APK and iOS simulator build have been produced. The product is a prototype with partially implemented integrations; billing, autonomous Spider Wallet trading, remote push, AI voice assistant, production signing, full device QA, and dependency remediation remain future work for the buyer or a development team.

**Do not add claims of revenue, profitable signals, production-ready trading, active paid subscribers, store approval, or completed security certification unless independently evidenced.**
