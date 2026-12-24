# HUNTX AI

HUNTX AI is a Solana, Ethereum and BNB Smart Chain Android/iOS memecoin research app built with Expo React Native and a FastAPI backend.

## Current app scope

- Dark interface with purple and light-blue accents.
- Original spider crawler in `web/spider-crawler.html`; keep this implementation as the source of truth rather than redesigning it.
- Ethereum, Solana and BNB Smart Chain token discovery and market research, Solana SPL + Token-2022 wallet analysis, on-chain token inspection, account-synced portfolio tracking, global search, and X search.
- Market charts and token research tools for Solana, Ethereum and BNB Smart Chain where provider data is available. Other chains and Ethereum L2s are excluded. The token danger scan supports Solana only.
- Signals screen with selectable 15m, 1h, 4h, and 1d timeframes, scan refresh, and signal history.
- Auto Trader area with trade history and user-configurable risk settings.
- Local notifications for supported in-app events; authenticated Expo push-token registration and event dispatch for newly saved premium signals and verified wallet swaps are wired; actual remote delivery still requires EAS project configuration and FCM/APNs credentials.
- Optional device biometric app lock (Face ID / fingerprint / secure device authentication) backed by the operating system; no face images or biometric templates are collected or stored.
- Separate HUNTX Command Center with selectable HUNTX Neural, JARVIS-inspired, and Overlord-inspired personas; animated orb or abstract face; text commands; native speech recognition; spoken replies; and English/French/Arabic command-intent recognition.
- Command Center market briefings read the shared Ethereum, Solana and BNB crawler, while token risk evaluation and wallet overview currently support Solana addresses.
- Trial and paid features. USDC-on-Solana billing is coded but needs merchant settings and a live test.
- Stage 3 connects live Solana RPC wallet/token data and account-synced portfolio snapshots; see `docs/SOLANA_DATA_STAGE3.md`.
- Step 6 adds an explainable Solana token danger scan, evidence coverage, top-holder owner resolution where RPC supports it, and explicitly labelled smart-wallet matches; see `docs/STEP6_TOKEN_DANGER_SMART_WALLET.md`.
- The approved commercial model is hybrid subscription plus a 1.00% HUNTX fee on every successfully executed buy and sell; failed/reverted transactions are not charged. Fee collection is implemented but has never run with live funds; see `docs/TRADING_AND_FEES.md`. The multi-chain feature-parity target is Solana, Ethereum, and BNB Smart Chain; see `docs/REVENUE_MODEL_AND_MULTICHAIN_ROADMAP.md`.

- Current status, remaining work and owner actions: `docs/HANDOVER_2026-12-22.md`.

## Command Center

- Open the **AI** tab to use the separate Command Center page. The existing crawler and its visual implementation are not modified by this feature.
- The user can choose HUNTX Neural, JARVIS-inspired, or Overlord-inspired presentation, an orb or abstract face, voice input language (English/French/Arabic), and spoken replies.
- Market briefings use the same live Ethereum + Solana crawler as Market Intelligence. New-launch, token-risk, wallet and position commands use their existing backend data services.
- Assistant replies are composed from verified backend results and disclose unavailable data. Free-form chat uses the OpenAI Responses API when the server has `OPENAI_API_KEY` (see `docs/AI_ASSISTANT.md`); otherwise a built-in command router answers and is labelled as not AI.
- Voice/text commands cannot buy, sell, swap, or resume trading. Emergency-stop requests only enable the server-side stop; disabling it remains an explicit action in Auto Trader.
- Native speech recognition needs a rebuilt Android/iOS app with microphone/speech permission. Expo Go does not contain the native speech module. Spoken replies use the device's standard system voice; no actor or copyrighted character voice is imitated.
- Current command intents include market briefings, new launches, Solana token evaluation, public Solana wallet overview, positions, and emergency stop. English/French/Arabic command phrases are supported for these common intents; spoken responses are currently English.

## Risk settings

The user chooses their own maximum trade amount, maximum open positions, daily loss limit, and daily profit target. The app must not silently impose a fixed $6 maximum or another hard-coded user-facing trade cap.

## Build status

- The Ethereum + Solana Market Intelligence stage passed backend tests and Android APK CI on its December 20, 2026 commit. The Command Center stage is under separate CI verification.
- iOS simulator build is being run separately. A simulator build is not an App Store release.
- Backend health endpoint is deployed at https://huntx-ai-api.onrender.com/health.
- Preview: https://huntx-ai-visual-preview.onrender.com

## Not enabled / remaining before production

- **Payments and subscription activation:** not integrated. Trial/premium UI is not proof of payment or entitlement.
- **Live unattended trading:** deliberately deferred. Current Phantom swap signing remains user-approved/manual; do not enable unattended execution until the user explicitly chooses a secure separate trading-wallet custody model, risk enforcement, audit logging, and tests.
- **Remote push notifications:** authenticated token registration and dispatch for newly saved premium signals and verified wallet swaps are implemented. Actual background delivery still needs an EAS project ID and FCM/APNs credentials. Stop-loss/take-profit and periodic portfolio P/L event generation are not yet implemented.
- **iOS distribution:** App Store/TestFlight release requires Apple signing and distribution setup.
- **Production hardening:** verify authentication and authorization, persistent database configuration, provider availability, rate limits, monitoring, and end-to-end device testing before public production launch.

## Data integrity and safety

- Do not fabricate token, social, signal, wallet, or execution data. Show unavailable/stale status when providers do not return reliable data.
- Signal scores and backtests are research aids, not guarantees or validated trading advice.
- Never request or store the user's main Phantom recovery phrase or private key.
- Never represent a submitted or simulated action as a confirmed on-chain trade. Only show an execution as confirmed after verifying its transaction.
- Keep real automatic trading disabled until separately authorized and fully tested.

## Trading fees

See `docs/TRADING_AND_FEES.md` for fee collection, required server settings and what is not yet live.
