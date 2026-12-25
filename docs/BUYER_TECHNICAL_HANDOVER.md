# HUNTX AI — Buyer Technical Handover

**Purpose:** This document describes the current software asset, what has been built, what has been verified, and what a purchaser must configure or complete before a public commercial launch. It is an engineering handover, not a claim that every feature is production-ready.

## Product

HUNTX AI is a Solana-focused memecoin research and trading-app codebase built with Expo React Native and a FastAPI backend. The mobile project contains the original spider crawler, research/navigation screens, wallet-analysis and market-data code, signal/history flows, risk settings, and a user-approved swap flow.

The original crawler implementation is in `web/spider-crawler.html`. Preserve it as the source of truth; do not replace it during future UI work.

## Current verified build outputs

- Android: a standalone test APK was built successfully by GitHub Actions. It is test-mode software; real-money trading is disabled. It has not been certified by a full physical-device QA pass.
- iOS: an iOS Simulator build completed successfully. This is not an App Store/TestFlight distribution build and does not prove signing or device compatibility.
- Backend: the backend API checks completed successfully in GitHub Actions.
- Mobile dependency audit: the audit workflow ran, but reported 28 dependency vulnerabilities (1 critical, 8 high, 19 moderate). A successful audit workflow means the report was generated, not that those findings were fixed.

Build history and artifacts: see the repository's GitHub Actions page. Workflow artifacts expire; retain buyer-owned copies of any deliverables required for diligence.

## Implemented code paths (not a guarantee of production operation)

- FastAPI API with health, entitlement/trial, risk-policy, signal-history, trade-history, and trade-intent endpoints.
- Solana wallet overview endpoint using public chain/provider data.
- Jupiter swap-order preparation and a user-approved signing/execute/confirm path. The backend verifies transaction details before recording a confirmed trade.
- Mobile wallet connection and trade UI code.
- Signal history and configurable risk-policy fields.
- Original embedded spider crawler and mobile build checks.

A code path being present does not mean its external provider credentials are configured, its production deployment is current, or it has passed end-to-end tests with live accounts.

## Explicitly not delivered as production-ready

1. **Spider Wallet unattended trading:** not implemented as a secure, independently managed trading-wallet service. The current trading status explicitly requires user approval and does not run background automatic execution. Do not advertise autonomous trading as operational.
2. **Live Phantom/Jupiter trading verification:** the manual flow exists in code but has not been verified end-to-end with a real wallet and confirmed on-chain trade in the target deployment.
3. **Billing:** payment-provider checkout, webhook verification, subscription lifecycle, and payment-backed entitlement activation are not implemented.
4. **Remote push:** local notification code does not equal configured remote/background push delivery.
5. **AI assistant / voice:** the separate Jarvis-style chat and voice assistant is not implemented.
6. **X/Twitter integration:** live X search requires an authorized API credential and provider configuration; it is not currently configured in the production service.
7. **Production release:** the test APK and simulator build are not signed store releases. Production deployment and release approval remain separate.
8. **Device QA:** physical Android and iPhone testing, accessibility review, performance testing, and full end-to-end acceptance remain to be completed.

## Buyer-owned setup and integration

The purchaser should create and control all provider accounts, legal entities, billing accounts, and production credentials. Configure secrets in the relevant hosting/build provider secret stores—not in source control or chat.

Potential buyer setup items include:

- Production Render service ownership, domain, environment variables, database and backups.
- Neon/database ownership, migrations, retention and recovery testing.
- Phantom developer configuration and Solana RPC/provider credentials.
- Jupiter provider credentials/limits where required.
- X API access if live X search is retained.
- Expo/EAS project, FCM and APNs credentials for remote push.
- Payment provider, webhook endpoint, tax/refund policy, and subscription terms.
- AI model provider and voice provider credentials if the assistant is added.
- Apple Developer account, app identifiers, certificates, provisioning and App Store Connect.
- Google Play Console account, signing key custody, privacy disclosures and store listing.
- Secure signing/custody vendor for any future Spider Wallet product. This must be a separate, explicit architecture and security project; never collect a user's Phantom recovery phrase or store raw private keys in the mobile app.

Credentials are intentionally not embedded in this repository. The buyer should rotate any credentials they receive and issue their own.

## Security and financial-safety requirements

- Keep test mode enabled and real-money execution disabled until a separate production approval.
- Do not represent simulated, prepared, submitted, or failed orders as confirmed trades.
- Only record a trade as confirmed after validating the transaction on-chain and matching the expected wallet, token, signer and balance effects.
- Before unattended trading exists, require per-user wallet isolation, secure key management/signing, explicit opt-in, configurable limits, server-side enforcement, idempotency, transaction simulation/validation, emergency stop and revocation, audit logs, alerting, and independent security review.
- Never expose private keys, seed phrases, API secrets, signing credentials, or database credentials in logs, client bundles, screenshots, or repository files.
- Resolve and retest the dependency audit findings. Do not apply a blind major Expo/React Native upgrade; validate native compatibility and crawler preservation on a dedicated branch.

## Suggested transfer package

Transfer the repository and its history, the current test APK, iOS simulator artifact, API/architecture notes, build instructions, deployment configuration templates (without secrets), and this handover. Transfer domain, hosting, database, app-store and provider accounts through their official ownership-transfer processes. Do not transfer personal accounts or leave the seller's credentials active.

## Sale representation

Describe HUNTX AI as a developed software prototype / codebase with a working build pipeline and partially implemented research/trading workflows. Clearly disclose the unimplemented integrations and the test-only status above. Do not promise revenue, profitable signals, autonomous trading, production security, or store approval.
