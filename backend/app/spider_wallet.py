"""One Spider Wallet per account, in the user's own Turnkey sub-organisation.

The user (identified by the account email) ends up as the only root user. HUNTX keeps one delegated API
user which may only sign transactions that match ``policy_condition``.

Creation is off unless SPIDER_WALLET_CREATION_ENABLED=true: the in-app recovery, export and owner-side
revoke screens do not exist yet, and nothing here has been run against a real Turnkey account.

What the policy cannot do: it does not read Jupiter's swap arguments or cap amounts, so a compromised
server could still trade the funds badly, including to an output account it chooses.
"""
import os
import time
from urllib.parse import quote
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import app.ext_routes as ext
import app.main as m
import app.solana_routes as sol
import app.solana_tx as stx
import app.trading_routes as tr
from app import turnkey

router = APIRouter(tags=["spider-wallet"])

SYSTEM = "11111111111111111111111111111111"
TOKEN = str(stx.TOKEN_PROGRAM)
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
JUPITER = "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4"
PROGRAMS = (SYSTEM, str(stx.COMPUTE_BUDGET), TOKEN, TOKEN_2022, str(stx.ASSOCIATED_TOKEN_PROGRAM), JUPITER)
CREATION_LOCK = timedelta(minutes=2)


def policy_condition(wallet):
    """Allow a swap shaped like the ones HUNTX composes; refuse plain ways of moving funds out."""
    listed = lambda values: "[" + ", ".join("'%s'" % v for v in values) + "]"
    token_ix = "(i.program_key == '%s' || i.program_key == '%s')" % (TOKEN, TOKEN_2022)
    destinations = (stx.associated_token_address(wallet, m.SOL_MINT), sol.SOLANA_FEE_RECIPIENT)
    return " && ".join((
        "solana.tx.program_keys.all(p, p in %s)" % listed(PROGRAMS),
        # SOL may only be wrapped into the wallet's own account or paid as the HUNTX fee.
        "solana.tx.transfers.all(t, t.to in %s)" % listed(destinations),
        # No System instruction other than a transfer (no Assign, no account creation).
        "solana.tx.instructions.filter(i, i.program_key == '%s').count() == solana.tx.transfers.count()" % SYSTEM,
        "solana.tx.spl_transfers.count() == 0",
        # Top-level token instructions: CloseAccount (09) and SyncNative (11) only, never Approve or SetAuthority.
        "solana.tx.instructions.filter(i, %s).all(i, i.instruction_data_hex in ['09', '11'])" % token_ix,
        "solana.tx.instructions.filter(i, %s && i.instruction_data_hex == '09')"
        ".all(i, i.accounts[1].account_key == '%s')" % (token_ix, wallet),
    ))


def _creation_enabled():
    return bool(os.getenv("SPIDER_WALLET_CREATION_ENABLED", "").strip().lower() == "true"
                and os.getenv("TURNKEY_ORGANIZATION_ID", "").strip() and turnkey.configured()
                and sol.SOLANA_FEE_RECIPIENT)


def _recovery_url(organization_id):
    base = os.getenv("SPIDER_WALLET_RECOVERY_URL", "").strip()
    return base + "?org=" + quote(organization_id) if base.startswith("https://") and organization_id else None


def _view(row):
    ready = bool(row and row.status == "READY")
    recovery = _recovery_url(row.organization_id) if ready else None
    notice = None
    if ready:
        notice = ("Open recovery and sign in once before adding funds." if recovery
                  else "Do not add funds yet: wallet recovery is not set up on this server.")
    return {"status": row.status if row else "NONE", "wallet_address": row.wallet_address if ready else None,
            "can_create": _creation_enabled() and not ready, "recovery_url": recovery, "notice": notice}


def _save(user_id, **values):
    with Session(m.engine) as db:
        row = db.get(tr.SpiderWallet, user_id)
        for key, value in values.items():
            setattr(row, key, value)
        row.updated_at = datetime.now(timezone.utc)
        db.commit()


def _load(user_id):
    with Session(m.engine) as db:
        return db.get(tr.SpiderWallet, user_id)


