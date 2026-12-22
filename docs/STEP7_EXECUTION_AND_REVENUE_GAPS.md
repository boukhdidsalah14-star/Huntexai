# Step 7 — Solana Trading & Revenue Implementation Gate

> **Document status:** This file preserves the original Step 7 baseline and historical requirements. Some implementation-state statements below were superseded by later commits. For current implementation and owner blockers, use `docs/HANDOVER_2026-12-22.md`; for current fee transaction mechanics, use `docs/TRADING_AND_FEES.md`. Do not treat this historical baseline as the live status report.

> **Update 2026-12-21:** native-asset fee collection is now implemented (Solana app + backend; ETH/BSC backend only), not yet run with live funds. See `TRADING_AND_FEES.md`. The baseline audit below predates this.

## Baseline audit (2026-12-21)

This branch is based on Step 6 head `bffb62928d7cfe423c957fe8b8a8eff832cbe55d`.

### Existing code found
- Manual Solana/Jupiter order preparation, wallet-signed execution and on-chain confirmation routes exist in `backend/app/main.py`.
- Confirmed trades are recorded only after RPC checks validate the transaction signature, wallet signer, token balance delta and SOL balance delta.
- User-defined risk settings and an emergency stop exist.
- A separate paper-trading engine exists and clearly labels simulated results.
- Phantom wallet UI/provider integration exists in the mobile app, but it reports that a real Phantom SDK key must be configured.
- Trade notifications are attempted after a confirmed trade.
- Subscription payment verification code exists, but payment configuration and entitlement activation need production verification.

### Step 7 is NOT complete
The baseline does not establish that a production real-money trading product is ready. In particular:
- A deterministic 1.00% fee calculator and idempotent fee-accrual ledger are now implemented for verified successful BUY and SELL trades. The fee is displayed as an estimate before Phantom approval and recorded as `ACCRUED_NOT_COLLECTED` after on-chain confirmation. **Actual on-chain collection is not implemented.**
- The current auto-trading UI explicitly says unattended background execution is disabled. The backend authorisation record does not implement a secure delegated signer, worker, or monitored execution loop.
- The trade-confirmation path must be audited for transaction amount, fee attribution, token-2022 transfer-fee behaviour, partial fills, retries and duplicate/race handling before it can be trusted with real funds.
- Subscription payments, webhook/chain confirmation, entitlement expiry and refunds need end-to-end production tests.
- Push delivery and notification permissions need live-provider verification.
- Phantom SDK configuration and wallet-signing round trips need real-device tests.

## Required completion work

1. **Manual Solana execution hardening**
   - Validate order ownership, signer, input/output mints, expected side, expected amount and transaction status against the exact order.
   - Make order state transitions atomic and idempotent; handle partial/late confirmations without double records.
   - Add tests for failed, expired, replayed, mismatched-wallet, mismatched-mint, partial-fill and RPC-lag cases.
   - [Implemented in latest hardening increment] Require explicit signer metadata for the connected wallet and reject a confirmed BUY/SELL whose verified wallet-side input exceeds the amount authorized in the order; regression tests cover missing signer approval and oversized BUY/SELL input.
   - Keep SELL available as a risk-reduction action even when BUY is blocked.

2. **1.00% HUNTX execution fee**
   - [Implemented] Deterministic fixed-point calculation and one idempotent accrual per verified successful BUY and SELL.
   - [Implemented] No fee accrual for failed, reverted, rejected, expired or unconfirmed transactions.
   - [Implemented] Exclude the network fee from the trade notional when the user's wallet is the fee payer.
   - [Implemented] Show the estimated 1% fee before Phantom approval and expose the fee ledger through the premium fee-history endpoint.
   - [Not implemented] Actual on-chain fee transfer, fee-recipient wallet configuration and post-transfer confirmation.
   - Itemise third-party router costs and any separate priority-fee components before enabling collection.
   - Never claim a fee was collected unless the fee transfer is confirmed on-chain and the ledger is updated to a collected state.

3. **Subscriptions and entitlements**
   - Verify configured merchant address, supported payment mint, exact invoice amount, reference, finalized transaction and duplicate payment handling.
   - Verify subscription start/expiry and entitlement enforcement end-to-end.
   - Keep trial trading disabled; keep the 10-day trial research features and two genuine high-priority local-time signal slots only.

4. **Automated trading**
   - Do not use a server-held seed phrase or private key.
   - Implement only through an audited delegated/session-key provider with user-granted limited scope, spend/position caps, expiry and revocation, if such provider is configured and supported.
   - Add a monitored worker with pre-trade checks, transaction simulation, idempotency, emergency stop, loss/profit limits, stale-price protection and auditable execution.
   - Until that path passes security and live testnet/mainnet-small-value checks, keep unattended execution disabled and describe the product as wallet-approved manual trading.

