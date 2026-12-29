# HUNTX AI — buyer API and integration handover

This document separates integrations that already use public/free endpoints from provider accounts and credentials the buyer must supply. No private provider keys are included in the repository.

## Spider Wallet — current implementation and release boundary

The purple **Spider Wallet** is a separate, on-device Solana self-custody wallet. The current mobile implementation generates a Solana keypair locally, stores its secret in the operating-system secure store, displays the public address, reads the SOL balance through the backend's public wallet endpoint, and offers an offline private-key backup. Revealing that backup requires device authentication. The private key is not uploaded to the HUNTX backend.

**Implemented in the current mobile branch:** locally signed SOL transfers, user-initiated Jupiter BUY/SELL swaps through the existing server-verified order/execute/finality flow, public token holdings and recent-transaction display when returned by the wallet-data provider, and local restore from the app's 64-byte JSON backup. A device-authenticated offline backup reveal is required. These manual actions require the user to initiate each transaction; BUYs remain subject to the account's server-side risk checks and premium entitlement. SOL transfers use the configured Expo `extra.solanaRpcUrl` when supplied, otherwise the public Solana mainnet RPC, which is rate-limited.

**Unattended automatic trading — code present, not production enabled:** the backend branch contains `backend/app/auto_worker.py`, a queued Solana BUY/SELL execution loop, a Turnkey delegated transaction-signing client, per-account wallet allowlisting, user risk limits, token and sell-route prechecks, pause/expiry/revoke states, emergency-stop checks, audit events, and finalized-transaction reconciliation. Automated BUYs are now rechecked against the emergency stop before signing and again before broadcast. The worker has simulated-provider tests only; no live-money automatic trade has been run.

The current `backend/render.yaml` deploys only the web API and does **not** provision or run the separate always-on worker process. The operator must provision a monitored worker service (or equivalent reliable always-on process) running `python -m app.auto_worker`, configure a buyer-owned Turnkey organization and restrictive transaction policies, set the per-user `AUTO_TRADING_WALLETS` allowlist and Turnkey credentials, and complete independent security review plus small, explicitly approved live-chain tests. Keep `AUTO_TRADING_ENABLED` unset/false until all of that is complete. Do not describe unattended trading as live or production-ready before those checks. This worker currently covers Solana only; unattended EVM automation is not implemented. Do not fund Spider Wallet or advertise it as an operational trading wallet. Phantom remains the separate wallet-approved manual trading path.

Spider Wallet is separate from Phantom; it is not a Phantom clone or a connection to the user's Phantom account. Users must keep an offline backup of the private key. Loss of both the device and backup can mean permanent loss of funds.

## Command Center and biometric app lock

The current mobile branch includes a dedicated **AI** tab in the bottom navigation. It offers three selectable assistant identities (HUNTX Neural, Jarvis-inspired, and Overlord/Ultron-inspired), an orb/face avatar selector, English/French/Arabic voice-command language choices, text chat, speech recognition, optional spoken replies, and local chat-session history. The assistant is designed for read-only research and must not execute trades. Genuine hosted AI responses require the buyer's `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`) on the backend; without that, the UI labels built-in fallback replies as not AI. Voice input/output also depends on device speech-service availability and permissions.

The mobile app includes an optional biometric app lock implemented with Expo Local Authentication and SecureStore. The user enables it from **Account → Biometric App Lock**; on supported iPhones this can use Face ID, and on supported Android devices it can use enrolled strong biometrics such as fingerprint or face unlock. Biometric data is handled by the operating system and is not collected by HUNTX. If authentication cannot be completed, the user can fall back to email sign-in. The lock is opt-in rather than silently enabled for every user. A new native app build is required for the native biometric module; the previously installed APK may not contain these changes.

## Public/free integrations already present in the backend

| Integration | Current code evidence | Buyer handover note |
|---|---|---|
| DEX Screener | `backend/app/crawler.py` calls its public REST endpoints for token profiles, boosts, pair search and token-pair enrichment. | No private key is configured in the current crawler path. Public endpoints are rate-limited and subject to provider changes. |
| GeckoTerminal | `backend/app/crawler.py` calls public new-pool and trending-pool endpoints for supported networks. | No private key is configured in the current crawler path. Its public API has rate limits. |
| Local notifications and remote push | Mobile local alerts, device-token registration, backend signal push delivery, and a scheduled signal worker are implemented in the finishing branch. | Local alerts need no paid API. Remote delivery requires a buyer EAS project plus FCM/APNs credentials and real-device tests. The scheduled worker runs from the default branch every 15 minutes after the buyer enables the scheduler. |
| Solana public RPC | The backend supports an RPC URL configuration; Solana also publishes shared public cluster endpoints. | Shared public RPC is suitable for development/testing only, not a production trading guarantee. Buyer should supply a dedicated provider endpoint before production use. |

