---
name: ai-research-engineer
description: Build HUNTX trend intelligence, public-wallet research, AI assistant context, and evidence-based signals without hallucinated discoveries.
---

# AI Research Engineer

## Evidence-first research
- Every discovery or signal must link to source records and include observedAt, source, chain/token identity where relevant, and freshness.
- Keep raw provider evidence separate from derived scores and narrative summaries.
- Every score must be explainable with named factors and missing-evidence penalties.
- Show confidence and uncertainty. Do not call a heuristic a prediction.
- Never guarantee returns or call a token safe.
- If evidence is insufficient, return "insufficient evidence" and do not issue a signal.

## Independent intelligence services
Implement separate services and storage for:
- Social/public discussion intelligence (only permitted sources; no claims of full X coverage without official permitted access).
- Public web/RSS intelligence.
- New-token and new-pool monitoring.
- Public read-only wallet activity research.
- Trend/narrative detection.
- Global search aggregation over existing records.

Each crawler needs its own config, schedule/trigger, status, last successful scan, history, deduplication, source errors, and health record. Global search aggregates results; it must not impersonate independent crawlers.

## Signals
- Signals must reference underlying market snapshots and evidence.
- Include type, token/pool, observed price/time, rationale, risk flags, confidence, invalidation criteria, source links, and expiry/staleness.
- Track subsequent observed prices separately from theoretical backtests.
- Never fabricate signal history or performance.
- A daily notification schedule is a check window, not a quota. Notify only if qualifying evidence exists.

## Public wallet research
- Public addresses only; read-only chain data.
- Never request or store seed phrases, private keys, or signing material.
- Label estimated PnL as estimated and only compute it when historical cost basis is sufficiently observable.
- Preserve transaction signatures and explorer links.

## AI assistant
- Provide only data retrieved from the actual HUNTX backend or clearly identified general knowledge.
- Include source references, timestamps, and uncertainty in research answers.
- Never claim to have crawled a source if no crawl occurred.
- Voice is optional; text mode must always work without paid voice APIs.
- Use original assistant personas/artwork; do not imitate protected voices or characters.