5. **Client and notifications**
   - Verify Phantom SDK configuration on real Android/iOS devices.
   - Show actual order quote, estimated HUNTX fee, network/router costs and final wallet approval before signing.
   - Verify trade, signal, system and P/L notification delivery; do not display a sent state without provider acknowledgement.

## External setup that may be needed from the owner
- A public fee-recipient wallet address, after the fee route and supported token/chain are selected. Never send a private key or seed phrase.
- A Phantom SDK application key, configured in the appropriate Expo/Render secret settings; do not paste it into source control or this document.
- A dedicated Solana RPC endpoint and optional Jupiter API key, configured as deployment secrets.
- A chosen subscription price and billing period, plus a public merchant receiving address and supported payment mint. Prices remain configurable until explicitly approved.
- Explicit approval before any live-money smoke test, fee collection activation, production deployment or merge.

## Release boundary
No secret, private key, seed phrase, signed transaction, real-money activation, production deployment or merge belongs in this branch by default. Step 7 is complete only after automated tests, provider integration checks, wallet-device verification, fee-ledger verification and payment/entitlement tests all pass.

## Latest automated verification

- Backend API CI passed on 2026-12-21: **152 tests passed** (including fee accrual on successful BUY/SELL, duplicate confirmation protection, failed-trade no-fee behavior, subscription payment validation, and fail-closed auto-trading checks).
- Android APK and iOS simulator workflows were still running/queued at the last status check; neither is marked passed in this document until GitHub reports a successful result.
- This CI result does not replace real Phantom device tests, live subscription settlement checks, or on-chain fee-transfer verification.

## Multi-chain product target — Solana, Ethereum and BNB Smart Chain

The product target is **three-chain trading**, not Solana-only. The current Step 7 implementation is Solana-focused and must not be represented as Ethereum/BSC-ready.

### Required architecture
- Keep one chain-neutral trade domain model, risk policy, subscription/entitlement system, 1.00% fee policy, and unified activity/fee ledger.
- Add isolated chain adapters for Solana, Ethereum (EVM) and BNB Smart Chain (EVM). Each adapter must own chain IDs/genesis identity, RPC clients, quote/router integration, transaction building, wallet signing handoff, receipt/finality checks, token decimal handling and chain-specific failure/reorg handling.
- Use chain-qualified identifiers everywhere: `chain_id + tx_hash/signature + log/inner-instruction index`. Never assume a transaction hash is globally unique across chains.
- Ethereum and BSC may share EVM-compatible code, but must use distinct chain IDs, RPC configuration, router allowlists, token allowlists and confirmation/finality policies. Never treat an Ethereum transaction as a BSC transaction.
- Keep wallet custody non-custodial: the user signs from a supported wallet. Do not collect or store seed phrases/private keys. Any unattended trading requires a separately reviewed delegated/session-key provider and chain-specific limits/revocation.

### 1.00% fee policy across all three chains
- Apply exactly 100 basis points to the verified successful trade notional for each BUY and each SELL, once per confirmed execution. Failed/reverted/rejected/unconfirmed transactions incur no HUNTX execution fee.
- Calculate in fixed-point units from verified executed amounts and a trusted price source; handle partial fills, token decimals, transfer-tax/fee tokens, refunds and reorgs without overcharging.
- Maintain one shared ledger schema with chain, chain ID, transaction signature/hash, execution/log index, side, input/output assets, verified notional, fee rate, fee amount, fee asset, recipient, collection transaction and explicit accrued/collected/failed/reversed states.
- Configure fee recipients per network: one Solana address, one Ethereum address and one BSC address. An EVM address may be reused on Ethereum and BSC only after the owner explicitly confirms control and the network setup is validated. Never reuse a Solana address as an EVM address.
- Fee denomination is fixed by the owner's explicit instruction: collect in the chain's native asset, not USDC/USDT and not the traded token. Solana trades pay the 1% fee in SOL to the configured Solana recipient; Ethereum trades pay in ETH to the configured Ethereum recipient; BNB Smart Chain trades pay in BNB to the configured BSC recipient. The 1% is calculated on the verified executed trade notional and deducted from the native-asset amount/proceeds within the user-approved trade flow. The exact native-asset atomic amount must be computed with chain-native decimals and verified against the signed transaction. Never silently substitute another asset.
- Fee collection must be visible and separately itemised from gas, priority fees and router costs. A ledger accrual is not a collected fee. Only mark collected after the fee-transfer transaction reaches the configured confirmation/finality threshold.

