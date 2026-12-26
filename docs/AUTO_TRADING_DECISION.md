# Unattended auto trading: built, switched off

**Status: implemented with Turnkey delegated signing; off until the owner configures it and approves a live test.** It has only been tested with test doubles: no real Turnkey account, provider policy or transaction.

## How it works
- A separate worker (`python -m app.auto_worker`) plans orders from the user's saved LONG setups and exits on their stop-loss / take-profit.
- Each order uses the manual path: risk limits, emergency stop (buys only), atomic 1% fee, exact-transaction check, finalized confirmation.
- Turnkey signs with a delegated API user. HUNTX holds that API user's key, never a wallet key. The Turnkey wallet is the product's Spider Wallet. Phantom and the on-device wallet are never used.
- Buys are refused on critical token findings or unverified mint authority, freeze authority or holder concentration. **Sellability, transfer tax and liquidity history are not checked, so a honeypot can get through.**
- States (`backend/app/auto_policy.py`):

| State | New buys | Stop-loss / take-profit | How it is entered |
| --- | --- | --- | --- |
| ACTIVE | yes | yes | activate |
| PAUSED | no | yes | user stops new buys |
| EXIT_ONLY | no | yes | 7-day expiry |
| HALTED | no | **no** | emergency shutdown; resume returns to PAUSED |
| REVOKED | no | **no** | wallet unlinked; confirmation required with open positions |

- The server switch, a missing signer key, a changed `AUTO_TRADING_WALLETS` entry or a stopped worker also stop exits. A lapsed subscription stops buys only.
- Before an automatic buy, `backend/app/token_risk.py` checks mint and freeze authority, Token-2022 extensions, pool age, liquidity, and a quoted buy-then-sell round trip. It cannot prove a later sale will succeed, and it does not inspect LP locks or LP ownership. Quotes are not executed simulations of the sale.
- Signing identity: one operator API key signs for every Turnkey sub-organisation. Separation between users is enforced by this server's wallet mapping and by Turnkey policy, not by per-user keys.
- Entries come only from signals saved in the last 20 minutes, so confirm that the signal jobs run while the phone is closed before relying on it.

## Before enabling
1. Turnkey account. Per user: a sub-organisation, a Solana wallet, the HUNTX API user, and a policy limiting programs, spend and recipients. Test that the policy rejects what it should. **This provisioning is manual; there is no in-app onboarding, so it does not scale to many customers yet.**
2. Render, web service and a paid always-on worker: `TURNKEY_API_PUBLIC_KEY`, `TURNKEY_API_PRIVATE_KEY`, `AUTO_TRADING_WALLETS` (`userId=organizationId=solanaAddress`, comma separated), `AUTO_TRADING_ENABLED=true`, plus the database, auth, RPC and Jupiter variables.
3. A small live test that you approve in writing.
4. Security review and legal review for the countries you sell to.
