# HUNTX AI

HUNTX AI is a Solana-focused Android/iOS memecoin research app built with Expo React Native and a FastAPI backend.

## Current app scope

- Dark interface with purple and light-blue accents.
- Original spider crawler in `web/spider-crawler.html`; keep this implementation as the source of truth rather than redesigning it.
- Token discovery and market research, wallet analysis, portfolio tracking, global search, and X search.
- Market charts and token research tools where provider data is available.
- Signals screen with selectable 15m, 1h, 4h, and 1d timeframes, scan refresh, and signal history.
- Auto Trader area with trade history and user-configurable risk settings.
- Local notifications for supported in-app signal and trade events.
- Trial and paid-feature UI. Billing is not connected yet.

## Documentation

- `docs/PROGRESS.md`: honest build status against the completion mission (what is verified, partial, or not started).
- `docs/MARKET_DATA.md`: market-data provider architecture, endpoints, data states, how to add a provider.
- `backend/.env.example`: every backend environment variable.

## Risk settings

The user chooses their own maximum trade amount, maximum open positions, daily loss limit, and daily profit target. The app must not silently impose a fixed $6 maximum or another hard-coded user-facing trade cap.

## Build status

- Android standalone APK workflow completed successfully for the current December 18, 2026 build. The APK is available as the `HUNTX-AI-Android-standalone-APK` artifact in GitHub Actions; artifacts expire, so retain a downloaded copy.
- iOS simulator build is being run separately. A simulator build is not an App Store release.
- Backend health endpoint is deployed at https://huntx-ai-api.onrender.com/health.
- Preview: https://huntx-ai-visual-preview.onrender.com

## Not enabled / remaining before production

- **Payments and subscription activation:** not integrated. Trial/premium UI is not proof of payment or entitlement.
- **Live unattended trading:** deliberately deferred. Current Phantom swap signing remains user-approved/manual; do not enable unattended execution until the user explicitly chooses a secure separate trading-wallet custody model, risk enforcement, audit logging, and tests.
- **Remote push notifications:** local in-app notifications are implemented; background/remote push delivery still needs Expo/EAS project setup and FCM/APNs credentials.
- **iOS distribution:** App Store/TestFlight release requires Apple signing and distribution setup.
- **Production hardening:** verify authentication and authorization, persistent database configuration, provider availability, rate limits, monitoring, and end-to-end device testing before public production launch.

## Data integrity and safety

- Do not fabricate token, social, signal, wallet, or execution data. Show unavailable/stale status when providers do not return reliable data.
- Signal scores and backtests are research aids, not guarantees or validated trading advice.
- Never request or store the user's main Phantom recovery phrase or private key.
- Never represent a submitted or simulated action as a confirmed on-chain trade. Only show an execution as confirmed after verifying its transaction.
- Keep real automatic trading disabled until separately authorized and fully tested.
