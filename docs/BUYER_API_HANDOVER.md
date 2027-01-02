# HUNTX AI — integrations and operator handover

## Current product boundary

HUNTX is being prepared as an owner-operated research and intelligence service, not a one-time software sale. The launch scope is the approved purple mobile UI, original Spider Crawler, independent research crawlers, multichain market discovery, Rug Shield, evidence-based signals, Vexor research assistant, account access and a 48-hour trial.

Public wallet-address research is read-only. Spider Wallet, Phantom/connected wallets, wallet creation/import, transfers, swaps, signing, automated trading and payment checkout are deferred. Keep wallet/trading controls disabled or marked **Launching soon**. Do not configure real-money execution or accept customer payments as part of this launch.

## Public/free data sources

- DEX Screener and GeckoTerminal public endpoints provide token/pair and pool discovery where supported. They have rate limits and provider availability can change.
- Public Solana RPC and public EVM RPC endpoints may be used for development and limited research only; shared endpoints are not a production reliability guarantee.
- Trend discovery uses limited public sources such as RSS/news feeds, Wikipedia, Hacker News and Bluesky. It is not exhaustive web/social coverage and must not claim a trend is viral without repeated current evidence.
- Public wallet research may return partial data when an indexer is unavailable. Clearly label the source and missing coverage.
- GoPlus provides read-only EVM token security checks where its endpoint is reachable. A missing response or missing evidence is unverified, not safe.

## Account-based or optional integrations

| Credential / setup | Purpose | Launch handling |
|---|---|---|
| `X_BEARER_TOKEN` | Official X API search | Optional; X search must show unavailable when access/quota is missing. |
| `OPENAI_API_KEY` and optionally `OPENAI_MODEL` | Hosted Vexor AI responses | Optional for initial free-data testing; without it, disclose non-AI fallback behavior. |
| `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` | Broader web search | Optional; public fallback coverage is limited. |
| `SOLANA_RPC_URL` | Dedicated Solana reads/verification | Recommended before higher-volume production use; do not enable trading. |
| `ETHPLORER_API_KEY` | Higher-quota EVM wallet indexing | Optional; without it, use available public fallback and label partial results. |
| `GOPLUS_API_TOKEN` | Optional GoPlus access | Optional if public endpoint works; show provider uncertainty honestly. |
| `BIRDEYE_API_KEY` | Additional market enrichment | Optional. |
| `JUPITER_API_KEY` | Higher Jupiter API limits | Not required for current research-only release; wallet/swap functionality is deferred. |
| EAS project plus FCM/APNs credentials | Remote push notifications | Defer until configured and tested on real devices. |
| `TRON_PAYMENT_ADDRESS`, `USDT_PLAN_PRICE` | Future USDT TRC-20 billing | Do not configure or enable checkout yet. |
| Turnkey credentials and worker setup | Future delegated signing/auto-trading | Do not configure or enable; separate security review required. |

Never put secrets in Git, mobile app code, screenshots or chat. Store server credentials only in the hosting provider's secret manager. A variable being present does not prove the key is valid or the provider is reachable.

## Trial and subscription model

The planned free trial is 48 hours and allows up to two qualified, evidence-backed signals per local day when fresh evidence qualifies. No signal should be forced to meet a quota. The planned premium entitlement is up to 20 qualified signals per day. Payment checkout and paid subscription activation are deferred until the owner chooses a provider, confirms legal/payment eligibility, configures merchant details and completes end-to-end tests.

## Vexor AI

The mobile assistant is read-only and must not execute trades. Hosted model responses require an owner-controlled `OPENAI_API_KEY` on the backend. ChatGPT subscriptions do not include API usage. Without a working hosted provider, the app must clearly identify built-in fallback responses as non-AI. Voice input/output also depends on device permissions and speech-service availability.

## Operational requirements before public launch

1. Verify the current `main` commit is the commit actually deployed to Render.
2. Check `/health`, then run real non-destructive requests against crawler, search, market, chart, wallet-research and security endpoints.
3. Record source timestamps, provider errors and whether each response is LIVE, CACHED, PARTIAL or UNAVAILABLE.
4. Run backend and mobile CI; test Android on a physical device and arrange iOS signing/device tests separately.
5. Add monitoring, error alerts, database backups and a tested restore procedure.
6. Publish terms, privacy policy, risk disclosures, support contact and accurate plan/pricing information.
7. Run a limited beta and monitor retention, provider quotas, trial conversion and support issues.

## Deferred features — do not market as live

- Spider Wallet / connected wallets / Phantom integrations.
- Manual signing, transfers, swaps and portfolio synchronization.
- Automated trading and the separate Solana worker.
- Subscription checkout, merchant billing and payment verification.
- Remote push delivery until EAS/FCM/APNs and real-device tests pass.

Signals and security scores are research aids, not guarantees, financial advice, personalised recommendations or independent contract audits. Never fabricate data or present simulated execution as an on-chain transaction.
