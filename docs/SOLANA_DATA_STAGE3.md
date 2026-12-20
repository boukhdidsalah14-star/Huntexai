# HUNTX Stage 3 — Solana live data and portfolio connection

## Scope

This stage connects the Solana research experience to public mainnet data while preserving the existing app design and original crawler. It does not enable automatic trading, change wallet custody, or require a seed phrase/private key.

## Implemented API

- `GET /wallet/solana/{address}`: reads confirmed SOL balance, legacy SPL Token accounts, Token-2022 accounts, recent signatures and available DEX prices.
- `GET /wallet/token/solana/{mint}`: reads mint metadata, supply, mint/freeze authority state, largest token accounts and available market quote.
- `GET /me/portfolio`: returns account-scoped portfolio holdings and saved price estimates.
- `PUT /me/portfolio`: validates and replaces an account's portfolio snapshot; accepts supported Ethereum and Solana public token addresses only.

All wallet and token endpoints are behind the standard account/trial entitlement. Portfolio rows are isolated by authenticated account. The original local portfolio remains available and is migrated to the account on first authenticated sync.

## Data providers and configuration

- Solana RPC: `SOLANA_RPC_URL` (preferred), then `SOLANA_RPC`, then public mainnet RPC fallbacks.
- Token market quotes: public DexScreener Solana token-pair endpoint.
- Wallet scans request both the SPL Token Program and Token-2022 Program. If one token program is temporarily unavailable, the other can still return partial holdings; if both fail, the API reports unavailable instead of an empty wallet.
- Wallet snapshots are cached briefly and marked `CACHED`; live RPC snapshots are marked `LIVE`.
- USD valuations are estimates and only include holdings with a current DEX quote. Unpriced holdings, including native SOL when no wrapped-SOL quote is available, are counted and excluded from the estimate. The API labels quote coverage LIVE, PARTIAL or UNAVAILABLE and marks whether the estimate is complete.
- Token concentration is explicitly labelled as the largest ten token accounts, not beneficial owners. Pool and exchange accounts can appear in that set.

## Mobile behavior

- Wallet search continues to accept a public Solana address and displays balance, token holdings and recent transaction status.
- Portfolio Intelligence can sync the connected Phantom public address into the account portfolio. It never reads or transmits Phantom private keys.
- Activation prerequisite: the mobile build needs the `PHANTOM_SDK_KEY` GitHub Actions secret (exposed to the app as `EXPO_PUBLIC_PHANTOM_SDK_KEY`). The current build environment reports this secret as empty, so the Phantom connect/sync action stays explicitly gated until the owner adds the key from the Phantom developer portal.
- Existing manual portfolio entries and market-price refresh remain available.
- Solana token market detail can request an on-chain mint inspection. The UI displays missing authority information as unverified and includes the token-account concentration caveat.
- The original spider crawler source files are not edited by this stage.

## Safety and limitations

- No wallet owner identity, historical wallet PnL, or smart-money attribution is inferred.
- A DEX quote is not a guaranteed executable price and may be stale or unavailable.
- A revoked mint authority does not prove a token is safe; an active freeze authority remains a risk indicator, not a complete audit.
- Public RPC endpoints can rate-limit or become unavailable. Configure a dedicated mainnet RPC URL for reliable production use.
- This stage does not enable signals during the free trial, unattended execution, or server-side private-key custody.

## Verification

The new tests cover SPL + Token-2022 aggregation, public wallet snapshots, pricing completeness, cache state, token mint authority/concentration, portfolio account isolation, portfolio replacement, and Ethereum/Solana address validation. CI results must pass before the staged PR is considered complete.
