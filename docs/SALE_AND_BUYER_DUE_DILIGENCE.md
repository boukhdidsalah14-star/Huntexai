# HUNTX AI — Sale and Buyer Due-Diligence Pack

**Repository:** https://github.com/boukhdidsalah14-star/Huntexai  
**Engineering candidate:** `feature/customer-ready-platform-2026-12-25`  
**Release baseline:** `release/android-test-2026-12-25`  
**Classification:** developed software product candidate with substantial feature code implemented; production activation and acceptance remain outstanding.

> This is a technical disclosure, not a valuation, legal opinion, investment offer, or certification that HUNTX is production-ready.

## 1. What the buyer is acquiring

HUNTX AI is a Solana-focused memecoin research and trading application. The source includes:
- Expo / React Native Android and iOS app.
- FastAPI backend and public market-data crawler.
- Original spider crawler and embedded mobile copy.
- Market discovery, token search, wallet overview, charts, signal analysis and history.
- Trial and premium entitlement foundations.
- Phantom user-approved Jupiter swap path.
- Separate Privy-managed Spider Wallet provisioning and background execution code.
- Stripe subscription checkout and billing-management code.
- Remote Expo push registration and delivery worker code.
- HUNTX AI assistant page and Responses API backend.
- Render Blueprint, GitHub Actions build workflows, backend tests and buyer documentation.

The original crawler source of truth is `web/spider-crawler.html`; the mobile bundle is `mobile/crawlerHtml.js`. Preserve both and run crawler synchronization checks when editing.

## 2. Included assets

| Asset | Location | Notes |
|---|---|---|
| Mobile app | `mobile/App.js` | Expo / React Native product UI |
| Mobile config | `mobile/app.json`, `mobile/package.json` | Expo app identity and dependencies |
| Original crawler | `web/spider-crawler.html` | Original spider visualization |
| Embedded crawler | `mobile/crawlerHtml.js` | Bundled mobile version |
| Web preview/auth | `web/index.html`, `web/auth.html` | Preview and sign-in surface |
| Backend API | `backend/app/main.py` | Auth, trial, billing, wallet, risk and trading routes |
| Market API | `backend/app/crawler.py` | Market, chart and signal analysis |
| Spider worker | `backend/app/spider_worker.py` | Managed wallet execution and remote push scheduling |
| Wallet overview | `backend/app/wallet.py` | Public wallet-read functions |
| Backend tests | `backend/tests/test_core.py` | API and unit checks |
| Render blueprint | `backend/render.yaml` | API and separate worker resources |
| CI | `.github/workflows/` | Android, iOS, backend and dependency workflows |
| Buyer handover | `docs/BUYER_TECHNICAL_HANDOVER.md` | Technical setup and acceptance |
| Sale documents | `docs/SALE_LISTING.md`, `docs/TRANSACTION_DATA_ROOM_INDEX.md` | Buyer overview and evidence index |

The repository is currently public and has no declared open-source license. A public repository is not an exclusive asset while it remains publicly accessible. Before an exclusive sale, agree on the timing of a private-visibility change or repository transfer to the buyer's organization, and verify ownership and transfer rights for all source code, designs, logos, images, fonts and third-party assets. Obtain contributor/IP assignments where needed and prepare a written bill of sale / IP assignment for the applicable jurisdiction.

## 3. Build and test evidence

- Android: a previous standalone APK workflow completed successfully. It was a test-mode build with temporary debug signing and disabled real-money execution. The current engineering branch adds substantial UI/native dependency changes; use the latest successful Actions artifact and checksum for any buyer delivery.
- iOS: prior iOS Simulator build completed successfully. This is not an App Store/TestFlight package. Re-run the current candidate workflow before relying on it.
- Backend: backend checks have passed on multiple feature commits, including billing, wallet, push and assistant code. Re-run on the final agreed commit.
- Mobile: crawler and JSX checks are part of the build workflows.
- Dependency audit: an earlier audit reported 28 vulnerabilities (1 critical, 8 high, 19 moderate). The newest audit report must be reviewed; a successful scan does not mean findings are fixed.

GitHub Actions artifacts expire. Archive the final APK, iOS simulator output, logs, audit report and test evidence in the transaction data room. Recompute and record the checksum of the exact APK delivered.

## 4. Implemented feature code and its boundary

### Research, trial and signals
- Market/token discovery, token details, public wallet overview, chart requests, signal analysis and signal history.
- Ten-day research trial and two scheduled high-priority signal slots at 10:00 and 19:00 local time.
- Server-side risk settings: maximum USD per trade, maximum open positions, daily loss limit and daily profit target.