def _claim(user_id):
    """Allow only one creation per account at a time."""
    now = datetime.now(timezone.utc)
    with Session(m.engine) as db:
        row = db.query(tr.SpiderWallet).filter_by(user_id=user_id).with_for_update().first()
        if not row:
            db.add(tr.SpiderWallet(user_id=user_id, status="PENDING", updated_at=now))
        elif row.status == "PENDING" and now - tr._utc(row.updated_at) < CREATION_LOCK:
            raise HTTPException(409, "Your Spider Wallet is already being created. Try again in a few minutes.")
        else:
            row.updated_at = now
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Your Spider Wallet is already being created. Try again in a few minutes.")


def _create_organization(user_id, email):
    key = os.getenv("TURNKEY_API_PUBLIC_KEY", "").strip().lower()
    user = lambda name, **extra: dict({"userName": name, "apiKeys": [], "authenticators": [], "oauthProviders": []}, **extra)
    result = turnkey.activity(
        "create_sub_organization", "ACTIVITY_TYPE_CREATE_SUB_ORGANIZATION_V8",
        os.getenv("TURNKEY_ORGANIZATION_ID", "").strip(),
        {"subOrganizationName": "huntx-spider-%d" % int(time.time() * 1000),
         "rootUsers": [
             user("owner", userEmail=email),
             user("huntx-delegate", apiKeys=[{"apiKeyName": "huntx", "publicKey": key, "curveType": "API_KEY_CURVE_P256"}])],
         "rootQuorumThreshold": 1,
         "wallet": {"walletName": "Spider Wallet", "accounts": [
             {"curve": "CURVE_ED25519", "pathFormat": "PATH_FORMAT_BIP32", "path": "m/44'/501'/0'/0'",
              "addressFormat": "ADDRESS_FORMAT_SOLANA"}]}})
    # The result key is versioned (createSubOrganizationResultV7, V8, ...).
    made = next(v for k, v in result.items() if k.startswith("createSubOrganizationResult"))
    organization, address = made["subOrganizationId"], made["wallet"]["addresses"][0]
    delegate = turnkey.call("/query/whoami", {"organizationId": organization})["userId"]
    others = [u for u in made["rootUserIds"] if u != delegate]
    if len(others) != 1:
        raise turnkey.SignerError("Turnkey returned unexpected users for the new wallet.")
    _save(user_id, status="CREATED", organization_id=organization, wallet_address=address,
          owner_user_id=others[0], delegate_user_id=delegate)


def _restrict(user_id):
    """Add the limited policy, then remove HUNTX from the root quorum. READY only after both."""
    row = _load(user_id)
    if not row.policy_id:
        result = turnkey.activity(
            "create_policy", "ACTIVITY_TYPE_CREATE_POLICY_V3", row.organization_id,
            {"policyName": "huntx-swaps-%d" % int(time.time() * 1000), "effect": "EFFECT_ALLOW",
             "consensus": "approvers.any(user, user.id == '%s')" % row.delegate_user_id,
             "condition": policy_condition(row.wallet_address), "notes": "HUNTX automated swaps"})
        _save(user_id, policy_id=result["createPolicyResult"]["policyId"])
    turnkey.activity("update_root_quorum", "ACTIVITY_TYPE_UPDATE_ROOT_QUORUM", row.organization_id,
                     {"threshold": 1, "userIds": [row.owner_user_id]})
    _save(user_id, status="READY")


@router.get("/me/spider-wallet")
def spider_status(identity: dict = Depends(m.current_user)):
    return _view(_load(identity["id"]))


@router.post("/me/spider-wallet")
def spider_create(identity: dict = Depends(m.current_user)):
    uid = identity["id"]
    ext._require_premium(uid)
    row = _load(uid)
    if row and row.status == "READY":
        return _view(row)
    if not _creation_enabled():
        raise HTTPException(503, "Spider Wallet creation is not available yet.")
    email = identity.get("email")
    if not email:
        raise HTTPException(409, "Your account needs an email address so that you can recover the wallet.")
    _claim(uid)
    try:
        if _load(uid).status == "PENDING":
            _create_organization(uid, email)
        _restrict(uid)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Spider Wallet setup did not finish. Do not add funds. Try again later.")
    with Session(m.engine) as db:
        row = db.get(tr.SpiderWallet, uid)
        if not db.get(tr.AutoWallet, uid):
            db.add(tr.AutoWallet(user_id=uid, organization_id=row.organization_id, wallet_address=row.wallet_address))
            db.commit()
    tr._audit(uid, "SPIDER_WALLET_CREATED", {"wallet": _load(uid).wallet_address})
    return _view(_load(uid))
