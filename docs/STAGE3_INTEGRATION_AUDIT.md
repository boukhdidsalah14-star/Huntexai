# HUNTX AI Stage 3 integration audit

Date: 2026-12-20

## Scope

Read-only comparison of `stage2/product-build` and `phase1-foundation`.
The continuation branch is based on `stage2/product-build`. No application
source files have been merged or modified by this audit.

## Branch facts

- Both feature branches diverged from `main` at `a75bb2399c0ad64534eceafd74bcb2b444a5306e`.
- `stage2/product-build` is 5 commits ahead of main.
- `phase1-foundation` is 4 commits ahead of main.
- They are divergent; neither is an ancestor of the other.
- Stage 2 contains the newer backend trading, assistant, billing, launch and push work.
- Phase 1 contains the mobile extraction work and a more modular market-data package.

## Important overlap and integration risks

### `backend/app/main.py`

Both branches modify this file. Stage 2 adds trading emergency-stop/audit models and routes,
assistant, billing, launch, push and other endpoints. Phase 1 adds its own rate-limit
middleware and market router setup. A blind file replacement would lose functionality.

**Plan:** retain Stage 2's application models and route registrations, then explicitly
integrate the Phase 1 market service/router and rate-limit behavior. Verify route prefixes,
dependency injection, imports and middleware order. Avoid registering duplicate market routes.

### Market data

Stage 2 adds `backend/app/market/providers.py` and a simple `/market/{gainers|losers|new|trending}`
route layer. Phase 1 adds a modular package containing provider adapters, normalization,
cache, status classification, section ranking, factory, service and router.

**Plan:** use the Phase 1 modular architecture as the candidate canonical layer only after
checking provider capabilities and endpoint compatibility. Port any Stage 2-only provider
behavior or response contract into it. Keep one provider registry, one cache and one set of
market routes. Preserve honest LIVE/CACHED/DELAYED/UNAVAILABLE labels and timestamps.

### Rate limiting

Both branches add `backend/app/ratelimit.py`, but with different interfaces:
Phase 1 uses `RouteLimits` and a custom middleware in `main.py`; Stage 2 uses
`RateLimitMiddleware`.

**Plan:** compare both implementations and choose one middleware architecture. Do not
import both or accidentally double-limit requests. Preserve configurable per-route limits
and safe client-IP handling.

### Mobile

Phase 1's `mobile/App.js` imports `config.js`, `constants.js`, `styles.js`,
`BrandLogo`, `SpiderRadar` and `StartupErrorBoundary`. It also adds spider components.
However, `App.js` remains the main large application component; this is a partial extraction,
not a completed screen-by-screen refactor.

**Plan:** port the small, isolated Phase 1 mobile files and App.js changes as a coherent set.
Check that the imports and component props match. Keep Stage 2's newer features and API calls.
Do not replace Stage 2 App.js wholesale with Phase 1 App.js. Refactor screen-by-screen after
the combined app has a dependency-enabled baseline.

### Other Phase 1 additions

Review and selectively port:
- `backend/.env.example`
- `backend/render.yaml`
- `backend/tests/test_market.py`
- `backend/tests/test_ratelimit.py`
- `docs/MARKET_DATA.md`
- `docs/PROGRESS.md`

Check environment variable names and Render configuration against Stage 2 before adopting.

## Verification status

No backend or mobile test suite was run as part of this audit. The previous workspace report
states package installation was blocked. Do not treat commit messages or previously reported
test counts as a fresh test result.

## Safe next steps

1. Fetch and inspect all overlapping source files and the exact commit diffs.
2. Integrate isolated files first on this continuation branch.
3. Resolve `main.py`, market and rate-limit overlaps deliberately.
4. Keep all Stage 2 trading safety, emergency stop, audit, assistant, billing, launch and push
   functionality.
5. Run Python tests and mobile checks in an environment with dependencies installed.
6. Run a Metro bundle and Android build before considering a merge or deployment.
7. Keep `main` unchanged until a reviewed PR passes CI and receives explicit approval.

## Current branch

`continue/2026-12-20-stage3` (based on `stage2/product-build`).
