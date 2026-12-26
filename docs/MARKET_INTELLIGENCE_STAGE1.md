# HUNTX AI — Market Intelligence (Stage 1)

## Scope
This integration powers the existing HUNTX market screen and original spider crawler. It does not replace or modify the crawler's visual design.

## Supported chains
Market Intelligence is restricted to **Ethereum mainnet** and **Solana**. Ethereum is normalized to the DexScreener chain ID `ethereum` and GeckoTerminal network slug `eth`; Solana uses `solana` on both providers. Ethereum L2s and all other networks are intentionally excluded.

The scanner requests newest and trending pools for both supported networks on every scan. Broad DexScreener profile, boost, keyword and pair-search feeds are filtered before tokens are admitted to the market result. Exact-token enrichment is then requested only for supported-chain token addresses. Cross-provider search applies the same allowlist, and chart endpoints reject unsupported chain identifiers. The API reports the supported chain list and network coverage explicitly.

## Live sources
- DexScreener public token profiles, boosts, broad memecoin pair search, and exact-token pair enrichment, filtered to Ethereum and Solana.
- GeckoTerminal newest-pool and trending-pool feeds for Ethereum and Solana, plus pool OHLCV history.
- Optional Birdeye trending provider when `BIRDEYE_API_KEY` is configured; it is not used to expand the supported-chain allowlist.

## Mobile market sections
- **Gainers:** positive reported 24-hour price change and at least $5,000 reported liquidity, ranked highest first.
- **Losers:** negative reported 24-hour price change and at least $5,000 reported liquidity, ranked lowest first.
- **New:** pools with a reported creation timestamp within the last 24 hours, newest first.
- **Trending:** tokens with reported 24-hour volume, ranked by volume.
- **Discovery:** all returned tokens ranked by HUNTX's evidence-based heuristic opportunity score.
- **Scan:** refreshes the multi-source discovery feed. Search uses the crawler's cross-provider token search.

The app sorts the full returned set before taking the top 30 bubbles, so the best movers are not discarded by an earlier slice.

## Token and chart data
Token rows retain chain ID, token mint, pool/pair address, price, 24-hour change, liquidity, volume, market cap, logo, pool age, source references, and HUNTX evidence/risk flags where providers return them. Missing values remain missing; the UI must not manufacture prices, logos, age, volume, or liquidity.

The chart endpoint supports real GeckoTerminal OHLCV at 1m, 5m, 15m, 30m, 1h, 4h, 12h, and 1d intervals. No external chart embed is used. The app shows real candles only and explains when history is unavailable.

## Data-state contract
- `LIVE`: a fresh upstream response.
- `CACHED`: a recent cached response.
- `DELAYED`: the last verified candle history returned after a live provider failure.
- `UNAVAILABLE`: no verified data is available; the UI must show an empty/unavailable state.

The scanner exposes provider counts, errors, scan timestamp, and network coverage. The crawler rotates through a bounded sample of supported networks to control latency and provider load; the UI reports sampled versus discovered network counts. This is not a guarantee of exhaustive chain-wide token coverage.

## Authentication and entitlement
Mobile scanner, token search, and chart requests use the authenticated API helper and bearer token. Backend crawler and wallet routes are protected by the standard entitlement dependency. The app's periodic scanner does not run until a valid session token and standard entitlement are available.

## Operational caveats
- Public endpoints may rate-limit, time out, or omit tokens and fields.
- Birdeye is optional and unavailable until its key is configured.
- Provider data is discovery information, not a contract audit, safety certification, or investment recommendation.
- No real-time data provider can guarantee a complete list of every memecoin or every pool across all chains.
