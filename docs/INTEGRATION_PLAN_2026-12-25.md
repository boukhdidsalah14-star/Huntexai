# Integration plan: candidate to `main` (2026-12-25)

Nothing here has been merged or deployed. Each step under "Merge" needs the owner's approval.

## Position

- `main` (`a75bb23`) is an ancestor of `integration/huntx-release-candidate`. It was 272 commits behind at `4688b48`, 275 at `5b7b816`, and 0 ahead, so there are no `main`-only changes to lose and no conflicts with `main`.
- All changes against `main`: 91 files at `5b7b816`. No API route and no table or column is removed.

## PR map

| PR | Head | Base | Commits | Content |
|----|------|------|---------|---------|
| none | stage2/product-build | main | 5 | Backend: market providers, launch scoring, payments, push, assistant, paper trading; emergency stop and audit log tables |
| 2 | continue/2026-12-20-stage3 | stage2 | 30 | Backend market/crawler, mobile |
| 3 | command-center | #2 | 21 | Command Center: backend and mobile |
| 4 | step3-solana-data | #3 | 26 | Wallet data, portfolio table, mobile |
| 5 | step4 | #4 | 21 | Biometric lock, push registration, CI |
| 6 | step5 | #5 | 8 | Backend security and rate limits |
| 7 | step6 | #6 | 31 | Token danger scanner, intelligence, mobile |
| 8 | step7 | #7 | 64 | Solana/EVM trading, 1% fee ledger, billing, alerts, AI chat, 16 tables, mobile, web |
| 9 | finish/release-blockers | #8 | 35 | Trial signal scheduler and table, Android release. Lacks the 2 newest step7 commits (#13 has them) |
| 13 | integration/release-candidate | #9 | 36+ | Spider Wallet, navigation, mobile, CI. Contains everything above |

Not in the candidate:

| Source | State | Note |
|---|---|---|
| #1 ci/phantom-sdk-expo52 (3 commits) | open | Old risk-limit editor on an older `App.js`; conflicts. Proposed: close after owner review |
| phase1-foundation (4 commits, no PR) | unmerged | Second market-data layer and `App.js` split; conflicts with the candidate. Do not merge |
| #11 redesign (2 commits) | closed | Older UI variant; its quick-prompt additions are not in the candidate |
| #12 full-screen redesign (1 commit) | closed | Navigation elements are present in the candidate |

#10 is closed and its commits are contained in the candidate.

## Merge (proposed order)

Do not merge #2 to #9 one by one. Their bases are other branches, so those merges never reach `main`.

1. Owner: turn off Render auto-deploy for `huntx-ai-api`. The service tracks `main`, so a merge can otherwise deploy at once.
2. Owner: take a Neon backup or branch. Migrations run when the new backend starts.
3. Confirm all four CI jobs pass on the final candidate commit.
4. Change the base of #13 to `main`, mark it ready, and merge with a merge commit (no squash).
5. Close #2 to #9. Keep the branches until production is verified.

## What breaks if merged and deployed now

1. `/crawler/*` and `/wallet/*` need a signed-in account with an active trial or subscription. `main` leaves most of them open. App builds made from `main` call them without a token and will get 401. Release the new app before, or with, the backend.
2. Saved risk limits are ignored until the user saves them again (`risk_policies.user_configured` is NULL on old rows). Buying stays blocked until then. The app re-uploads limits it has stored on the device.
3. Solana trading returns 503 without `JUPITER_API_KEY` (`main` works without it).
4. Solana SELL returns 503 until the fee wallet's wrapped-SOL token account exists.
5. Behind Render's proxy all users may share one rate limit (120/min, trading 20/min). Set `TRUSTED_PROXY_HOPS` after checking real headers.

## Backend difference

- Routes: 28 on `main`, 97 in the candidate, none removed. All `/wallet`, `/crawler`, `/me` and other API paths the app calls exist in the candidate.
- Database: 25 new tables; new columns `risk_policies.user_configured` and `trade_intents.execution_signature` (with a unique index). Additive, applied at startup. The previous backend can run on the upgraded schema.
- Python: FastAPI 0.115.12 to 0.168.4, PyJWT 2.10.1 to 2.15.1, new `solders`. Docker stays on Python 3.12.
- Mobile: new `expo-speech`, `expo-speech-recognition`, `expo-local-authentication`; microphone and Face ID permissions.

## Services and variables

| Need | Variables |
|---|---|
| Required | `DATABASE_URL`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` |
| Solana trading | `SOLANA_RPC_URL`, `JUPITER_API_KEY` |
| Fee recipients (defaults are in `chain_config.py`; verify ownership) | `HUNTX_FEE_RECIPIENT_SOLANA`, `HUNTX_FEE_RECIPIENT_ETHEREUM`, `HUNTX_FEE_RECIPIENT_BSC` |
| Ethereum / BSC | `ZEROX_API_KEY`, `ETHEREUM_RPC_URL`, `BSC_RPC_URL` |
| Subscriptions | `PAYMENT_WALLET_ADDRESS`, `PLAN_PRICE_USDC`, `PLAN_DAYS`, `PAYMENT_WEBHOOK_SECRET` |
| Scheduled alerts | `CRON_SECRET` (server and GitHub), repo variable `ALERTS_SCHEDULER_ENABLED` |
| AI and search | `OPENAI_API_KEY`, `OPENAI_MODEL`, `X_BEARER_TOKEN`, `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL` |
| Proxy | `TRUSTED_PROXY_HOPS` |
| Owner reports | `HUNTX_OWNER_USER_IDS` |
| App build | `PHANTOM_SDK_KEY`, `EAS_PROJECT_ID`, Android keystore secrets, Apple signing |

## Rollback

Redeploy `a75bb23`. Leave the new tables and columns in place.

## Not verified

Production's deployed commit, effective environment variables and database contents; any live provider; any real device; any real transaction.
