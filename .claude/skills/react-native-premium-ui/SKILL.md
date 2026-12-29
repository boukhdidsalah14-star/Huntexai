---
name: react-native-premium-ui
description: Build and refactor polished, accessible Expo React Native screens and reusable UI components for HUNTX AI without regressions.
---

# React Native Premium UI Engineer

## Before editing
- Read `mobile/package.json`, `mobile/theme.js`, `mobile/ui.js`, `mobile/Typography.js`, `mobile/NavBar.js`, and the target screen.
- Understand current navigation/state and the API data contract before changing UI.
- Do not rewrite the large `mobile/App.js` wholesale. Extract only when behavior can be preserved and regression-tested.

## Required behavior
- Every async screen has explicit loading, empty, stale, error, and populated states.
- Cancel or ignore stale async responses on unmount and on query changes.
- Guard JSON parsing and validate external payloads.
- Keep touch targets comfortable (about 44 dp minimum), add accessibility labels, and support reduced motion.
- Handle Android back behavior for overlays and modal charts.
- Avoid unbounded polling, duplicated requests, memory leaks, and nested horizontal scrolling.
- Do not display placeholder prices or fake market objects.
- Preserve token identity fields and the `pool` contract used by `CandleChart`.
- Do not introduce chart libraries or DEX Screener chart embeds; HUNTX uses its own chart implementation.

## Design implementation
- Reuse theme tokens from `mobile/theme.js`.
- Use existing typography and UI primitives where appropriate.
- Keep layouts responsive on 360 dp Android screens.
- Prefer small composable components and stable keys.
- Keep screen state separate from presentation where practical.

## Verification
- Run `npm ci` (or the repo's documented lockfile install), `npm run check:jsx`, `npm run check:crawler`, `npm run check:spider-wallet`, and `npm run check:trial-reminders`.
- Run Expo export/build checks available in CI.
- Do not report device behavior as verified unless tested on an emulator or physical device.
