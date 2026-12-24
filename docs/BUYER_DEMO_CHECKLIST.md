# HUNTX AI — buyer demonstration checklist

This checklist is for a truthful product demonstration. It separates a working code path from a provider account that the purchaser must connect.

## 1. Before showing the app

- Use the latest verified Android APK or iOS build artifact. Do not present an unfinished CI run as a release.
- Confirm which Git commit is running on the demo backend. The Render production service currently tracks `main`; a branch is not live until an approved deploy is completed.
- Do not use mock token data, fabricated wallet activity, fake trade confirmations or simulated API status badges.
- Keep all private API keys, wallet secrets and merchant credentials out of the demo.

## 2. Crawler demonstration

1. Open the HUNTX app and show the existing spider crawler screen.
2. Search for a real token or market keyword.
3. On the backend, request `GET /crawler/scan?limit=60`.
4. Confirm the response includes:
   - `dataState: "LIVE"` (or explicitly disclose if it says `CACHED` or `UNAVAILABLE`);
   - non-empty `tokens` with token symbol/address and market fields where supplied;
   - a recent `scannedAt` timestamp;
   - `sourceCount` and the `sourceErrors` object.
5. Open one result and show its source list, market snapshot, pair link and any available logo/social metadata.
6. Explain that public feeds may be rate-limited and that discovery coverage is not exhaustive.

Useful endpoints (replace the host with the currently deployed backend):
- `/crawler/status`
- `/crawler/scan?limit=60`
- `/crawler/search?q=pepe`
- `/integrations/status`

Important: `/crawler/status` only describes the crawler configuration. A real scan response is the evidence that data was retrieved. `/integrations/status` only reports whether environment variables are present; it does not prove a key is valid or a provider is reachable.

## 3. What to demonstrate

- **Crawler:** live token discovery and source errors/timestamps.
- **Market intelligence:** token search and available price, liquidity, volume and pair data.
- **Wallet research:** use a public address only; never enter a seed phrase or private key.
- **Spider visualization:** show the original embedded crawler receiving actual discovery records, not only its animation.
- **Command Center:** show text/voice UI and disclose whether hosted AI is configured; built-in command routing is not the same as an OpenAI-powered free-form assistant.
- **Signals:** show only signals actually generated and saved by the current backend; disclose any provider/data limitations.
- **Spider Wallet:** show local keypair creation, public receive address, live SOL balance lookup and device-authenticated offline backup. Clearly disclose that sending, swapping, token valuations, transaction history, import/recovery and unattended execution are not implemented; do not fund it or present it as production-ready.
- **Trading:** show user-controlled risk settings, emergency stop and manual wallet approval. Solana uses Phantom SDK; ETH/BNB currently use a wallet-browser signing handoff. Native EVM WalletConnect and unattended trading are not yet implemented.
- **Notifications:** the finishing branch includes scheduled premium signal pushes and trial pushes at 10:00/19:00 in each trial user's saved local timezone. The 15-minute scheduler requires CRON_SECRET in Render and GitHub plus ALERTS_SCHEDULER_ENABLED=true on the default branch. Demonstrate remote delivery only after buyer-owned EAS/FCM/APNs setup and real-device testing; otherwise disclose that only local/fallback behavior has been verified.
- **Billing:** show the invoice/status screens only as a coded flow until merchant configuration and a real end-to-end USDC payment test pass.

## 4. Buyer API handover

The purchaser should replace or add credentials under their own provider accounts and in their own hosting environment. See `docs/BUYER_API_HANDOVER.md` and `docs/ENVIRONMENT.md`.

Never promise that a configured flag means an integration is operational. Verify each provider with a real, non-destructive request after the buyer adds credentials.

## 5. Evidence pack to give a serious buyer

- App screenshots/video showing the crawler and market search.
- A timestamped, redacted sample of a successful live crawler response.
- Latest successful backend, Android and iOS workflow links/artifacts.
- The exact commit SHA used for the demo.
- Integration matrix: public endpoints, buyer-key integrations, and items not yet production-ready.
- Architecture/repository handover and deployment instructions.
- Explicit exclusions: unattended trading, untested push delivery, unconfigured billing and any provider integration not proven end-to-end.

## 6. Demo acceptance criteria

Do not mark the demo as complete until all of the following are true:

- A real scan returns current records and source metadata.
- The mobile crawler displays those records without replacing the original spider design.
- Search, token detail and market views do not crash when fields are missing or a provider is unavailable.
- No fake or stale data is labelled live.
- Android build is complete and its artifact has been inspected; iOS simulator build is complete if advertised.
- Buyer-facing integration documentation matches the actual branch and deployment.
