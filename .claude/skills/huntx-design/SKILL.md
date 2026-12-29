# HUNTX AI design and implementation rules

## Product identity
- Build HUNTX AI only. Never import Quantum AI branding, components, names, colors, or product concepts.
- Preserve the existing HUNTX spider crawler HTML, animation, layout, visual hierarchy, and bundled copy byte-for-byte unless a task explicitly asks to change that crawler.
- Keep each crawler/searcher independent: its own page, source logic, loading/error states, timestamps, evidence, and history. Do not merge separate crawlers into one generic screen.

## Visual system
- Dark near-black / deep navy surfaces with HUNTX purple and ice-blue/cyan highlights.
- High-contrast readable text, restrained glow, compact professional cards, clear hierarchy, and touch targets suitable for Android.
- Avoid horizontal overflow, tiny tap targets, placeholder charts, fake logos, fake market data, and empty decorative panels presented as live intelligence.
- Keep navigation screen-based, not one giant scrolling landing page. Keep the jumping spider / HUNTX identity on the home/radar experience.
- Use the existing typography, theme tokens, components, and patterns before introducing new dependencies.

## Data integrity
- Use real provider responses and show source, fetch time, and LIVE/CACHED/DELAYED/UNAVAILABLE state.
- Never fabricate tokens, signals, prices, chart candles, holder labels, wallet balances, payment receipts, notifications, or trade executions.
- Missing or stale evidence must remain explicitly unknown/unverified. A risk score is not a probability, audit, or guarantee.
- Keep Solana, Ethereum, and BNB Chain identified explicitly in token, chart, and signal UI.
- Keep free/public providers as the default; paid providers must be optional and server-configured.

## Access and billing
- Trial duration is 48 hours. Trial signal recommendation slots are 10:00 and 19:00 in the user's saved local timezone; do not promise a signal when no qualifying live setup exists.
- Subscription rail is USDT on TRON (TRC-20). Never display legacy Solana USDC billing as the active subscription method.
- Backend alone verifies the official token contract, exact amount, destination, finality, invoice window, and transaction reuse before granting premium access.
- Never put API keys, provider credentials, or wallet secrets in mobile code, logs, or client-visible configuration.

## Assistant and trading boundaries
- Command Center is a separate HUNTX page with selectable personas and orb/face presentation. The assistant is read-only; it must refuse trade execution commands.
- Disclose when hosted AI or X search requires owner-supplied credentials. Do not label deterministic fallback text as an AI model response.
- Manual wallet signing and automated trading must remain disabled unless their separate security, credential, and real-device verification gates have passed.
- Do not claim Android/iOS store readiness based only on CI simulator/test APK builds.

## Engineering rules
- Preserve existing behavior and crawler source/bundle synchronization.
- Add or update focused regression checks for user-visible behavior and billing/security boundaries.
- Run backend tests, PostgreSQL migration/tests, mobile JSX/quality scripts, and Android/iOS builds where available.
- Do not merge or deploy a candidate with failing or pending release gates.
