# HUNTX AI — Release Candidate Handover

**Candidate branch:** `release/android-test-2026-12-25`  
**Base:** `handover/final-package-2026-12-24` at remote commit `a75bb2399c0ad64534eceafd74bcb2b444a5306e`  
**Purpose:** safe Android device testing; this is not a production release.

## Verified in GitHub Actions

- Backend suite: 11 tests passed.
- Python backend modules compiled successfully.
- Original spider crawler syntax and generated mobile embed check passed.
- React Native JSX check passed.
- Android project prebuild and signing configuration passed.
- Android Gradle APK compilation is being run by the Android APK workflow. Do not call the APK complete until the workflow's APK verification and artifact-upload steps succeed.

## Test-build safety

- The Android workflow sets `EXPO_PUBLIC_TEST_MODE=true`. The app's wallet-order handler refuses to sign or submit swaps in this test build.
- Mobile API and authentication URLs are configurable with the GitHub repository variables `HUNTX_API_BASE` and `HUNTX_AUTH_URL`.
- If those variables are not set, the app falls back to the existing Render API and web-auth URLs. No separate staging backend has been verified, so do not treat the fallback as an isolated staging environment.
- The workflow uses a temporary Android debug signing key unless the owner supplies release-signing secrets. The resulting APK is for private testing only, not Play Store distribution.

## Current implementation status

### Present in the repository

- Expo / React Native Android and iOS app.
- Original spider crawler embedded in the mobile bundle.
- Market, crawler, chart, wallet-read and search UI/API paths.
- Ten-day trial entitlement and local-time trial recommendation slots.
- Signal history and user-configurable risk settings.
- Phantom user-approved Solana swap flow in the app source; this flow is disabled in the test APK and has not been verified with a live funded wallet.
- Local notification permission and local trial reminder scheduling.

### Not complete / not verified

- Spider Wallet unattended automatic trading: no isolated per-user signing service, worker, queue, monitoring, or tested emergency-stop path.
- Real-money manual trading: source flow exists, but no live on-chain test has been performed. Keep it disabled during app testing.
- Remote push delivery: local notifications exist; server-to-device push delivery is not verified.
- Spider AI chat and voice assistant: not present in the current mobile app source.
- Stripe subscription checkout/webhook: not present in the current remote backend source.
- Terms and privacy pages: not present in the current remote branch.
- X search requires an `X_BEARER_TOKEN`; results cannot be assumed live without it.
- Dependency vulnerability audit: must be run against the exact lockfile/install result before production release.
- iOS device distribution/signing: not verified.

## Important configuration

- `EXPO_PUBLIC_API_BASE` / GitHub variable `HUNTX_API_BASE`: backend base URL.
- `EXPO_PUBLIC_AUTH_URL` / GitHub variable `HUNTX_AUTH_URL`: web authentication URL.
- `EXPO_PUBLIC_PHANTOM_SDK_KEY` / GitHub secret `PHANTOM_SDK_KEY`: Phantom SDK setup.
- Backend production configuration is managed separately in the hosting provider. Do not paste secrets into source control or this document.

## Release rule

Do not merge this candidate to production, enable unattended trading, or use a funded wallet until the APK is installed and manually tested, all release-blocking security issues are resolved, and the trading architecture has passed independent security review.
