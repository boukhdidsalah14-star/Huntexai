# Unattended auto trading: built, switched off

**Status: implemented with Turnkey delegated signing; off until the owner configures it and approves a live test.** It has only been tested with test doubles: no real Turnkey account, provider policy or transaction.

## How it works
- A separate worker (`python -m app.auto_worker`) plans orders from the user's saved LONG setups and exits on their stop-loss / take-profit.
- Each order uses the manual path: risk limits, emergency stop (buys only), atomic 1% fee, exact-transaction check, finalized confirmation.
- Turnkey signs with a delegated API user. HUNTX holds that API user's key, never a wallet key. Phantom and Spider Wallet are never used.
- Buys are refused on critical token findings or unverified mint authority, freeze authority or holder concentration. **Sellability, transfer tax and liquidity history are not checked, so a honeypot can get through.**
- Pause, revoke, expiry (7 days) and the server switch stop everything, including stop-loss sells. A lapsed subscription also stops them.
- Entries come only from signals saved in the last 20 minutes, so confirm that the signal jobs run while the phone is closed before relying on it.

## Before enabling
1. Turnkey account. Per user: a sub-organisation, a Solana wallet, the HUNTX API user, and a policy limiting programs, spend and recipients. Test that the policy rejects what it should. **This provisioning is manual; there is no in-app onboarding, so it does not scale to many customers yet.**
2. Render, web service and a paid always-on worker: `TURNKEY_API_PUBLIC_KEY`, `TURNKEY_API_PRIVATE_KEY`, `AUTO_TRADING_WALLETS` (`userId=organizationId=solanaAddress`, comma separated), `AUTO_TRADING_ENABLED=true`, plus the database, auth, RPC and Jupiter variables.
3. A small live test that you approve in writing.
4. Security review and legal review for the countries you sell to.
