# HUNTX AI — Spider Wallet Turnkey migration

Status: implementation specification; no wallet migration is enabled by this document.
Target branch: work/spider-wallet-turnkey-2026-12-26

## Non-negotiable safety invariants

1. Preserve the approved mobile UI and `web/spider-crawler.html` byte-for-byte unless a separately approved visual change is requested.
2. Never overwrite or delete the existing device-held Spider Wallet secret during migration. A user may have funds at that address.
3. Never transmit plaintext mnemonic/private-key material to the HUNTX API, analytics, crash reporting, logs, clipboard telemetry, or chat.
4. Do not report recovery/export/revocation as successful until Turnkey returns a completed activity and the resulting state is independently read back.
5. Do not enable automatic trading, deploy, or merge as part of wallet migration.
6. All wallet operations must be bound to the authenticated HUNTX account and the matching Turnkey sub-organization. Client-supplied organization IDs are never trusted.
7. Existing Phantom manual wallet approval remains separate from Spider Wallet automation.

## Verified current repository state

- Mobile is Expo SDK 52 / React Native 0.76.9.
- `mobile/App.js` currently creates a Solana Keypair locally and stores the base64 secret in Expo SecureStore under `huntx_spider_wallet_secret_v1`.
- The mobile package does not currently depend on `@turnkey/react-native-wallet-kit`.
- `backend/app/turnkey.py` signs automatic transactions using one parent-organization P-256 API key.
- Automatic trading currently uses a manually maintained `AUTO_TRADING_WALLETS` mapping.
- `docs/AUTO_TRADING_DECISION.md` documents that per-user Turnkey provisioning is manual and the same operator API key is used across sub-organizations.
- Current automated tests use test doubles. They do not prove a real Turnkey organization, policy, wallet, or mainnet transaction works.

## Required target architecture

### Identity and isolation

- Keep HUNTX's existing account authentication as the application identity source.
- Provision exactly one Turnkey sub-organization per HUNTX account, with a durable server-side mapping from immutable HUNTX user ID to Turnkey sub-organization ID.
- Provision a dedicated Solana wallet in that sub-organization.
- Use least-privilege delegated access for backend automation. Separate API-only users/credentials by purpose (provisioning, transaction execution, recovery administration); never use a broad shared signer credential as the production per-user signer.
- Apply policies in each sub-organization that bind transaction signing to the user's wallet and permitted Solana programs, token accounts, spend ceilings, and approved automation flows.
- Require user authenticator/passkey approval for recovery and export. A backend admin credential must not be able to export user wallet material.
- Do not accept organization IDs, wallet IDs, or signer identities from the client as authorization facts. Resolve them from the authenticated user mapping.

### Migration of existing local wallets

- Treat the existing `huntx_spider_wallet_secret_v1` as a potentially funded wallet.
- First read its public address and balance. Do not log or upload its secret.
- Offer an explicit, authenticated migration/import flow. The user must confirm the destination Turnkey wallet address and independently verify it.
- If migration requires importing the existing secret, it must be imported directly from the device into the authenticated user's Turnkey sub-organization over TLS using the official SDK. Plaintext must exist only transiently in device memory and must never pass through HUNTX backend endpoints.
- Do not delete the old SecureStore value merely because import returned success. Verify the new wallet address, then require explicit user confirmation and a successful recovery check before any optional cleanup.
- Keep the original wallet available until the user has moved funds and confirms it is safe to retire. Do not silently sweep funds.

### Export and recovery

- Use the current official package `@turnkey/react-native-wallet-kit`, not the legacy `@turnkey/sdk-react-native`.
- Prefer encrypted export bundles (`decrypt: false`) encrypted to a fresh P-256 public key generated on-device for that export.
- Keep the corresponding private key in iOS Keychain / Android Keystore-backed secure storage. Never use a backend-held decryption key.
- Require fresh local biometric/passkey confirmation immediately before export. Do not render a mnemonic/private key in normal app UI, logs, clipboard history, screenshots, or assistant chat.
- Recovery must import only into the currently authenticated user's Turnkey sub-organization, after re-authentication and passkey/MFA. Validate the derived Solana address before showing success.
- Explain that exporting seed material creates an out-of-policy copy that Turnkey cannot revoke. Export must be an explicit high-risk action.

### Access removal and revocation

- Distinguish local session logout from server-side credential revocation.
- On lost-device or compromise flow: authenticate the account owner with a surviving factor; list authenticators/API keys; delete the targeted credential; verify it is absent; revoke/clear app sessions; issue replacement credentials only after the account is secure.
- If compromise scope is uncertain, follow Turnkey's documented recovery guidance, including deleting/recreating the affected user where required; do not claim that deleting one session revokes a previously exported seed phrase.
- Before revoking an automation signer, stop new entries and disclose that protective exits may also stop unless a separate safe exit credential remains authorized.

## Implementation sequence

1. Add Turnkey SDK and native setup only after confirming Expo SDK 52 compatibility and the current supported package versions. Update lockfiles and native build configuration together.
2. Add a dedicated provider/auth boundary without rewriting the main app or its visual components. Keep HUNTX login and Turnkey session identity securely linked.
3. Add server-side idempotent sub-organization provisioning and durable user mapping. Handle retries without creating duplicate sub-orgs or wallets.
4. Add per-user delegated signer provisioning and scoped policy creation. Fail closed if a user lacks an isolated signer/policy.
5. Add device-only encrypted export, recovery/import, and credential revocation.
6. Add migration from legacy local wallet with explicit user consent and no automatic deletion.
7. Add integration tests against a Turnkey test organization and test Solana environment; then perform a separately approved small mainnet verification. Do not enable production automation before security review.

## Acceptance tests (all required)

- Two HUNTX users receive different Turnkey sub-organization IDs, wallet IDs, Solana addresses, and delegated signer credentials.
- User A cannot list, export, import into, sign with, or revoke User B's wallet or credentials.
- A client-supplied foreign organization ID is ignored or rejected.
- Replayed provisioning requests return the same existing mapping and do not create duplicates.
- Turnkey policy rejects an unapproved program, destination, amount, and activity type.
- Export without fresh user authentication fails; export produces an encrypted bundle; decrypt succeeds only with the corresponding device-held private key.
- No secret material appears in backend requests, server logs, analytics, crash reports, or assistant history.
- Recovery with a wrong user/session or wrong sub-organization fails; recovery with correct authorization derives the expected address.
- Revocation is read back from Turnkey; old session/credential cannot sign after revocation.
- Legacy local wallet remains recoverable throughout migration and is never silently overwritten.
- Mobile Android and iOS builds both pass with the new native dependencies.
- Existing crawler regression check and UI/JSX checks pass unchanged.

## External configuration required before end-to-end implementation

- Turnkey test and production organization IDs (separate environments).
- Authenticated Turnkey parent API credential(s) with least-privilege policies; do not paste secrets into source code or chat.
- Supported Turnkey auth mode for the existing HUNTX email/password identity (OIDC, Auth Proxy, or explicit device authenticator enrollment).
- Allowed application origins / passkey RP ID and mobile deep-link scheme.
- Expo native build access for Android and iOS.

## Explicitly not done

This document does not install the SDK, provision Turnkey resources, migrate any user wallet, export any key, revoke any credential, enable live trading, or certify production readiness.
