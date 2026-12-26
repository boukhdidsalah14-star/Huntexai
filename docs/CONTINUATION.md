# Continuation notes (26 December 2026)

Read this first in any new session.

## Owner's goal
The complete HUNTX AI app on Android and iOS. Not a demo, prototype or sale-ready cut. Payments are part of final integration and must not delay other work.

## Rules
- Keep existing features and the original crawler (`web/spider-crawler.html`). No unrelated redesigns.
- The automated wallet is called Spider Wallet. Phantom is for manual, user-approved trades.
- No merge, deploy, fund movement or live automatic trading without the owner's explicit approval.
- No hardcoded $6 trade limit. No fake data, balances, signals or execution.
- A screen existing does not make a feature finished.

## State
- Latest code: `main` at d434549 (supersedes `integration/huntx-release-candidate` at 56627fc).
- CI on that commit: 307 backend tests passed (also with PostgreSQL); Android APK and iOS simulator builds succeeded.
- Not verified: real devices, live providers, real funds, what Render is running.

## Remaining
1. Spider Wallet: in-app creation, per-user signing isolation, Turnkey policy check, recovery.
2. Trading: verify Jupiter sell quoting live; then, with approval, one small live buy and stop-loss sale.
3. Signals: automatic buys use only LONG_SETUP; review sell signals, confidence, risk rating and performance tracking.
4. Connection tracing (tokens, wallets, transactions): no implementation found in a first search.
5. Assistant: owner asked to rename Vexor to Ultron with a Marvel-style face and voice. Not done. Marvel's character, likeness and voice are not to be copied; use an original name, face and voice.
6. Push: EAS project, FCM/APNs, delivery test.
7. Release: Android signing key, Apple signing, `PHANTOM_SDK_KEY` in CI, device testing.
8. Security: npm advisories (see SPRINT_REPORT_2026-12-25.md), public repository decision.
9. Check chart timeframes 1m-1d, token logos, bubble map, X/global search and market tabs on a device.
10. Payments: merchant wallet, plan, end-to-end test.

## Update: Spider Wallet (26 December)
- Owner approved: one wallet per user, which the user can recover and revoke.
- Branch `feature/spider-wallet-per-user` (from main, not merged): in-app creation with a limited signing policy, off by default. 311 backend tests (Turnkey faked) and the Android build passed; check the iOS run.
- Next: in-app Turnkey email sign-in for recovery, export and revoke; then a real Turnkey test. See `docs/ENVIRONMENT.md` on that branch.

## Update: signals and tracing (26 December)
On `feature/spider-wallet-per-user` (c6e7ed9, not merged): connection tracing, completed-candle signals with risk/strength rating, performance summary, opt-in sell on exit signal. 317 backend tests and the Android build passed (chain faked; no device test). This supersedes "Remaining" items 3 and 4 above, apart from live verification.

## Update: sale (26 December, supersedes "Owner's goal" above)
Owner is selling the project as a business. We finish the code, including real trading; the buyer adds their own keys and accounts.
Latest branch: `sale/buyer-ready-2026-12-26` (see `docs/BUYER_SETUP.md`, `docs/FEATURE_STATUS.md`). Not merged.
Our open items: Spider Wallet recovery/export/revoke, a real trading test, device tests, assistant rename.