## Free tiers the buyer can choose to activate

- **Jupiter Developer Platform:** offers a free tier and keyless access with strict rate limits. Create a buyer-owned key in the Jupiter dashboard if the selected app paths require higher limits. Do not treat the free tier as a high-volume production commitment.
- **Expo Push Service:** Expo says its push delivery service is free. Production remote notifications still require the buyer's own Expo/EAS project and correctly configured Android FCM and Apple APNs credentials, plus real-device delivery tests.
- **Solana RPC provider free tiers:** some providers offer limited free plans with private endpoints. The buyer should create and own the account and endpoint.

Free-tier availability, quotas, terms and eligibility can change. Re-check the provider's current terms before launch.

## Buyer-supplied paid or account-based credentials

| Environment variable / setup | Purpose | Required for |
|---|---|---|
| `X_BEARER_TOKEN` | Official X API access | Live X search; access depends on buyer's X developer tier and quota. |
| `OPENAI_API_KEY` and optionally `OPENAI_MODEL` | Hosted AI assistant / analysis | Live hosted LLM responses. ChatGPT subscriptions do not include API usage. |
| `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` | Broader web search | Global web search beyond the limited fallback sources. |
| `SOLANA_RPC_URL` | Dedicated Solana RPC | Production-grade blockchain reads and transaction verification. |
| `BIRDEYE_API_KEY` | Additional market-data enrichment | Optional analytics/enrichment paths. |
| `JUPITER_API_KEY` | Higher Jupiter API rate limits and usage visibility | Optional; Jupiter also documents limited keyless/free access. |
| `EXPO_PUBLIC_EAS_PROJECT_ID`, FCM/APNs credentials | Remote push delivery | Production push notifications to real devices. |
| `CRON_SECRET` in Render and GitHub; `ALERTS_SCHEDULER_ENABLED=true` repository variable | Scheduled worker authentication and activation | Background signal notifications when the app is not open. The scheduler workflow must be on the default branch. |
| `PHANTOM_SDK_KEY` GitHub Actions secret | Phantom React Native SDK | Enables the in-app Solana wallet connection in release builds. |
| Reown Project ID (buyer-owned) | Optional native EVM WalletConnect integration | Native ETH/BNB wallet connection; current ETH/BNB execution uses a secure wallet-browser signing handoff. |
| `TRON_PAYMENT_ADDRESS`, `USDT_PLAN_PRICE`, optional `USDT_PLAN_DAYS` | USDT TRC-20 merchant billing configuration | The current mobile subscription flow. Billing stays closed until the buyer configures a valid TRON mainnet merchant address and price, then completes a real payment test. |

## Secure buyer setup

1. Buyer creates provider accounts and keys under the buyer's own legal/business accounts.
2. Buyer adds secrets only in the hosting provider's secret/environment-variable settings. Never commit them to Git, embed server secrets in the mobile app, or send them in chat.
3. Buyer runs `GET /integrations/status` after deployment. This endpoint reports variable presence only; it does not validate credentials or prove connectivity.
4. Buyer performs provider-specific integration tests, then tests on real Android/iOS devices.
5. Buyer sets their own TRON mainnet merchant address and USDT plan price before enabling billing. The mobile app uses USDT on TRON (TRC-20); legacy Solana USDC routes remain only for compatibility.

## Important release caveats

- A configured environment variable is not proof that an API key is valid or that a provider is reachable.
- Public DEX feeds and public Solana RPC are subject to rate limits, outages and provider policy changes.
- The buyer must independently verify X access tier, AI provider billing, RPC capacity, push credentials and any commercial-use terms.
- Trial signal delivery is scheduled for 10:00 and 19:00 in each trial user's saved local time zone. The scheduler sends only qualifying live signals; it does not invent a signal when none qualifies. Premium background signal checks use the 1-hour timeframe every 15 minutes. Remote delivery is not live until the buyer configures EAS, FCM/APNs, CRON_SECRET and enables the scheduler.
- Solana wallet-approved BUY/SELL flow and ETH/BNB wallet-browser signing are implemented in code, but need buyer credentials and real-device/live-chain verification. Native ETH/BNB WalletConnect is a separate Reown integration and is not included yet.
- Unattended Solana auto-trading has a code path (`auto_worker.py` + Turnkey delegated signing) and simulated-provider tests, but it is not production enabled: the Render Blueprint has no always-on worker service, Turnkey wallet policies/credentials are buyer-supplied, no live-money automatic trade has been run, and independent security review plus approved live-chain tests remain. Keep `AUTO_TRADING_ENABLED` unset/false. Unattended EVM automation is not implemented.
- Do not advertise signals, trading, voice, push delivery or other features as production-live unless their end-to-end tests have passed with buyer-owned credentials.
