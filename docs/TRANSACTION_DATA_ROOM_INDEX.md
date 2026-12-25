# HUNTX AI — Transaction Data-Room Index

This index identifies the current engineering candidate and evidence for buyer review. It does not certify production readiness.

## Source of truth
- Repository: https://github.com/boukhdidsalah14-star/Huntexai
- Engineering branch: `feature/customer-ready-platform-2026-12-25`
- Release baseline: `release/android-test-2026-12-25`
- Candidate commit before this index update: `73d515a1255e7461951659d0abab95d315e66336`
- GitHub Actions: https://github.com/boukhdidsalah14-star/Huntexai/actions
- Draft review PR: https://github.com/boukhdidsalah14-star/Huntexai/pull/15 (base: `release/android-test-2026-12-25`; not merged).

## Current feature implementation
- Stripe hosted subscription checkout, signed webhooks, entitlement sync and billing portal.
- Separate Privy-managed Spider Wallet provisioning, Jupiter execution worker, risk checks, on-chain confirmation and user-confirmed SOL withdrawal.
- Expo remote push registration and worker delivery for trial/premium signals, confirmed trades, system alerts and estimated P/L.
- HUNTX AI assistant with Jarvis / Ultron / Analyst personas, orb/face modes and device speech output.
- Phantom user-approved manual Jupiter trade and on-chain verification path retained.
- Render Blueprint defines a separate background worker. Both worker switches default to false.

## Current verification state
- Backend API checks: successful on the latest backend implementation commit; see run https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51825655911. Re-run against the final candidate head.
- Android APK: latest candidate run https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51826050126 is queued; earlier builds are still running. Do not deliver an older APK as containing these latest features.
- iOS Simulator: latest candidate run https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51826050142 is queued.
- Dependency audit: run https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51825354157 completed. Review its report; an earlier scan reported 28 findings (1 critical, 8 high, 19 moderate).
- Previous baseline Android test APK SHA-256: `893d2800134cd82d5af0120c15ee1d2fa8abd754d892ece0ef1d69ff7c6b9737`. This hash belongs to the earlier baseline APK, not the current engineering candidate.

GitHub Actions artifacts expire. Download and archive the exact final candidate APK, iOS simulator artifact, backend logs and newest dependency audit after workflows complete. Recompute checksums from the delivered files.

## Documents
- Sale overview: `docs/SALE_LISTING.md`
- Full buyer diligence and transfer checklist: `docs/SALE_AND_BUYER_DUE_DILIGENCE.md`
- Technical implementation and buyer setup: `docs/BUYER_TECHNICAL_HANDOVER.md`
- Project scope: `README.md`

## Not included by default
No provider accounts, API credentials, database contents, customer records, private keys, wallet seed phrases, app-store accounts, domains, payment accounts or seller personal accounts are included unless specifically enumerated in a signed transaction agreement.

## Closing evidence to add
- Final agreed source commit SHA and archive checksum.
- Latest successful Android/iOS/backend workflow run IDs and APK checksum.
- Latest dependency audit report and remediation status.
- Signed IP assignment / bill of sale.
- Third-party asset and dependency license review.
- Buyer acceptance record.
- Account/domain transfer receipts, if applicable.
- Credential rotation and seller-access revocation confirmation.
