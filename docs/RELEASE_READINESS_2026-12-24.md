# HUNTX AI — release readiness and buyer handover

Updated: 2026-12-24

This document records the exact state of the integrated release candidate. It is deliberately conservative: a green compile, a simulated test, or a configured setting is not proof of a live trade or production integration.

## Current candidate

- Repository: `boukhdidsalah14-star/Huntexai`
- Candidate branch: `integration/huntx-release-candidate`
- Pull request: [#13 — integrated release candidate](https://github.com/boukhdidsalah14-star/Huntexai/pull/13)
- Target branch: `finish/2026-12-24-release-blockers`
- Not merged and not deployed.

## 1. Mobile design and build

Implemented on the candidate:
- Purple / ice-blue visual system and a distinct heading/subtitle hierarchy for all nine app destinations.
- Horizontally scrollable navigation for Home, Market, Wallet, X, Global, Signals, Auto, Spider AI and Account.
- Spider AI shortcut in the app header.
- Separate Spider Wallet entry from the Auto Trader screen.
- Original embedded spider crawler remains the source of truth and is not rewritten by this redesign.

CI gates:
- Android APK must pass dependency installation, crawler integrity, JSX checks, Spider Wallet custody checks, native generation, APK compilation, embedded-bundle verification and voice-permission verification.
- iOS simulator build must pass dependency installation, crawler integrity, JSX checks, Spider Wallet custody checks, native generation and Xcode compilation.
- A simulator build is not a signed iOS distribution build.

### Command Center — IMPLEMENTED IN CODE, PROVIDER VALIDATION REQUIRED

The mobile app includes a separate HUNTX Command Center with HUNTX Neural, Jarvis-inspired and Overlord/Ultron-inspired personas; selectable orb or face avatar; English, French and Arabic voice-command languages; speech input and optional spoken replies; and account-backed chat sessions/history.

- AI chat streams through the HUNTX backend and requires a valid owner-configured `OPENAI_API_KEY` plus a reachable backend. If hosted AI is unavailable, the app labels built-in replies as non-AI rather than presenting them as model output.
- Voice input/output uses the phone's speech services and requires the relevant device permissions and supported speech services.
- The assistant is read-only. It can answer research questions but cannot execute or authorize trades.
- The app blocks messages that appear to contain seed phrases, recovery phrases, private keys or passwords. Users should never submit wallet secrets to the assistant.
- Validate the actual AI provider connection, account chat persistence, and microphone/speech behavior on a physical Android and iOS device before selling these integrations as active.

## 2. Automatic trading — NOT RELEASE-READY

The current backend deliberately hard-disables unattended real-money trading in `_auto_enabled()`. An environment variable cannot override that fail-closed guard.

Why it remains disabled:
- Spider Wallet generates and stores its key locally in device secure storage; the server never receives that key.
- The app currently supports explicit user-initiated Spider Wallet swaps, locally signed on the device.
- There is no production delegated-signer adapter and no monitored unattended execution worker.
- Mobile background scheduling is not a reliable substitute for an always-on execution worker.
- A production design must preserve revocation, expiry, idempotency, per-user risk limits, daily loss controls, transaction finality checks, crash recovery, and a hard emergency stop.

Do not claim that unattended automatic trading is live. Do not enable it with an environment flag or deploy an unreviewed key-custody workaround.

## 3. Manual trading — IMPLEMENTED IN CODE, LIVE DEVICE TEST STILL REQUIRED

Current Solana flow:
1. Backend prepares a Jupiter Swap API v2 transaction and applies the configured risk checks to BUY orders.
2. Phantom or Spider Wallet signs locally; the server receives the signed transaction, not a private key.
3. Backend verifies that the signed transaction matches the exact prepared message and expected wallet.
4. The transaction is broadcast once and recorded only after on-chain finality.
5. HUNTX's 1% fee is included in the transaction and fee status is checked against finalized chain state.

Automated tests cover risk-limit enforcement, exact transaction-message/signature checks, replay/duplicate submission protection, expiry, emergency stop, fee math, fee receipt and finalized recording. These are not a substitute for one owner-approved small live BUY and SELL on a real device, followed by checking the resulting wallet balances, signatures, fees and trade history.

Ethereum and BNB use a wallet-browser signing handoff; native in-app WalletConnect integration still requires a Reown project ID and device validation.

## 4. Production integrations — OWNER CONFIGURATION REQUIRED

The Render service `huntx-ai-api` is connected to the repository's `main` branch, not this candidate branch. The direct environment-variable listing currently shows `DATABASE_URL`, `NEON_AUTH_BASE_URL` and `NEON_AUTH_JWKS_URL`. Render's listing omits variables inherited from linked environment groups, so verify the effective environment before drawing a final conclusion.

Production configuration that must be supplied and verified includes:
- Dedicated Solana RPC and Jupiter API key.
- 0x API key plus Ethereum and BNB RPC endpoints with transaction tracing.
- X API bearer token and OpenAI API key if those live integrations are to be sold as active.
- EAS project ID and valid FCM/APNs credentials for remote push.
- Phantom SDK key for the mobile wallet integration.
- Payment wallet, USDC plan price, plan duration and webhook/cron secrets if subscriptions are to be sold as active.
- Android release keystore and passwords; Apple Developer account and signing/TestFlight setup for iOS distribution.

Never commit credentials or paste private keys into source code or chat. A configured environment variable is not proof that a provider credential is valid or reachable.

## Review pass (late 2026-12-24)

Fixed: trial reminders fired immediately instead of at 10:00/19:00; SCAN ignored the selected market section and the 90-second refresh overwrote searches; Android back left the app; a failed key read could let a new Spider Wallet replace a stored one; unconfirmed transfers were reported as failed; signing out left portfolio data for the next account; signed-out users were told their trial had ended; premium list showed automatic trading as ACTIVE.

Layout was reviewed for all nine screens in a browser rendering (react-native-web, signed out, network blocked) at 360 and 320 px wide. This is not a device test. The signed-in, trial and premium states were not rendered.

## 5. Merge, deployment and sale package — NOT COMPLETE

Before release:
- Pass Android and iOS CI on the exact final candidate commit.
- Pass backend SQLite/API tests and PostgreSQL migration/tests on the same candidate.
- Resolve the branch divergence between the finishing branch and the continuation branch without overwriting crawler or wallet work.
- Complete the owner-approved live-device manual BUY/SELL test.
- Keep unattended automatic trading explicitly disabled until its delegated-signer and worker design passes a security review and end-to-end test.
- Configure and verify production credentials, remote push and billing.
- Create a signed Android release and iOS TestFlight build.
- Deploy only the verified commit and prepare buyer documentation, demo account/data policy, operating costs, integration inventory, and known limitations.

## Buyer disclosure

Do not describe HUNTX as having verified live unattended auto-trading, live card payments, production push delivery, or production iOS distribution until those exact capabilities have been activated and tested. Do not show simulated paper trades as real executions. The existing paper-trading engine labels its results as simulated.
