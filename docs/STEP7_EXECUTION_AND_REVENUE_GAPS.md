# Step 7 — Solana Trading & Revenue Implementation Gate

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
