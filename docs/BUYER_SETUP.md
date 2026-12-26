# Buyer setup

You use your own accounts. Keys go in your hosting and build settings, never in Git or chat.

## Do this first: fee wallets
Set `HUNTX_FEE_RECIPIENT_SOLANA`, `HUNTX_FEE_RECIPIENT_ETHEREUM` and `HUNTX_FEE_RECIPIENT_BSC` to your own addresses.
**Trading on a chain stays off until its fee wallet is set.** The same variables are needed to run the backend tests.
Create the wrapped-SOL token account for your Solana fee wallet; selling is disabled without it.

## Server (Render or any Docker host; `backend/Dockerfile`)
Set the variables, then run `python scripts/check_setup.py` to see what is missing. Details: `ENVIRONMENT.md`.

| You need | Variables |
| --- | --- |
| PostgreSQL (e.g. Neon) | `DATABASE_URL` |
| Neon Auth | `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL`, `NEON_API_KEY`, `NEON_PROJECT_ID`, `NEON_BRANCH_ID` |
| Solana RPC and Jupiter | `SOLANA_RPC_URL`, `JUPITER_API_KEY` |
| 0x and trace-capable RPCs | `ZEROX_API_KEY`, `ETHEREUM_RPC_URL`, `BSC_RPC_URL` |
| Turnkey | `TURNKEY_API_PUBLIC_KEY`, `TURNKEY_API_PRIVATE_KEY`, `TURNKEY_ORGANIZATION_ID` |
| Scheduler | `CRON_SECRET` |
| Optional | `OPENAI_API_KEY`, `OPENAI_MODEL`, `X_BEARER_TOKEN`, `BRAVE_SEARCH_API_KEY` or `SEARXNG_URL`, `BIRDEYE_API_KEY` |
| Subscriptions | `PAYMENT_WALLET_ADDRESS`, `PLAN_PRICE_USDC`, `PLAN_DAYS`, `PAYMENT_WEBHOOK_SECRET` |

Leave `AUTO_TRADING_ENABLED` and `SPIDER_WALLET_CREATION_ENABLED` unset until you have tested them (see `FEATURE_STATUS.md`).
Automatic trading also needs an always-on worker: `python -m app.auto_worker`.
Before enabling it, run `python scripts/check_sell_quote.py TOKEN_MINT WALLET_ADDRESS` with a wallet that does not hold the token.

## Spider Wallet recovery page
Build `web/recovery` with `TURNKEY_ORGANIZATION_ID`, `TURNKEY_AUTH_PROXY_CONFIG_ID` and `SOLANA_RPC_URL` set (the RPC address is visible to anyone who opens the page, so use a key limited to that site).
Host `dist/` over HTTPS and set `SPIDER_WALLET_RECOVERY_URL` on the server. Until it is set, the app tells users not to add funds.

## App builds
In GitHub repository settings:
- Variables: `API_URL` (your server), `SIGN_IN_URL` (your hosted `auth.html`), `EAS_PROJECT_ID`.
- Secrets: `PHANTOM_SDK_KEY`, `ANDROID_KEYSTORE_BASE64` and the keystore passwords named in `.github/workflows/android-apk.yml`.

If `API_URL` or `SIGN_IN_URL` is unset, the app uses the seller's servers. Change the app name and the IDs `ai.huntx.mobile` in `mobile/app.json` if you rebrand.
Push needs Firebase (Android) and Apple push credentials in Expo. App Store release needs an Apple developer account.

## Web pages and scheduler
`python3 scripts/set_deployment.py --api https://YOUR-API --auth https://YOUR-NEON-AUTH-URL`
