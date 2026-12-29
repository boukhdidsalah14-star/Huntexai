---
name: huntx-quality-control
description: Run HUNTX regression, security, data-integrity, mobile, backend, and release checks; report only verified outcomes.
---

# HUNTX Quality Control

## Baseline and regression
- Inspect current CI before creating duplicate workflows.
- Keep tests deterministic; unit tests must not require live public APIs.
- Add fixture-based tests for provider adapters, normalization, cache expiry, throttling, partial failures, and data-state semantics.
- Add mobile contract tests for token pool identity and crawler bundle synchronization.
- Preserve existing tests; never delete or weaken them merely to pass.

## CI expectations
- Backend: supported Python version, install requirements, compile modules, run full pytest/unittest suite.
- Mobile: use the committed lockfile with npm ci; run JSX, crawler sync, Spider Wallet regression, and trial reminder checks; run Expo export/build validation if configured.
- Use GitHub-hosted runners, not the user's Android phone, for dependency installation.
- Keep CI secrets-free for public-data unit tests.
- If a test needs credentials or a device, mark it as not run and explain why.

## Security
- Scan dependency vulnerabilities where practical.
- Check for secrets in diffs.
- Check CORS, auth/entitlement guards, request limits, safe logging, and SSRF exposure in URL-fetching code.
- Never log tokens, private keys, auth headers, or full sensitive user payloads.
- Treat public provider content as untrusted data.

## Release truth
Report exact branch, commit, workflows, test commands, passed/failed/skipped counts, and known limitations.
Do not claim live API health based on a mocked test. Do not claim Android/iOS device testing without a real build installed and exercised.
Never merge, deploy, or change production settings without explicit approval.
