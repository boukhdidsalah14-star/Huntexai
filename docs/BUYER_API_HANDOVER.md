# HUNTX AI — buyer API and integration handover

This document separates integrations that already use public/free endpoints from provider accounts and credentials the buyer must supply. No private provider keys are included in the repository.

## Public/free integrations already present in the backend

| Integration | Current code evidence | Buyer handover note |
|---|---|---|
| DEX Screener | `backend/app/crawler.py` calls its public REST endpoints for token profiles, boosts, pair search and token-pair enrichment. | No private key is configured in the current crawler path. Public endpoints are rate-limited and subject to provider changes. |
| GeckoTerminal | `backend/app/crawler.py` calls public new-pool and trending-pool endpoints for supported networks. | No private key is configured in the current crawler path. Its public API has rate limits. |
| Local notifications | Mobile app uses device-side notification support where implemented. | Local notifications do not require a paid API subscription. Verify behavior on real Android/iOS builds. |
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
| Expo/EAS project ID and FCM/APNs credentials | Remote push delivery | Production push notifications to real devices. |
| `PAYMENT_WALLET_ADDRESS`, `PLAN_PRICE_USDC` | Merchant billing configuration | Enable the seller/buyer’s own subscription revenue collection. |

## Secure buyer setup

1. Buyer creates provider accounts and keys under the buyer's own legal/business accounts.
2. Buyer adds secrets only in the hosting provider's secret/environment-variable settings. Never commit them to Git, embed server secrets in the mobile app, or send them in chat.
3. Buyer runs `GET /integrations/status` after deployment. This endpoint reports variable presence only; it does not validate credentials or prove connectivity.
4. Buyer performs provider-specific integration tests, then tests on real Android/iOS devices.
5. Buyer sets their own payment wallet and plan price before enabling billing.

## Important release caveats

- A configured environment variable is not proof that an API key is valid or that a provider is reachable.
- Public DEX feeds and public Solana RPC are subject to rate limits, outages and provider policy changes.
- The buyer must independently verify X access tier, AI provider billing, RPC capacity, push credentials and any commercial-use terms.
- Do not advertise signals, automated trading, voice, push delivery or other features as production-live unless their end-to-end tests have passed with buyer-owned credentials.
- Real-money automated trading must remain disabled until the buyer completes security review, signer/wallet setup, risk controls and explicit launch approval.
