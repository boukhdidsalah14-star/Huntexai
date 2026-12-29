# HUNTX AI — Agent Operating Rules

Read this file before changing the project. Also read the relevant skill under `.claude/skills/`.

## Product direction
HUNTX AI is a premium, mobile-first memecoin research and intelligence product. Its core is independently operating research crawlers, honest market data, evidence-based analysis, and a futuristic assistant.

## Non-negotiable safety
- Work on a feature branch; never force-push, rewrite history, or commit directly to `main`.
- Preserve the original spider crawler in `web/spider-crawler.html` and keep `mobile/crawlerHtml.js` synchronized with `mobile/scripts/sync-crawler.js`.
- Preserve existing working flows unless a verified defect requires a minimal fix.
- Never fabricate tokens, OHLCV candles, liquidity, volume, wallets, trends, signals, performance, crawler activity, testimonials, or user counts.
- Clearly distinguish LIVE, CACHED, DELAYED, and UNAVAILABLE data. Include source and observation time wherever applicable.
- Never claim a provider is connected based only on an environment variable being present. Test reachability safely.
- Respect provider documentation, terms, rate limits, robots rules, and access restrictions. No scraping behind logins/paywalls and no bypassing anti-bot controls.
- Monthly third-party API budget is USD $0. Do not add paid APIs, paid endpoints, subscriptions, or credit-card requirements. Free keys may be used only when the free tier is genuinely usable and optional; document limits.
- Never expose secrets to the client or commit them. Use environment variables and server-side adapters.
- Do not enable wallet signing, real-money trading, private-key handling, or unattended trading as part of the research-platform redesign. Existing legacy code must be treated as dormant and must not be newly surfaced or activated.
- Do not change authentication, trial duration, payment destination, entitlements, or subscription logic without an explicit request.
- Do not deploy, merge to main, or change production settings without explicit approval.

## Engineering workflow
1. Inspect the actual code and tests before planning changes.
2. Trace data end-to-end: provider -> adapter -> normalization -> persistence/cache -> API -> mobile screen.
3. Implement one coherent vertical slice at a time; avoid mock-only UI and placeholder success states.
4. Add deterministic tests for parsing, normalization, errors, cache expiry, rate limiting, and UI contracts.
5. Run the available CI workflows. Report commands, actual results, and anything not testable.
6. Keep changes small enough to review and reversible. Do not call work complete without evidence.

## Existing architecture
- Expo React Native application: `mobile/`
- FastAPI backend: `backend/`
- Public web pages and original crawler: `web/`
- CI workflows: `.github/workflows/`
- Shared app palette/helpers: `mobile/theme.js`
- Original crawler source of truth: `web/spider-crawler.html`
