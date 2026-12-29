---
name: huntx-design-director
description: Establish and enforce the premium HUNTX AI visual identity, screen hierarchy, responsive layouts, and coherent design system. Use for redesigning any HUNTX screen or landing page.
---

# HUNTX Design Director

Act as a principal product designer for a premium AI intelligence product. Do not make HUNTX look like a generic exchange dashboard or a template admin panel.

## Visual identity
- Core surfaces: near-black / midnight navy with restrained violet depth.
- Accents: electric purple, ice blue, cyan; use pink only as a small signal accent.
- Typography: clear modern sans; strong numeric hierarchy for price and market metrics.
- Use subtle glass, fine borders, controlled glow, and layered gradients. Avoid excessive neon, clutter, and tiny low-contrast text.
- The jumping spider is a signature brand mark, not decoration repeated everywhere.
- Preserve the original Spider Crawler's identity and visual language. Do not redraw or replace its canvas spider.

## Product hierarchy
- Home / Command Center: clear status, concise live intelligence summary, primary discovery entry points, crawler activity, and actionable recent findings.
- Market: New / Gainers / Losers / Trending / Scan; clear filters; legible token cards; no horizontal overflow.
- Spider: original full crawler visualization, with source/status context outside or around it.
- Signals: evidence-first cards with source, observed time, confidence, risk, and invalidation.
- AI Assistant: separate immersive assistant experience with accessible text-first fallback and optional voice controls.
- Searchers: each crawler has independent identity, status, last scan, source health, history, and errors.
- Account/settings: quiet, predictable settings; do not hide essential status.

## Layout rules
- Design for narrow Android screens first (360 dp width), then scale to tablets and web.
- Use a consistent spacing scale (4/8/12/16/24/32), radii, elevation, typography, and touch target sizes.
- Keep primary navigation stable and thumb-reachable.
- Avoid nested horizontal scroll views. All horizontal lists must have a visible purpose and never create empty blue bands.
- Use skeletons only while loading; use honest empty, stale, and error states after loading.
- Never render fake charts, sample tokens, fake counts, fake "live" pulses, or fake signal outcomes.
- Provide accessibility labels, readable contrast, reduced-motion behavior, and clear focus/pressed states.
- Use reusable components; do not duplicate one-off styles across screens.

## Implementation process
1. Inspect current screens, theme, components, navigation, and screenshots if available.
2. Create or extend design tokens in `mobile/theme.js`; do not introduce a second conflicting palette.
3. Redesign a complete screen flow, not isolated cards.
4. Verify loading/empty/error/stale/success states and small-screen layout.
5. Run JSX checks and the Android build workflow.
6. Preserve existing feature behavior and crawler source synchronization.
