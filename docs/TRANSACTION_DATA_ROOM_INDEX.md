# HUNTX AI — Transaction Data-Room Index

This index identifies the current software-asset candidate and the evidence available for buyer review. It does not certify production readiness.

## Source of truth
- Repository: https://github.com/boukhdidsalah14-star/Huntexai
- Candidate branch: release/android-test-2026-12-25
- Candidate commit at preparation: 022990f709b439cdf7887d74773a7aed87ef7840
- Draft pull request: https://github.com/boukhdidsalah14-star/Huntexai/pull/14
- GitHub Actions: https://github.com/boukhdidsalah14-star/Huntexai/actions

## Build and test evidence
- Android APK workflow run: https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51819639635
- Android artifact ID: 17862121985
- Android artifact file: app-release.apk
- Verified APK SHA-256: 893d2800134cd82d5af0120c15ee1d2fa8abd754d892ece0ef1d69ff7c6b9737
- iOS Simulator workflow run: https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51819634408
- Backend checks workflow run: https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51819395816
- Mobile dependency audit workflow run: https://github.com/boukhdidsalah14-star/Huntexai/actions/runs/51820040682

The Android APK is test mode with real-money signing/submission blocked. It uses temporary debug signing and is not a Play Store release. The iOS result is a simulator build, not an App Store/TestFlight package. The audit run completed but reported 28 vulnerabilities (1 critical, 8 high, 19 moderate).

GitHub Actions artifacts have finite retention. Download and preserve the exact APK and audit/test evidence before expiry. Recompute the APK hash after downloading and compare it to the value above.

## Documents
- Sale overview: docs/SALE_LISTING.md
- Full buyer diligence and transfer checklist: docs/SALE_AND_BUYER_DUE_DILIGENCE.md
- Technical implementation boundary: docs/BUYER_TECHNICAL_HANDOVER.md
- Release candidate notes: HANDOVER.md
- Project scope and known limitations: README.md

## Items not included by default
No provider accounts, API credentials, database contents, customer records, private keys, wallet seed phrases, app-store accounts, domains, payment accounts, or seller personal accounts are included unless specifically enumerated in a signed transaction agreement.

## Closing evidence to add
- Final agreed source commit SHA and archive checksum.
- Signed IP assignment / bill of sale.
- Third-party asset and dependency license review.
- Buyer acceptance record.
- Account/domain transfer receipts, if applicable.
- Credential rotation and seller-access revocation confirmation.
