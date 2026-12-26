# Security and release report, 25 December 2026

Branch `sprint/safety-2026-12-25`, from `56627fc`. Not merged, not deployed. No funds moved, and no switch was turned on.

**Verdict: not ready for unattended trading or for sale as a finished product.**

## Commits
- `459600d` trading states, exit protection, token checks, wallet naming
- `291083d` no buys when the protective sale cannot be executed
- `fbb1d39` dependency overrides

## Evidence
- Backend API Checks at `291083d`: success, 302 tests, PostgreSQL job and `pip-audit` included.
- Android APK Build at `fbb1d39`: success (release build type).
- iOS Simulator Build at `fbb1d39`: still running when this was written.
- Signer, chain, router and Turnkey are test doubles. Nothing was tested with real funds or on a phone.

## Trading safety
State table: `AUTO_TRADING_DECISION.md`. Fixed: pause, expiry and same-wallet relinking no longer drop stop-loss; a stale queued sale is re-checked; a buy is not sold in the cycle that confirmed it; unsigned orders are cancelled after a restart; a lapsed subscription no longer blocks protective sales.

Remaining risks:
- A sale can fail or fill far below the stop (crash, slippage cap, provider or price outage, worker down).
- HALTED, REVOKED, the server switch and configuration changes remove protection.
- Partial fills are handled by re-queuing the remainder; there is no dedicated test for it.
- Token checks use quotes, not an executed sale simulation. LP lock and ownership are not checked. Jupiter `/build` quoting a sale for a token the wallet does not yet hold is **unverified live**; if it refuses, every automatic buy is blocked.

## Spider Wallet: not complete
- Spider Wallet is now the Turnkey automated wallet. The old on-device wallet is renamed Device Wallet; its stored key is unchanged.
- The operator assigns each account a sub-organisation and wallet (`AUTO_TRADING_WALLETS`). There is no in-app creation, and ownership of real wallets was not audited.
- One operator API key signs for all sub-organisations, so users do not have isolated signing identities. Turnkey policies are not verified.
- Recovery and revocation: revoke in the app, then remove the API user or policy in Turnkey. Wallet recovery depends on how the sub-organisation's root user is set up, which is not defined in this code.

## npm advisories: 28 before, 19 now (12 moderate, 6 high, 1 critical)
`npm audit --omit=dev` also reports 19: these are in the production dependency tree, which is not the same as being in the app bundle.

| Root package | Severity | Where it runs | Status |
| --- | --- | --- | --- |
| `tar` (via Expo CLI, cacache) | critical | build machine | needs an Expo SDK upgrade (npm proposes 57) |
| `image-size` | high | build tooling (Metro) | open; fix not attempted |
| `bigint-buffer` (via `@solana/web3.js`, Phantom SDK) | high | **ships in the app** | no fix available; the flaw is in `toBigIntLE` |
| `glob`, `minimatch` | moderate | build machine | need the Expo upgrade |

The other entries are packages that depend on these. Mitigation until upgraded: build only from trusted sources on clean CI runners. The `uuid` override also affects runtime Solana libraries and needs a device test.

## Android build limits
- No signing secrets: the APK is not signed with a release key and no Play bundle was produced.
- `PHANTOM_SDK_KEY` and `EAS_PROJECT_ID` are empty in CI, so Phantom sign-in and remote push should be treated as not working in this APK.
- The app calls `https://huntx-ai-api.onrender.com`, and sign-in loads `https://huntx-ai-visual-preview.onrender.com`. According to the README the API runs `main`, so it does not have these changes.

## Not done
- Full-app testing across signed-out, trial, paid and expired states, and Android/iOS navigation.
- Render and Neon inspection (no access from this session).
- iOS device build (needs Apple signing).
- Buyer handover rewrite.

## Deployment (only after approval)
1. Back up the Neon database.
2. Deploy the backend branch to a separate staging service with `AUTO_TRADING_ENABLED` unset. New status values need no schema migration.
3. Point a staging build of the app at it and test on real devices.
4. Create the fee wallet's wrapped-SOL account, one Turnkey sub-organisation and policy per user, and run the worker as an always-on process.
5. With explicit approval, run one small live buy and stop-loss sale.

The repository is public on GitHub. Decide whether it should be before any sale.
