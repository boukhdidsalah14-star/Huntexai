# HUNTX AI — API and Data Provider Matrix

This matrix describes the repository implementation as inspected on 2026-12-28. It is not a guarantee that an upstream service is reachable at this moment. A successful HTTP response, not the presence of an environment variable, is required before the UI may label a provider live.

## Zero-budget policy

The intended third-party API budget is USD $0/month. Do not add paid endpoints, subscriptions, or credit-card requirements. Public/free access remains subject to provider terms, quotas, attribution rules, and changes by the provider. If a free tier stops being usable, show the source as unavailable rather than silently switching to a paid tier.

| Provider / source | Current repository use | Credential | Cost policy / caveat |
|---|---|---|---|
| DexScreener public API | Market scan, pair search, token enrichment, public pool quotes | No key in current crawler implementation | Public endpoints; apply bounded concurrency/cache and respect current documented limits/terms. |
| GeckoTerminal public API | New/trending pools, pool search, OHLCV chart data, public pool trades | No key in current implementation | Public API can be rate-limited; no guarantee of complete chain-wide coverage or historical candles for every pool. |
| Solana public RPC | Public wallet/token inspection | Falls back to shared public endpoints; optional `SOLANA_RPC_URL` | Shared RPC is best-effort and rate-limited. Do not treat it as a production SLA. |
| Official X API | Recent public post search via `/crawler/x-search` | `X_BEARER_TOKEN` | Access tier and quotas are controlled by X and may require payment. Do not bypass access controls. If no authorised access exists, report X search unavailable. |
| GoPlus Security API | Read-only Ethereum and BNB Chain token contract, trading and top-holder screening via `/intelligence/token/{chain}/{address}` | No key attempted by default; optional `GOPLUS_API_TOKEN` if the provider requires bearer authentication | Provider documentation states free access at 30 calls/minute. HUNTX applies a local per-process cap and 60-second token cache. Missing fields remain unverified; this is not a security audit or proof of safety. |
| Web search | Existing web-search module | Optional `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` | Without configuration, repository docs describe limited Wikipedia/Hacker News fallback coverage. This is not comprehensive social search. |
| OpenAI API | Hosted free-form AI chat path | `OPENAI_API_KEY` | Not guaranteed to be free. It is not acceptable as a required dependency under the $0/month policy. Keep text fallback honest and document that hosted AI generation is unavailable until a no-cost provider is explicitly configured. |
| Public RSS feeds | Independent RSS Trend Radar | None | Limited public article coverage; article repetition is not proof of virality or investment quality. Feed availability can change. |
| Google News RSS | Dedicated Trend-to-Memecoin subject search | None | Query-specific public news results; coverage and ranking are controlled by Google News and are not full social coverage. |
| Wikipedia API | Background/story lookup for Trend-to-Memecoin search | None | Encyclopedia search snippets provide background context, not proof that a subject is trending today. |
| Hacker News Algolia | Public community discussion search for Trend-to-Memecoin search | None | Technology-community coverage only; not representative of all social platforms. |
| Bluesky public AppView search | Public social-post search for Trend-to-Memecoin discovery | None | Public Bluesky search only; not a complete measure of all social activity or virality. |
| CoinGecko Demo / CoinPaprika | Not currently wired into the active crawler implementation inspected for this branch | Provider-dependent | Do not claim these are integrated. Consider only after checking current free-tier terms, limits, and coverage; no paid upgrade. |

## Current endpoints

- `GET /crawler/scan`: multi-source market discovery. The response carries `dataState`, `scannedAt`, `sourceErrors`, and network coverage.
- `GET /crawler/search`: public token/pool search across DexScreener and GeckoTerminal.
- `GET /crawler/new-launches`: filters real pools by reported pool creation time; no timestamp means no new-launch classification.
- `GET /crawler/chart/{chain_id}/{pool_address}`: real GeckoTerminal OHLCV only; no synthetic candles.
- `GET /crawler/x-search`: official X recent-search API only; unavailable without authorised bearer-token access.
- `GET /wallet/solana/{address}`: public read-only Solana wallet inspection.
- `GET /intelligence/token/{mint}`: Solana token danger report with public mint/holder evidence.
- `GET /intelligence/token/{chain}/{address}`: read-only GoPlus contract/trading/holder screening for Ethereum (chain ID 1) and BNB Smart Chain (chain ID 56).
- `GET /crawler/wallet-activity/{network}/{pool_address}`: public pool-trade observations; not complete wallet PnL.
- `GET /intelligence/trends`: public RSS trend candidates with article links and timestamps.\n- `GET /intelligence/memecoin-search?q=...`: dedicated query-specific Trend-to-Memecoin crawler using Google News RSS, Wikipedia and Hacker News; returns background, evidence, timestamped results, momentum indicators and creative coin concepts only when current news/discussion evidence exists.
- `GET /integrations/status`: safe credential-presence summary. Add `?probe=true` for short, unauthenticated reachability checks against the public DexScreener token-profile endpoint and GeckoTerminal Solana network endpoint. These checks do not validate X/OpenAI credentials, quotas, complete endpoint coverage, or data freshness.

## Required provider adapter behaviour

Every adapter must expose:
- provider ID and endpoint family;
- last successful request and observed time;
- bounded timeout and response size;
- retry/backoff policy that does not hammer rate-limited providers;
- TTL cache age and whether a result is cached;
- per-provider error state;
- supported network/coverage declaration;
- source URL/provenance on returned records.

Data states:
- `LIVE`: a fresh verified upstream response.
- `CACHED`: a prior verified response inside the configured TTL.
- `DELAYED`: previously verified data is being returned because a fresh request failed.
- `UNAVAILABLE`: no verified data is available.

Never fabricate missing values, token logos, candles, trends, wallet histories, or signals. Never infer a successful connection from a configuration flag alone.
