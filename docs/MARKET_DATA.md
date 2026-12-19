# Market data layer

Code: `backend/app/market/`. Tests: `backend/tests/test_market.py`.

## Principles

- Every value comes from a provider. A missing value is `null`, never `0` and never invented.
- A provider failure is reported in `providerErrors`, never hidden.
- The data state is derived from the **age of the data**, not from where it was served.

## Data states

| State | Age of the data | Items returned |
|---|---|---|
| `LIVE` | up to 45 s | yes |
| `CACHED` | 45 s – 5 min | yes, with a notice if the refresh failed |
| `DELAYED` | 5 min – 1 h | yes, with a notice |
| `UNAVAILABLE` | older than 1 h, or no provider reachable | **no** (empty list) |

Thresholds live in `app/market/status.py`.

## Endpoints

All require an active trial or paid subscription (enforced in `app/main.py::_market_access`).
Set `MARKET_PUBLIC=1` only on demo deployments.

- `GET /market/status`: provider configuration, last success/error, cached token count.
- `GET /market/sections/{gainers|losers|new|trending|discovery}`
  Query: `chain` (default `all`), `limit` (1–100), `min_liquidity`, `min_volume24h`,
  and for `new`: `max_age_hours`; for `discovery`: `q`, `sort`
  (`liquidity|volume24h|marketCap|change24h|age`), `max_mcap`.
- `GET /market/search?q=…&chain=…&limit=…`

Response envelope:

```json
{
  "ok": true, "status": "LIVE", "section": "gainers", "count": 12,
  "items": [ { "chainId": "solana", "tokenAddress": "…", "symbol": "…", "name": "…", "logo": "…",
               "priceUsd": 0.0123, "change": {"m5": null, "h1": 1.2, "h6": 4.0, "h24": 31.5},
               "volume": {"h1": 1000, "h24": 90000}, "liquidityUsd": 45000, "marketCap": null, "fdv": 1200000,
               "pairAddress": "…", "pairCreatedAt": 1800000000000, "ageMinutes": 55.2,
               "source": "dexscreener", "lastUpdated": "2026-12-19T21:00:00+00:00" } ],
  "sources": ["dexscreener"], "fetchedAt": "…", "ageSeconds": 12,
  "providerErrors": {}, "notice": null, "rankBasis": "24h price change, highest first"
}
```

Ranking rules (`app/market/sections.py`): gainers/losers by 24 h change; new launches by real pair
creation time (tokens with unknown age are excluded, not guessed); trending by 1 h traded volume;
discovery by the chosen sort key. Floors on liquidity/volume keep dust pools out.

## Providers

| Provider | Key | Status |
|---|---|---|
| DexScreener | none | Implemented; unit-tested against mocked responses. Not yet exercised live from CI. |
| Birdeye | `BIRDEYE_API_KEY` | Implemented from public docs; **unverified without a key**. Feeds your tier does not allow are reported in `providerErrors`. |

### Replacing or adding a provider

1. Subclass `MarketProvider` (`providers/base.py`); implement `configured()` and `universe()`
   returning `(tokens, errors)` of normalised tokens (see `normalize.py`); raise `ProviderError`
   if no real data could be retrieved. Implement `search()` and set `supports_search = True` if supported.
2. Register it in `factory.build_default_service()`.

No other code changes are needed.

## Not yet built (this layer)

- WebSocket streaming (REST polling with a 30 s cache today).
- Per-user watchlists (need DB tables + endpoints).
- Holder counts and token safety data (Phase 3).
- Candlesticks: the existing `/crawler/chart/...` endpoint serves real GeckoTerminal OHLCV;
  the in-app chart component is Phase 2.
