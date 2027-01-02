# Release, configuration and buyer handover

## Current release scope override

The current HUNTX release is research-only. The app exposes public wallet-address research, but not wallet custody, Phantom, portfolio wallet sync, signing, swaps, manual/automated trading or payment checkout. The backend trading gate must remain closed. Subscription/payment processing is deferred.

The current trial is 48 hours. It may deliver up to two evidence-qualified signals per local calendar day whenever fresh market data qualifies; there are no fixed 10:00/19:00 delivery windows. Older setup and test notes below may describe deferred wallet, trading or billing code and are not launch instructions for this release.



Nothing here is deployed or merged by these documents. Merge order and risks: `INTEGRATION_PLAN_2026-12-25.md`. Variables: `ENVIRONMENT.md`.

## 1. Configuration, in order
1. Neon: take a backup branch. Set `DATABASE_URL`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` on Render.
2. Render: turn auto-deploy off before merging. Set `TRUSTED_PROXY_HOPS` after checking real request headers.
3. Solana trading: `SOLANA_RPC_URL`, `JUPITER_API_KEY`. The fee wallet needs a wrapped-SOL token account for SELL fees.
4. Ethereum/BSC: `ZEROX_API_KEY`, `ETHEREUM_RPC_URL`, `BSC_RPC_URL`. Check the fee recipients in `backend/app/chain_config.py`; a buyer must replace them.
5. AI and search: `OPENAI_API_KEY`; optional `X_BEARER_TOKEN`, `BRAVE_SEARCH_API_KEY`.
6. Payments: `PAYMENT_WALLET_ADDRESS`, `PLAN_PRICE_USDC`, `PLAN_DAYS`.
7. Scheduled signals and alerts: `CRON_SECRET` on Render and as a GitHub secret; repository variable `ALERTS_SCHEDULER_ENABLED=true`. Runs only from `main`.
8. Phantom: GitHub secret `PHANTOM_SDK_KEY` (`PHANTOM_SETUP.md`).
9. Push: GitHub variable `EAS_PROJECT_ID`, plus FCM and APNs credentials in Expo.

## 2. Android release
1. Create a release keystore and keep two offline copies. Losing it can block future updates.
2. Add GitHub secrets `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`.
3. Run **Android APK Build**. With the secrets set it produces a release-signed APK and a Play `.aab`. Without them the APK is debug-signed: for testing only.
4. Set the version in `mobile/app.json` for each release.
5. Before Google Play: privacy policy, data safety form, financial features declaration, account deletion path, and a check of Play's payment rules (a USDC subscription may be rejected).

## 3. iOS release
The CI job builds for the simulator only. A device or App Store build needs a paid Apple Developer account, then `eas build --platform ios --profile production` and TestFlight. Review Apple's in-app purchase and crypto trading rules before submitting. Not yet done or verified.

## 4. Device test before any release
Sign in; 10-day trial and both signal slots; crawler scrolling; bubble map tap and chart; Spider AI text and voice (EN, FR, AR); biometric lock; push received with app closed; subscription invoice and verification; Phantom connect, buy and sell; Spider Wallet create, backup, restore, send, swap; emergency stop blocks a buy. Real-money steps need the owner's approval and very small amounts.

## 5. Buyer handover
Transfer: GitHub repository, Render, Neon, Expo/EAS, Google Play and Apple accounts, Android keystore, domain if any.

The buyer then: creates new provider keys (seller revokes the old ones), replaces fee and payment wallets, clears `HUNTX_OWNER_USER_IDS`, rotates `CRON_SECRET` and database credentials, and updates the API and auth URLs in `mobile/App.js` if the hosts change. The repository is currently public; make it private before sale if the code is part of what is sold.

## 6. What must not be claimed
- Unattended auto trading as verified or available (`AUTO_TRADING_DECISION.md`): built, never run with a real provider.
- Live-money, real-device or store approval results that have not been run.
- Guaranteed or predicted returns from signals.
