# Unattended auto trading: owner decision required

**Status: not built. Disabled in code (`_auto_enabled()` returns `False`).** The app signs trades only when the user taps (Phantom, Spider Wallet, or an external EVM wallet).

## Why it cannot be finished without you
A worker that trades while the phone is closed needs something to sign with. The Spider Wallet key exists only on the user's phone. A server cannot use it, and copying keys to the HUNTX server would break the custody promise and `STEP7_EXECUTION_AND_REVENUE_GAPS.md`.

## Options
| Option | What changes | Trade-off |
|---|---|---|
| A. Keep manual signing (current) | Nothing | No unattended trading. Sell the app as wallet-approved trading. |
| B. Delegated signing through a wallet provider (for example Turnkey or Privy) | The user gets a second, provider-managed wallet (or grants a scoped signer). The provider's policy engine limits what the server may sign. | Recommended if auto trading is required. Needs a provider account, its fees, app integration and a security review. |
| C. Server-held keys | HUNTX stores user keys | Not recommended: custodial risk and legal exposure. Not built. |

Before choosing B, confirm with the provider that its Solana policies can restrict the programs a Jupiter swap calls, the spend per transaction and in total, and expiry and revocation. Do not assume it from marketing pages.

## What exists already
- Stored authorisation record with user-set limits, pause, resume and revoke (`/me/auto-trading/*`).
- Server risk guard: max per trade, open positions, daily loss stop, daily profit target, per-chain limits, emergency stop.
- Order preparation and on-chain confirmation for user-signed swaps.

## Still to build for option B
1. Signer adapter and user consent/revocation screen.
2. Always-on worker (a paid background worker; the 15-minute GitHub scheduler is not suitable for trading).
3. Entry and exit rules the user explicitly selects, stale-price checks, idempotency, simulation before signing.
4. Devnet tests, then a small live test that you approve in writing.
5. Legal review of automated trading in the countries you sell to.