### Phantom manual trading
- Phantom wallet connection, Jupiter order preparation, wallet-approved signing, execution and on-chain confirmation.
- The backend checks the supplied signature, wallet signer, token balance delta and SOL balance delta before recording a trade.
- No funded-wallet end-to-end mainnet acceptance test has been demonstrated in the target deployment. The distributed test APK disables real-money signing/submission.

### Spider Wallet
- Separate per-user Privy-managed Solana wallet provisioning.
- A background worker that scans real OHLCV-based setups, checks user risk policy, requests Jupiter swap routes, uses Privy managed signing, waits for on-chain confirmation and records executions.
- Duplicate signal protection, execution state, price-deviation rejection, subscription-expiry pause, user pause control and user-confirmed SOL withdrawal.
- Wallet signing policy, credentials, worker deployment and live funded-wallet testing are not supplied.
- The wallet is managed by the configured provider; it is not a non-custodial Phantom wallet. The buyer must design and configure strict signing policy, allowed programs, transfer restrictions and customer disclosures.
- Current withdrawal code supports SOL transfers only. SPL token withdrawal is not included.

### Billing
- Stripe hosted subscription checkout.
- Signed webhook verification, timestamp tolerance, event idempotency, subscription state and paid-entitlement synchronization.
- Stripe billing portal for subscription management and cancellation.
- Stripe merchant account, product/price, webhook secret, return URLs, billing portal configuration and full payment lifecycle tests remain buyer setup.

### Notifications
- Expo push-token registration and per-device time zone.
- Worker logic for trial signal slots, premium signals, confirmed Spider Wallet trades, system alerts and estimated position P/L.
- Requires an EAS project, push credentials, physical-device tests and the separate worker running. Local notifications alone are not proof of remote delivery.

### X search
- In-app X search endpoint and UI surface are present.
- Requires buyer-owned authorized X API access and `X_BEARER_TOKEN` in the backend environment; it is not configured by the seller.

### HUNTX AI assistant
- Separate mobile assistant page with Command, Sentinel and Analyst personas, orb/face presentation modes and speech output.
- Premium Responses API endpoint with server-side key and daily message limit.
- Voice output uses the device speech engine. Voice input in this candidate uses the phone's keyboard dictation; native in-app speech recognition is not included.
- Requires buyer-owned OpenAI API key/model and budget controls.

These are implemented code paths, not proof that all external providers are configured, production services are running, or live transactions and payment flows have passed acceptance.

## 5. Explicitly not proven / not production-ready

Do not advertise any of the following as verified production capability:
1. Profitable trading, validated signal win rate, revenue, paying customers or retention.
2. End-to-end funded-wallet Phantom mainnet trading in the target deployment.
3. Live autonomous Spider Wallet operation with a buyer's configured Privy policy and funded test wallet.
4. Successful Stripe payments, subscription renewals, cancellation, refunds or tax handling in the buyer's merchant account.
5. Remote push delivery on physical Android/iOS devices in the buyer's EAS project.
6. Production app-store signing, Play Store/App Store approval or distribution.
7. Completed dependency remediation, independent penetration test, custody/security audit or legal/compliance approval.
8. SPL token withdrawal from Spider Wallet.
9. Full native in-app speech recognition; this candidate provides voice output and keyboard dictation input.
10. Physical-device QA, accessibility, performance and store-compliance acceptance.

Never describe a prepared, signed, submitted, failed or unconfirmed transaction as a confirmed trade. The Android test APK must not be represented as a production trading app.

## 6. Buyer-owned provider configuration

Configure secrets in provider secret stores, never in source control or chat.

