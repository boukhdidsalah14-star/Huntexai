---
name: spider-crawler-engineer
description: Maintain and extend HUNTX's original animated Spider Crawler HTML and connect it to independent real-data crawler events.
---

# Spider Crawler Engineer

## Source of truth
- `web/spider-crawler.html` is the source of truth.
- `mobile/crawlerHtml.js` is generated from it by `mobile/scripts/sync-crawler.js`.
- Never hand-edit the generated JS file. Edit the HTML, then run `npm run sync:crawler` and `npm run check:crawler`.

## Preserve
- Original canvas spider, leg animation / inverse kinematics, movement, neon palette, layout, and visual identity.
- Existing mobile WebView integration and safe message injection.
- Existing status and discovery hooks (`huntxSetStatus`, `huntxSetDiscoveries`) unless a backward-compatible adapter is necessary.

## Live-data contract
- Crawler records must be actual backend discoveries with source, timestamp, category, and relevant token/wallet/trend identity.
- Distinguish each independent crawler by a stable crawler ID and category.
- Status values must represent real worker/API state, not an animation timer.
- Surface last successful scan, source health, result count, and errors.
- Keep the spider animation visually alive if desired, but never invent text records or discoveries to simulate work.
- Sanitize and bound all data passed into WebView JavaScript; escape script-breaking characters and limit payload size.

## Validation
- Test HTML syntax and JS parsing.
- Test empty, live, stale, and error feeds.
- Verify that crawler events map to the correct crawler category.
- Verify generated bundle is in sync.
- Test on a real Android device/emulator before claiming visual behavior verified.