### Multi-chain rollout gates
1. Complete and audit the Solana manual trade path and fee collection first, because that is the current implemented adapter.
2. Add Ethereum manual wallet-approved trading with testnet coverage, then mainnet readiness review.
3. Add BSC manual wallet-approved trading with testnet coverage, then mainnet readiness review.
4. Run shared cross-chain tests for wrong-chain signatures, chain-ID mismatch, replay, duplicate event delivery, reorgs, partial fills, token decimal differences, fee rounding and fee-transfer failure/retry.
5. Only after all three adapters pass, present all three chains as enabled. Until then, label unsupported chains as unavailable rather than showing fake/demo trades.
6. Treat automated trading as a separate later security gate on each chain; passing manual trading tests does not authorize unattended execution.

### Owner configuration required before live fee collection
- The owner has already supplied the Solana, Ethereum and BSC public receiving addresses; do not ask for them again.
- The owner has explicitly selected native-asset collection: SOL on Solana, ETH on Ethereum and BNB on BSC. No stablecoin or traded-token denomination choice is outstanding.
- Implement the fee as part of the user-reviewed transaction flow, with the native fee amount and recipient shown before signing; do not rely on an unrelated later transfer that can be skipped.
- Never request private keys or seed phrases. Explicit approval is still required before a live-money fee-collection test or production activation.


## Owner-selected fee recipients and buyer extension scope

The owner has selected these **public receiving addresses** for the current three-chain configuration:

| Network | Fee recipient |
|---|---|
| Solana | `GqPh42YttGBWoarA4oqCWcCD8izWATg65QweEDEkQsGr` |
| Ethereum | `0x52294E36286795126E649b682c0Ce5Cb92271852` |
| BNB Smart Chain | `0x52294E36286795126E649b682c0Ce5Cb92271852` |

The same EVM address is intentionally assigned to Ethereum and BSC because the owner supplied it for both networks. The Solana address is used only on Solana. These are public recipient addresses, not private keys or signing credentials.

The canonical values and environment-variable overrides are recorded in `backend/app/chain_config.py`. This is configuration only: it does **not** enable on-chain fee transfers, does not mark accrued fees as collected, and does not make the Ethereum or BSC trading adapters ready. The current fee ledger remains `ACCRUED_NOT_COLLECTED` until a separately implemented and verified collection flow exists.

### Included now
- Configure the Solana, Ethereum and BSC public fee-recipient addresses.
- Keep Solana as the only existing manual trading adapter.
- Keep Ethereum and BSC explicitly marked as adapter-not-implemented.
- Keep chain-specific recipient configuration separate from trading enablement.

### Reserved for a future business owner
- Base and Robinhood Chain are intentionally **not configured as active chains** and have no fee recipient assigned.
- The codebase records Base and Robinhood Chain as future extension targets only. A buyer/maintainer can add their own preferred chains, RPC providers, routers, wallet support, token allowlists, fee recipients and chain-specific tests.
- Do not assume the Ethereum/BSC EVM address should be reused for Base; the future owner must explicitly configure and verify a Base recipient.
- Robinhood Chain's production chain identity, supported wallet flow, RPC and trading routes must be verified before adding a chain ID or enabling it.
- The chain registry must remain extensible; adding a chain must not require rewriting the shared fee ledger, user entitlements or risk-policy domain.

No live fee collection, merge, deployment or real-money trading activation is performed by this configuration change.


## Owner clarification — native-asset fee collection (2026-12-21)

The owner clarified that the configured addresses are fee recipients, not a request for an asset-selection step. The agreed commercial rule is 1.00% of each successful BUY and each successful SELL, denominated and paid in the native asset of the traded chain: SOL on Solana, ETH on Ethereum, and BNB on BNB Smart Chain. The matching chain recipient receives that native asset. For example, a 1 SOL trade has a 0.01 SOL HUNTX fee; a 1 ETH trade has a 0.01 ETH HUNTX fee; a 1 BNB trade has a 0.01 BNB HUNTX fee. The fee is calculated from verified executed notional, not guessed from a quote; failed/reverted/unconfirmed trades pay no fee. Network gas and third-party router costs remain separate and itemised. The fee must be included in the transaction the user reviews and signs, not collected by an optional follow-up transfer.

This clarification resolves fee denomination. It does not mean fee transfers or Ethereum/BSC trade adapters are implemented. The current ledger records USD-equivalent accrual only and remains ACCRUED_NOT_COLLECTED; it must be extended to record native atomic fee amount, native asset, recipient, collection transaction and finality state before collection can be claimed. Solana transaction composition and verification must be updated to include and verify the native SOL fee transfer. EVM transaction construction and receipt/log verification must be implemented separately for ETH and BNB. Keep unattended trading disabled until delegated signing and worker safeguards pass their separate release gate.
