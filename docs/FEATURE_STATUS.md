# Feature status for buyers (26 December 2026)

"Tested" means automated tests with providers, chain and wallets faked. **No real-money trade and no real-phone test has been done.**

| Area | State |
| --- | --- |
| Market discovery, charts, bubble map, wallet search, X and global search | Built; live providers and devices not verified in this round |
| Signals, ratings, history, trial picks at 10:00 and 19:00 | Built and tested |
| Phantom manual trading, 1% fee | Built and tested with fakes |
| Automatic trading, stop-loss, take-profit, exit signals | Built and tested with fakes; off by default |
| Spider Wallet creation and signing limits | Built, never run against Turnkey. The app shows balance, tokens, activity and Receive. A recovery page (email sign-in, send SOL or tokens, export, remove HUNTX access) is in `web/recovery`, also untested against Turnkey |
| Connection tracing | Built and tested with fakes |
| AI assistant, voice | Built; chat needs your OpenAI key |
| Push notifications | Code present, with per-type settings in the app; needs your credentials and device test |
| Followed-wallet alerts (Solana) | Built; runs with the alerts scheduler. Tested with fakes |
| Rug Shield liquidity warning | Warns when an open position's pooled liquidity falls 40% or more from its peak; runs with the alerts scheduler. Tested with fakes |
| Subscriptions (USDC) | Built and tested with fakes |
| iOS | Simulator build only |

Known risks: `SPRINT_REPORT_2026-12-25.md` (dependency advisories, trading risks). A compromised server could still make bad swaps with a Spider Wallet. Get legal advice before offering trading or signals to the public. Older documents in this folder may be out of date; this one is current.
