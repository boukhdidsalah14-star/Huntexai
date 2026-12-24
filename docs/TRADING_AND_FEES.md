# Trading and fee collection

Status: implemented and tested with simulated RPC and router responses. **No live-money transaction has been run.**

## Solana (app + backend)
1. `/me/trading/order` builds one v0 transaction: Jupiter `/swap/v2/build` instructions + a System transfer of the fee, then simulates it.
2. The user signs it in Phantom. `/me/trading/execute` checks the signature and that the instructions are unchanged (read-only Lighthouse guard instructions are tolerated), claims the order once, and broadcasts.
3. A trade and a `COLLECTED` ledger row are written only from a **finalized** transaction.

Fee basis: BUY = 1% of the exact SOL input, paid on top. SELL uses Jupiter's `platformFeeBps=100` against the actual swap output; the fee is routed to the fee wallet's associated WSOL account, simulated before signing, and checked against the finalized WSOL balance delta. This is wrapped SOL rather than an unwrapped native-SOL transfer. The fee wallet's WSOL account must exist and have its rent reserve.

The fee address must already hold the rent-exempt minimum (about 0.00089 SOL), or small trades fail simulation.

## Ethereum / BNB Smart Chain (backend only)
0x Swap API v2 takes the fee in the native coin inside the swap. Flow: `/me/trading/evm/order` (may first return an exact-amount approval for SELL) -> wallet sends the returned transaction -> `/me/trading/evm/submitted` with the hash. Recorded after finality, with a `debug_traceTransaction` check that the fee arrived.

Not done: the mobile app has no EVM wallet connection or screen. Phantom does not support BNB Chain; Trust Wallet needs a WalletConnect (Reown) project ID and native integration.

## Server settings
| Name | Purpose |
|---|---|
| `JUPITER_API_KEY` | Required for Solana trading (`/build`). |
| `SOLANA_RPC_URL` | Dedicated RPC; the public one is rate limited. |
| `ZEROX_API_KEY` | 0x Swap API for ETH and BNB. |
| `ETHEREUM_RPC_URL`, `BSC_RPC_URL` | Must support `debug_traceTransaction`. |
| `HUNTX_OWNER_USER_IDS` | Comma-separated account IDs allowed to read `/admin/revenue`. |

## Database
Migrations are additive and run at startup: new tables `solana_order_plans`, `evm_order_plans`; new nullable columns on `trade_fee_ledger`. Old accrual rows stay `ACCRUED_NOT_COLLECTED`. Back up the database before deploying.

## Before live use
One small BUY and SELL per chain with owner approval; confirm the fee arrives at the recipient.
