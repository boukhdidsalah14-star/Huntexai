# Step 4 — Device security and notification readiness

## Included

- Optional Android/iOS biometric app lock using Expo Local Authentication.
- Face ID, Touch ID, fingerprint, or secure device authentication is delegated to the operating system.
- The lock preference is stored in Expo SecureStore; no face image, fingerprint image, biometric template, or camera-based recognition is collected.
- The app requests re-authentication when returning from the background while the lock is enabled.
- The lock can be enabled or disabled from Account settings; disabling requires a successful device authentication.
- Expo push-token registration is connected to the existing authenticated `POST /me/push/register` endpoint.
- Device notification preferences are registered for signals, confirmed trade events/failures, stop-loss/take-profit, portfolio P/L, new launches, watchlist and system categories.
- Existing local notification behavior remains available when remote push is not configured.

## Owner setup still required

1. Create/configure the EAS project and set `EXPO_PUBLIC_EAS_PROJECT_ID` in the mobile build environment.
2. Configure FCM credentials for Android and APNs credentials for iOS in Expo/EAS.
3. Verify remote delivery with EAS FCM/APNs credentials. Stop-loss/take-profit and periodic open-position P/L event generation remain future work; category preferences are registered but those events are not emitted yet.
4. Rebuild the native Android/iOS app after installing `expo-local-authentication` and adding the Face ID usage description.
5. Test biometric enable, cancel, failure, background lock, resume unlock and device-without-biometric fallback on physical devices.

## Security boundaries

- Biometric checks prove local device-user presence; they do not replace backend authentication or extend an expired account session.
- The app does not use camera-based face recognition. Biometric matching stays inside Android/iOS secure system APIs.
- If device biometrics are unavailable or not enrolled, the user cannot enable the lock.
- Remote push payloads must not contain seed phrases, private keys, access tokens, or other wallet credentials.
- No unattended trading is enabled by this stage. All live wallet swaps still require explicit wallet approval.
- Phantom wallet connection remains a separate deferred integration and is not changed by this stage.

## Verification

- Run `npm run check:jsx` in `mobile/`.
- Run the Android APK and iOS simulator workflows.
- Verify the backend's existing push-token registration tests.
- Physical-device biometric and remote push delivery tests are required; CI simulator builds cannot prove these flows work on real devices.
