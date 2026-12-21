# HUNTX Revenue Model & Multi-Chain Trading Scope

## Locked commercial decision

HUNTX uses a hybrid revenue model:

1. A recurring subscription for premium intelligence and product access.
2. A HUNTX execution fee of **1.00% on every successfully executed trade**.

The 1.00% fee applies separately to each successful buy and each successful sell. A buy followed by a sell therefore incurs a fee on both executed transactions. The fee base, currency, rounding rule, recipient, and exact collection mechanism must be disclosed in the final quote/confirmation and recorded in the trade ledger. Failed, reverted, rejected, or unconfirmed transactions incur no HUNTX execution fee.

Network gas, priority fees, DEX/router charges, and other third-party costs must be itemised separately and must never be presented as part of the HUNTX 1.00% fee. Fee calculation must use decimal/fixed-point arithmetic, not binary floating point. Each execution must have an idempotent fee record keyed to its verified chain transaction so retries cannot double-charge. Refund/reversal handling must be explicit and auditable.

**Implementation status:** this is the approved product/pricing rule, not a claim that fee collection is already live. The current application does not yet have production live execution or a verified execution-fee ledger. Do not display a fee as collected until an on-chain execution has been verified and the corresponding fee record is committed. Do not silently deduct a fee from a simulated/paper trade.

## Subscription packaging

- **Trial (10 days):** standard research and discovery features; no trading execution. The trial's two daily high-priority signal slots remain 10:00 and 19:00 in the user's chosen IANA local timezone. If no real signal qualifies, do not invent one.
- **Premium subscription:** advanced intelligence, signal access, smart-wallet research when source-backed data is configured, portfolio analytics, alerts, and access to eligible trading features once those features pass production security and chain-specific checks.
- **Hybrid:** the subscription and the 1.00% fee are separate charges. A subscription does not waive the execution fee unless a future, explicitly approved plan says otherwise.

Exact subscription prices and billing period remain configurable; do not hard-code an amount or claim billing is active until payment verification and entitlements are connected in production.

## Supported-chain target

The product target is Solana, Ethereum mainnet, and BNB Smart Chain (BSC). Build chain adapters behind a shared interface, but do not pretend the chains share the same signing, transaction, token, or fee mechanics.

- **Solana:** native Solana transactions, SPL and Token-2022 awareness, supported DEX routing, transaction simulation, confirmation/finality verification, and user-authorised signing.
- **Ethereum:** EVM transaction/signing adapter, ERC-20 handling, chain-specific DEX quotes/routers, gas estimation and simulation, receipt/finality verification.
- **BNB Smart Chain:** separate chain configuration and RPC, BEP-20 handling, BSC DEX routing, gas estimation and simulation, receipt/finality verification.

No bridge is required for the initial multi-chain product. Assets remain on their native networks. Never route a transaction through another chain without a separately designed and explicitly authorised bridge flow.

## Banana Gun-like feature parity target (original HUNTX implementation)

The intended feature set is comparable in capability, not a copy of another product's proprietary code, branding, interface, or private systems:

- fast manual buys and sells;
- new-token launch monitoring and configurable sniping;
- copy trading with explicit wallet selection, sizing rules, delay/slippage limits, and opt-out;
- take-profit and stop-loss orders;
- limit orders and DCA;
- open-position management, partial exits, and trade history;
- public smart-wallet tracking with source-backed labels;
- transaction simulation, scam/risk screening, and user-configurable limits;
- transparent per-trade fee previews and transaction receipts.

These are target features, not assertions that they are currently implemented. Each capability must be implemented and tested independently on each chain. No feature may be labelled live until real quotes, signing, execution, and post-trade verification are wired and tested.

## Non-custodial security requirements

- Never collect or store a user's seed phrase or private key.
- Use explicit wallet signing for manual trades. Unattended automation requires a separately approved, isolated trading-wallet/session-key model with narrowly scoped permissions, spending limits, revocation, and an emergency stop.
- Simulate and validate every transaction before signing; enforce chain ID, token address, quote freshness, slippage, price impact, and user risk limits.
- Verify successful execution from chain receipts/transaction metadata before writing a completed trade or charging the 1.00% HUNTX fee.
- Make order submission idempotent and protect against duplicate execution and duplicate fee collection.
- Keep an immutable audit trail for quote, user approval, submission, confirmation, fee assessment, and any reversal.
- Fail closed when RPC, router, token metadata, simulation, or receipt verification is unavailable.

## Release sequence

1. Complete and verify the current Solana token-intelligence stage without changing the original spider crawler.
2. Finish Solana execution and fee accounting in a separately reviewed stage.
3. Add Ethereum adapter and its own test suite.
4. Add BNB Smart Chain adapter and its own test suite.
5. Add automation, copy trading, sniping, limit orders, DCA, and exit management only after the relevant chain's manual execution is secure.
6. Complete end-to-end billing, subscription entitlement, fee reconciliation, notification, monitoring, and security review before public production release.

## Current stage boundary

The Step 6 token danger scanner provides explainable Solana token risk and holder-owner evidence where available. It does not execute trades, supply a verified external smart-wallet intelligence feed, or collect execution fees. The Step 6 PR must not be represented as completion of the multi-chain trading product. The original spider crawler remains the source of truth and must not be redesigned or replaced.
