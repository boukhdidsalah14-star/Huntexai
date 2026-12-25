# HUNTX AI

HUNTX AI is a Solana-focused memecoin research and trading-app codebase built with Expo React Native and a FastAPI backend.

## Product scope

- Dark interface with purple and light-blue accents.
- Original spider crawler in `web/spider-crawler.html`; preserve this implementation as the source of truth.
- Token discovery, market research, wallet-analysis and portfolio-related code paths.
- Signal and signal-history flows.
- User-configurable risk-policy fields.
- Jupiter swap preparation and a user-approved wallet-signing/confirmation path.
- Trial and entitlement API/UI foundations.

## Build status

- Android standalone **test-mode** APK workflow: successful.
- iOS Simulator build workflow: successful. This is not an App Store/TestFlight release.
- Backend API checks: successful.
- Mobile dependency audit: completed and reported 28 vulnerabilities (1 critical, 8 high, 19 moderate). Findings remain to be reviewed and remediated.
- Physical-device QA and full end-to-end production acceptance: not yet completed.

See the [Buyer Technical Handover](docs/BUYER_TECHNICAL_HANDOVER.md) for the implementation boundary, verified status, buyer setup requirements, and safety requirements.

See the [Sale and Buyer Due-Diligence Pack](docs/SALE_AND_BUYER_DUE_DILIGENCE.md) for the asset inventory, verified build evidence, explicit exclusions, buyer setup, demo sequence, and transaction transfer checklist.

A concise buyer-facing overview is in [Sale Listing](docs/SALE_LISTING.md).

The [Transaction Data-Room Index](docs/TRANSACTION_DATA_ROOM_INDEX.md) records the candidate commit, build evidence, APK checksum, and closing documents.

## Important production limitations

- Billing and payment-backed subscription activation are not implemented.
- Spider Wallet unattended/automatic trading is not implemented. The current backend trading status requires user approval and does not run background automatic execution.
- The manual Phantom/Jupiter trading path is present in code but has not been verified end-to-end with a real wallet and confirmed live transaction in the target deployment.
- Remote push delivery is not configured.
- The separate Jarvis-style AI chat/voice assistant is not implemented.
- Live X search requires provider access and credentials that are not configured in production.
- App Store / Play Store distribution signing and release setup remain separate buyer tasks.
- Production hosting, database, provider credentials, and deployment ownership must be verified and transferred by the purchaser.

## Risk and data integrity

- Users must control their own risk settings; do not impose a hidden fixed trade cap.
- Do not fabricate token, social, signal, wallet, or execution data. Mark unavailable or stale data clearly.
- Signal scores are research aids, not guarantees or validated trading advice.
- Never request or store a user's main Phantom recovery phrase or private key.
- Never show an order as a confirmed trade until the transaction is verified on-chain.
- Keep real-money and unattended execution disabled until the relevant security, provider, legal, and end-to-end requirements have been satisfied.

## Development checks

The Android workflow runs crawler synchronization/parsing checks, JSX checks, Expo prebuild, and a standalone APK build. Run these checks on a dedicated branch when changing the mobile app. Do not apply major Expo/React Native upgrades blindly; verify native compatibility and preserve the original crawler.
