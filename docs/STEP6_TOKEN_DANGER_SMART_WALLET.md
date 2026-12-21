# Step 6 — Token Danger Scanner & Smart-Wallet Evidence

## Implemented

- Added an authenticated standard-entitlement endpoint: `GET /intelligence/token/{mint}?mode=CONFIRMED_OPPORTUNITY`.
- The endpoint reuses the existing Solana token safety evaluator and live DexScreener market lookup; it does not fabricate missing provider facts.
- Adds a clear risk level (`CRITICAL`, `HIGH`, `ELEVATED`, `UNKNOWN`, `INCOMPLETE`, or `LOWER`), evidence coverage, and counts for critical, warning, and unverified checks.
- Adds top token-account owner resolution through Solana RPC where available, and reports each observed account's wallet owner and share of raw mint supply.
- Smart-wallet matches are returned only when an operator configures `HUNTX_SMART_WALLET_LABELS_JSON` with public wallet addresses and their source labels. Unknown wallets are never described as smart money.
- If holder-owner RPC data or the label map is unavailable, the response says so instead of guessing.
- Includes unit tests for risk grading, missing evidence, and explicit label matching.

## Configuration

Optional environment variable:

```json
HUNTX_SMART_WALLET_LABELS_JSON={"PublicWalletAddress":"Source-backed label"}
```

Use only public addresses with a documented, maintained source. Do not add a wallet to this map merely because it is a large holder or made one profitable trade. Keep the map empty until the source and update process are established.

## Important limitations

- The endpoint is a research and risk-screening tool, not a guarantee of safety, sellability, or profit.
- Largest token accounts are not necessarily distinct beneficial owners; wrapped or custodial accounts can affect concentration interpretation.
- Smart-wallet labels are not currently supplied by an external verified intelligence provider. Matching is intentionally disabled unless the operator supplies the explicit label map.
- Token-2022 extensions and transfer-fee mechanics, transaction simulation/sellability, malicious-wallet association screening, deployer wallet history, and historical liquidity-collapse detection need additional provider/on-chain coverage before they can be represented as verified. Until the required checks are genuinely supplied, confirmed-opportunity verdicts and paper-trade gates fail closed rather than treating missing evidence as a clean result.
- No trading action is initiated by this endpoint.

## Verification status

Backend CI must pass on this branch before this stage is considered code-verified. No merge or deployment is performed as part of this stage.
