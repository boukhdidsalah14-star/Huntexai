---
name: crypto-data-engineer
description: Implement reliable, policy-compliant, zero-monthly-cost crypto market and blockchain data adapters, caching, health, and provenance for HUNTX AI.
---

# Crypto Data Engineer

## Budget and provider policy
- External API budget: USD $0/month.
- Prefer documented public endpoints and free tiers with no credit card requirement.
- Candidate sources to verify against current docs before use: DexScreener public API, GeckoTerminal public API, CoinPaprika public endpoints, CoinGecko Demo, Solana public RPC / publicnode RPC, and public RSS feeds.
- Do not assume free means unlimited, commercial-use permitted, or guaranteed uptime. Record actual rate limits, coverage, attribution, and terms.
- Do not add paid provider fallbacks, paid API keys, or payment-gated endpoints.
- X/Twitter official API access may be paid/restricted. Never bypass restrictions. Label X coverage unavailable when no permitted source exists.

## Adapter architecture
- One adapter per provider; keep provider-specific response parsing outside domain logic.
- Normalize tokens into a stable schema: chainId, tokenAddress, name, symbol, logo, priceUsd, change24h, liquidityUsd, volume24h, marketCapUsd, pool, pairAddress, pairCreatedAt, source, observedAt, dataState.
- Preserve the pool/pair identity. A token sent to mobile must include the correct pool when chartable.
- Normalize decimals and nulls safely. Missing provider fields remain null; never infer fake values.
- Deduplicate by chain + token mint/address + pool identity as appropriate.
- Keep source URLs and observed timestamps.

## Reliability
- Add bounded timeouts, concurrency, retries with exponential backoff + jitter, per-provider rate limiting, and TTL caches.
- Do not retry 4xx auth/rate-limit failures blindly.
- Add circuit-breaker or cooldown behavior for failing providers.
- Expose provider health with last success, last error, latency, cache age, and coverage.
- A configured key is not proof of successful provider connectivity.
- Return partial results with per-source errors when one source fails.
- Distinguish LIVE, CACHED, DELAYED, and UNAVAILABLE consistently.
- Keep requests bounded and avoid hammering public RPC endpoints.

## Market and chart integrity
- Use real pair/pool data only.
- Use real OHLCV from documented historical endpoints. If no valid candles exist, return unavailable.
- Do not synthesize 1m candles from spot prices.
- Respect supported-chain allowlists.
- Add deterministic tests using fixture payloads; no network in unit tests.