### Stripe API service
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_PRICE_ID`
- `HUNTX_BILLING_SUCCESS_URL`
- `HUNTX_BILLING_CANCEL_URL`
- `HUNTX_BILLING_RETURN_URL`

Configure Stripe webhook delivery to `/webhooks/stripe` for checkout completion, subscription create/update/delete, invoice paid and invoice payment failed. Enable the customer billing portal and configure its cancellation/renewal behavior.

### Privy, Jupiter and Solana API/worker
- `PRIVY_APP_ID`
- `PRIVY_APP_SECRET`
- `PRIVY_SOLANA_POLICY_ID`
- `JUPITER_API_KEY`
- `SOLANA_RPC_URL`

Create a restrictive Solana signing policy before provisioning wallets. Test allowed swap instructions, allowed SOL withdrawal, forbidden programs, destination restrictions, spend limits and emergency pause. Never collect a customer's main Phantom recovery phrase or store raw private keys in HUNTX.

### Render worker
- `SPIDER_WORKER_ENABLED` (default false)
- `PUSH_WORKER_ENABLED` (default false)
- `SPIDER_POLL_SECONDS`
- `SPIDER_MIN_LIQUIDITY_USD`
- `SPIDER_MIN_VOLUME_24H`
- `PUSH_SIGNAL_TIMEFRAME`
- `EXPO_ACCESS_TOKEN` when required

The current polling design should run one worker instance. Keep both worker switches false until the signing policy, provider credentials and monitoring are tested. The worker is defined as a separate resource in `backend/render.yaml`; it is not active simply because the API is deployed.

### X search
- `X_BEARER_TOKEN`

### OpenAI and mobile push
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default `gpt-6-luna`)
- GitHub Actions variable `EXPO_PUBLIC_EAS_PROJECT_ID`
- Phantom SDK key, API base URL and auth URL build variables/secrets.
- APNs/FCM/EAS credentials and store signing credentials in buyer-owned accounts.

### Hosting and accounts
The buyer should control Render, Neon/database, domain, Solana RPC, Jupiter, Privy, Stripe, OpenAI, Expo/EAS, Google Play and Apple Developer accounts. Seller personal accounts and credentials are not included unless explicitly stated in the sale agreement.

## 7. Production engineering and acceptance checklist

- Re-run current Android, iOS and backend workflows on the final commit.
- Review and remediate the latest dependency audit findings; repeat audit.
- Verify database creation and migrations on clean and upgraded database snapshots.
- Test Stripe checkout, signed webhook validation, duplicate webhook idempotency, renewal, failed payment, cancellation and entitlement expiry.
- Test Phantom manual BUY/SELL with a controlled funded wallet and confirm all recorded trades on-chain.
- Test Spider Wallet create, deposit, policy enforcement, buy/sell, duplicate prevention, risk limits, pause, subscription expiry, SOL withdrawal and recovery from submitted-but-unconfirmed transactions.
- Test worker restart, monitoring, alerting and emergency stop.
- Test remote push on physical Android/iOS devices, including local timezone trial slots, signal alerts, trade alerts, system alerts and estimated P/L.
- Test assistant rate limits, provider failure, persona switching, voice output and accessibility.
- Complete independent security, custody, privacy, legal, accessibility and store-compliance reviews before production launch.

## 8. Suggested buyer demo

Use the latest test build and preview only to demonstrate present code:
1. Show branding, navigation and original spider crawler.
2. Show live token search and chart only when provider data is actually returned.
3. Show public wallet overview without exposing private credentials.
4. Show signal history and user-configurable risk settings.
5. Show Phantom manual-trading interface but do not imply funded live execution is verified.
6. Show the Spider Wallet UI, managed-wallet consent and withdrawal controls as implementation; state that live trading requires buyer provider setup and acceptance.
7. Show subscription checkout UI and explain Stripe must be configured before payment can be accepted.
8. Show AI assistant personas and speech output, explaining the provider key requirement.
9. State clearly that the distributed APK is test mode and does not enable real-money trading.

## 9. Transaction transfer checklist

Before marketing:
- [ ] Agree on repository privacy/ownership transfer; the current GitHub repository is public.
- [ ] Verify IP ownership and third-party asset/license rights.
- [ ] Check repository history, contributors, secrets and personal data.
- [ ] Archive the exact final source commit, APK, iOS simulator artifact, workflow logs, test results and dependency audit.
- [ ] Record final commit SHA and archive checksums.
- [ ] Prepare a list of included/excluded domains, accounts, services, assets and liabilities.
- [ ] Have a qualified professional prepare the asset purchase agreement and IP assignment.

At closing:
- [ ] Transfer repository ownership or source archive/history.
- [ ] Transfer only those domains, hosting, databases and provider accounts explicitly included in the agreement.
- [ ] Provide configuration templates without secrets.
- [ ] Rotate credentials and revoke seller access after buyer acceptance.
- [ ] Deliver final artifacts, hashes, test evidence and technical handover.
- [ ] Record exact transferred assets and excluded liabilities.

## 10. Suggested honest sale description

HUNTX AI is a developed Solana-focused memecoin research and trading-app software asset. The codebase includes an Expo/React Native mobile app, FastAPI backend, original spider-crawler experience, market and wallet research, signal and risk-control flows, Phantom/Jupiter user-approved trading code, managed Spider Wallet automation code, Stripe subscription billing, remote push notifications and a separate AI assistant. Android test and iOS simulator build pipelines are available.

The product has substantial implementation code, but buyer-owned provider accounts, policies, credentials, worker deployment, funded-wallet testing, payment testing, physical-device QA, dependency remediation and independent security review remain necessary before commercial production launch.

**Do not claim revenue, profitable signals, active paid subscribers, verified production trading, store approval or security certification unless independently evidenced.**
