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

API = "https://api.turnkey.com/public/v1"
SIGN_URL = API + "/submit/sign_transaction"


class SignerError(RuntimeError):
    """Signing did not happen. The message never includes key material."""


def configured():
    return bool(os.getenv("TURNKEY_API_PUBLIC_KEY", "").strip() and os.getenv("TURNKEY_API_PRIVATE_KEY", "").strip())


def _private_key():
    try:
        key = ec.derive_private_key(int(os.getenv("TURNKEY_API_PRIVATE_KEY", "").strip(), 16), ec.SECP256R1())
    except ValueError:
        raise SignerError("The Turnkey API private key is not a valid P-256 key.")
    public = key.public_key().public_bytes(Encoding.X962, PublicFormat.CompressedPoint).hex()
    if public != os.getenv("TURNKEY_API_PUBLIC_KEY", "").strip().lower():
        raise SignerError("The Turnkey API public and private keys do not match.")
    return key, public


def stamp(body: bytes) -> str:
    key, public = _private_key()
    signature = key.sign(body, ec.ECDSA(hashes.SHA256())).hex()
    raw = json.dumps({"publicKey": public, "scheme": "SIGNATURE_SCHEME_TK_API_P256", "signature": signature})
    return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")


def _post(url, body, headers):
    with urlopen(Request(url, data=body, headers=headers, method="POST"), timeout=25) as response:
        return json.loads(response.read().decode())


def call(path, body, post=None):
    """Stamped POST to the Turnkey public API. Errors never include key material."""
    raw = json.dumps(body, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Stamp": stamp(raw)}
    try:
        return (post or _post)(API + path, raw, headers)
    except Exception as exc:
        raise SignerError("Turnkey request failed: " + type(exc).__name__)


def activity(path, kind, organization_id, parameters, post=None):
    """Submit one activity and return its result. Anything but completed is a failure."""
    done = call("/submit/" + path, {"type": kind, "timestampMs": str(int(time.time() * 1000)),
                                    "organizationId": organization_id, "parameters": parameters}, post)
    info = done.get("activity") or {}
    if info.get("status") != "ACTIVITY_STATUS_COMPLETED":
        raise SignerError("Turnkey did not complete the request: " + str(info.get("status"))[:60])
    return info.get("result") or {}


def sign_solana_transaction(organization_id, wallet_address, unsigned_b64, post=None):
    """Return the signed transaction (base64). Anything but a completed activity is a failure."""
    body = json.dumps({
        "type": "ACTIVITY_TYPE_SIGN_TRANSACTION_V2",
        "timestampMs": str(int(time.time() * 1000)),
        "organizationId": organization_id,
        "parameters": {"signWith": wallet_address, "type": "TRANSACTION_TYPE_SOLANA",
                       "unsignedTransaction": base64.b64decode(unsigned_b64).hex()},
    }, separators=(",", ":")).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json", "X-Stamp": stamp(body)}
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
