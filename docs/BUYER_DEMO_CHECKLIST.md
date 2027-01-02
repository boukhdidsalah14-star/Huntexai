# HUNTX AI — launch verification checklist

## Current launch boundary

HUNTX launches as a research and intelligence app. Preserve the approved purple UI and original Spider Crawler. Public wallet-address research is read-only. Spider Wallet, connected wallets, Phantom, wallet creation/import, transfers, swaps, signing, auto-trading and payment checkout remain visible only where appropriate as **Launching soon** or disabled. Do not enable them for launch.

The 48-hour trial may receive up to two qualified signals per local day, whenever fresh evidence qualifies. Never force a weak signal or imply a fixed delivery time. Premium signal limits are planned at up to 20 qualified signals per day; paid access is not commercially active until subscriptions and payments are deliberately enabled and tested.

## 1. Before launch

- Confirm the exact Git commit deployed to the API and web preview.
- Use the successful Android APK artifact from the latest workflow; inspect and install it on a physical Android device.
- Complete the iOS simulator build and, separately, arrange Apple signing/TestFlight before claiming an iOS release.
- Do not use mock token data, fabricated wallet activity, fake trade confirmations or simulated API status badges.
- Keep provider keys, wallet secrets and merchant credentials out of Git, the mobile bundle, screenshots and chat.

## 2. Crawler and market verification

1. Request `GET /health` and confirm the API responds.
2. Request `GET /crawler/scan?limit=60`.
3. Confirm the response includes a recent `scannedAt`, `dataState`, source count/errors and real token records where providers return them.
4. Only describe data as live when `dataState` is `LIVE` and records are current. Disclose `CACHED`, `UNAVAILABLE`, empty results and provider errors honestly.
5. Test `/crawler/search?q=pepe`, chart data, token details and the original Spider Crawler on mobile.
6. Verify Solana, Ethereum and BNB Chain coverage independently; do not infer one chain works because another does.

Useful endpoints:
- `/health`
- `/crawler/status`
- `/crawler/scan?limit=60`
- `/crawler/search?q=pepe`
- `/integrations/status`
- `/intelligence/trends?limit=20`
- `/intelligence/memecoin-search?q=capybara`

`/crawler/status` describes configuration, not a successful scan. `/integrations/status` reports environment-variable presence only; it does not validate credentials or prove provider reachability.

## 3. Feature acceptance

- **Spider Crawler:** original design/animation is preserved and receives actual backend discovery records.
- **Independent searchers:** X, global web, public wallet research and Trend-to-Memecoin each use their own crawler interface. Show source, timestamp, errors and limited coverage. X requires suitable official X API access; without it the searcher must say unavailable.
- **Market intelligence:** test new pools, gainers/losers, search, pair details, charts and timeframes on each supported chain. Missing fields must not crash the app.
- **Rug Shield:** test Solana and EVM security checks. Missing lock, holder, creator or contract evidence must be marked unverified, not safe.
- **Signals:** show only signals actually generated and persisted by the backend. Verify freshness, evidence, entry/stop/target levels and daily trial caps. No weak or stale signals.
- **Vexor AI:** verify the actual assistant identity, text/voice UI and read-only research boundary. Hosted AI requires `OPENAI_API_KEY`; without it, fallback responses must not be presented as hosted AI.
- **Authentication:** test sign-up, email verification, sign-in, sign-out, session expiry and account recovery on real devices.
- **Trial:** verify 48-hour expiry and no more than two qualified trial signals per local day.
- **Public wallet research:** use public addresses only. Never ask for a seed phrase/private key or imply wallet connection is active.
- **Spider Wallet and auto-trading:** remain disabled/Launching soon. Do not create/import wallets, sign, swap, transfer or execute orders.
- **Notifications:** verify local reminders. Remote push requires an owner-controlled EAS project, FCM/APNs configuration and real-device delivery tests; do not claim it works until verified.
- **Payments:** checkout and payment activation are deferred. Do not accept customer payments or advertise a live paid subscription until merchant setup, legal/payment checks and end-to-end verification are complete.

## 4. Business launch readiness

- Public pricing and plan limits match backend entitlements.
- Terms, privacy policy, risk disclaimer and support contact are published.
- Monitoring, backups, error alerts and a recovery procedure are tested.
- Analytics track sign-ups, active users, trial conversion, retention and cancellations without collecting unnecessary sensitive data.
- Provider limitations and API costs are documented.
- Test with a small group of real users before broad promotion.

## 5. Launch acceptance

Do not call HUNTX production-ready until:
- The latest intended commit is live on Render and the health endpoint responds.
- Real market scans and crawler searches have been tested, with honest provider status.
- Authentication and trial rules pass end-to-end tests.
- Signals and Rug Shield are validated against current evidence.
- Android is installed and tested on a physical device; iOS status is accurately disclosed.
- All launch documentation matches the actual app and deployment.
