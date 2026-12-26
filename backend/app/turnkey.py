"""Minimal Turnkey client: signs a Solana transaction with a delegated API user.

HUNTX never holds a wallet key. The only secret here is the delegated API user's P-256 key, and what it
may sign is limited by the policies set on the wallet owner's Turnkey sub-organisation.
Request and stamp formats: https://docs.turnkey.com/developer-reference/api-overview/stamps and
https://docs.turnkey.com/api-reference/activities/sign-transaction
"""
import base64
import json
import os
import time
from urllib.request import Request, urlopen

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

SIGN_URL = "https://api.turnkey.com/public/v1/submit/sign_transaction"


class SignerError(RuntimeError):
    """Signing did not happen. The message never includes key material."""


def configured():
    return bool(os.getenv("TURNKEY_API_PUBLIC_KEY", "").strip() and os.getenv("TURNKEY_API_PRIVATE_KEY", "").strip())


def _private_key(public_key=None, private_key=None):
    private_value = (private_key if private_key is not None else os.getenv("TURNKEY_API_PRIVATE_KEY", "")).strip()
    public_value = (public_key if public_key is not None else os.getenv("TURNKEY_API_PUBLIC_KEY", "")).strip().lower()
    try:
        key = ec.derive_private_key(int(private_value, 16), ec.SECP256R1())
    except (ValueError, TypeError):
        raise SignerError("The Turnkey API private key is not a valid P-256 key.")
    public = key.public_key().public_bytes(Encoding.X962, PublicFormat.CompressedPoint).hex()
    if not public_value or public != public_value:
        raise SignerError("The Turnkey API public and private keys do not match.")
    return key, public


def signer_for_user(user_id, organization_id, wallet_address):
    """Resolve a dedicated delegated signer for exactly one user and linked wallet."""
    raw = os.getenv("TURNKEY_USER_SIGNERS", "").strip()
    if not raw:
        raise SignerError("This account has no isolated Turnkey signing credential configured.")
    try:
        records = json.loads(raw)
    except (TypeError, ValueError):
        raise SignerError("The isolated Turnkey signer configuration is invalid.")
    if not isinstance(records, dict):
        raise SignerError("The isolated Turnkey signer configuration is invalid.")
    record = records.get(str(user_id))
    if not isinstance(record, dict):
        raise SignerError("This account has no isolated Turnkey signing credential configured.")
    if record.get("organization_id") != organization_id or record.get("wallet_address") != wallet_address:
        raise SignerError("The isolated Turnkey signer does not match this account linked wallet.")
    public_key = str(record.get("api_public_key") or "").strip().lower()
    private_key = str(record.get("api_private_key") or "").strip()
    _private_key(public_key, private_key)
    return {"api_public_key": public_key, "api_private_key": private_key}


def configured_for_user(user_id, organization_id, wallet_address):
    """True only when this exact account has a valid delegated signer; never falls back to a shared key."""
    try:
        signer_for_user(user_id, organization_id, wallet_address)
        return True
    except SignerError:
        return False


def sign_solana_transaction_for_user(user_id, organization_id, wallet_address, unsigned_b64, post=None):
    """Sign only with the delegated credential bound to this exact user and wallet."""
    signer = signer_for_user(user_id, organization_id, wallet_address)
    return sign_solana_transaction(
        organization_id, wallet_address, unsigned_b64, post=post,
        api_public_key=signer["api_public_key"],
        api_private_key=signer["api_private_key"],
    )


def stamp(body: bytes, api_public_key=None, api_private_key=None) -> str:
    key, public = _private_key(api_public_key, api_private_key)
    signature = key.sign(body, ec.ECDSA(hashes.SHA256())).hex()
    raw = json.dumps({"publicKey": public, "scheme": "SIGNATURE_SCHEME_TK_API_P256", "signature": signature})
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def _post(url, body, headers):
    with urlopen(Request(url, data=body, headers=headers, method="POST"), timeout=25) as response:
        return json.loads(response.read().decode())


def sign_solana_transaction(organization_id, wallet_address, unsigned_b64, post=None, api_public_key=None, api_private_key=None):
    """Return the signed transaction (base64). Anything but a completed activity is a failure."""
    body = json.dumps({
        "type": "ACTIVITY_TYPE_SIGN_TRANSACTION_V2",
        "timestampMs": str(int(time.time() * 1000)),
        "organizationId": organization_id,
        "parameters": {"signWith": wallet_address, "type": "TRANSACTION_TYPE_SOLANA",
                       "unsignedTransaction": base64.b64decode(unsigned_b64).hex()},
    }, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Stamp": stamp(body, api_public_key, api_private_key)}
    try:
        activity = (post or _post)(SIGN_URL, body, headers)["activity"]
        if activity.get("status") != "ACTIVITY_STATUS_COMPLETED":
            raise SignerError("Turnkey did not sign: " + str(activity.get("status"))[:60])
        signed = activity["result"]["signTransactionResult"]["signedTransaction"]
        return base64.b64encode(bytes.fromhex(signed)).decode()
    except SignerError:
        raise
    except Exception as exc:
        raise SignerError("Turnkey signing request failed: " + type(exc).__name__)
