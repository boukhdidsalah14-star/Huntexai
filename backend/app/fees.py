"""HUNTX platform trading fee engine.

Every confirmed BUY and SELL on a supported chain pays a 1% HUNTX platform fee
(100 basis points). The fee is calculated from the actual confirmed execution
value, never from a requested quote amount. Failed, reverted or cancelled
transactions are never charged, and a trade can be charged only once.

Receiving wallets are public configuration values supplied by the project
owner in the environment. No wallet address is invented or borrowed from
another chain. If an address or a required fee-token setting is missing, the
chain reports NOT CONFIGURED and no fee is claimed as collected.
"""
from __future__ import annotations

import base64
import json
import os
import re
from decimal import Decimal, InvalidOperation, ROUND_DOWN, ROUND_HALF_UP
from urllib.request import Request, urlopen

FEE_BPS = 100
FEE_PERCENT = "1%"
SUPPORTED_CHAINS = ("solana", "ethereum", "bsc")

SOLANA_ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
EVM_ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")
EVM_TX_HASH_RE = re.compile(r"^0x[a-fA-F0-9]{64}$")
SOLANA_TX_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{64,90}$")
TRANSFER_TOPIC = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


class FeeError(RuntimeError):
    """Base fee error."""


class FeeNotConfigured(FeeError):
    """The chain fee wallet or fee token configuration is missing or invalid."""


class FeeVerificationError(FeeError):
    """The on-chain fee payment could not be verified."""


def normalize_chain(chain):
    key = str(chain or "").strip().lower()
    aliases = {
        "sol": "solana",
        "solana": "solana",
        "eth": "ethereum",
        "ethereum": "ethereum",
        "mainnet": "ethereum",
        "bsc": "bsc",
        "bnb": "bsc",
        "binance": "bsc",
        "binance-smart-chain": "bsc",
        "binance_smart_chain": "bsc",
    }
    if key not in aliases:
        raise ValueError("Unsupported fee chain: " + str(chain))
    return aliases[key]


def _env(name, default=""):
    value = os.getenv(name)
    if value is None:
        return default
    return str(value).strip() or default


def _valid_optional_evm(value):
    return bool(EVM_ADDRESS_RE.fullmatch(value)) and int(value, 16) != 0


def get_chain_fee_config(chain):
    """Return public fee configuration and honest status for one chain."""
    chain_key = normalize_chain(chain)
    if chain_key == "solana":
        wallet = _env("SOLANA_FEE_WALLET_ADDRESS")
        token_mint = _env("SOLANA_FEE_TOKEN_MINT")
        currency = _env("SOLANA_FEE_CURRENCY", "SOL" if not token_mint else "")
        decimals_raw = _env("SOLANA_FEE_DECIMALS", "9" if not token_mint else "")
        rpc = _env("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
        reasons = []
        if not wallet:
            reasons.append("SOLANA_FEE_WALLET_ADDRESS is missing")
        elif not SOLANA_ADDRESS_RE.fullmatch(wallet):
            reasons.append("SOLANA_FEE_WALLET_ADDRESS is not a valid Solana address")
        if token_mint and not SOLANA_ADDRESS_RE.fullmatch(token_mint):
            reasons.append("SOLANA_FEE_TOKEN_MINT is not a valid Solana token mint")
        if token_mint and not _env("SOLANA_FEE_CURRENCY"):
            reasons.append("SOLANA_FEE_CURRENCY is required when SOLANA_FEE_TOKEN_MINT is set")
        if token_mint and not decimals_raw:
            reasons.append("SOLANA_FEE_DECIMALS is required when SOLANA_FEE_TOKEN_MINT is set")
        decimals = int(decimals_raw) if decimals_raw.isdigit() else (9 if not token_mint else None)
        if decimals is not None and not (0 <= decimals <= 18):
            reasons.append("SOLANA_FEE_DECIMALS must be between 0 and 18")
        return {
            "chain": chain_key,
            "configured": not reasons,
            "status": "CONFIGURED" if not reasons else "NOT_CONFIGURED",
            "fee_bps": FEE_BPS,
            "fee_percent": FEE_PERCENT,
            "receiving_wallet": wallet or None,
            "currency": currency or ("SOL" if not token_mint else None),
            "token_contract": token_mint or None,
            "native": not bool(token_mint),
            "decimals": decimals,
            "rpc_configured": bool(rpc),
            "fee_wallet_env": "SOLANA_FEE_WALLET_ADDRESS",
            "token_env": "SOLANA_FEE_TOKEN_MINT",
            "reason": "; ".join(reasons) or None,
        }

    prefix = "ETH" if chain_key == "ethereum" else "BSC"
    wallet_env = prefix + "_FEE_WALLET_ADDRESS"
    token_env = prefix + "_FEE_TOKEN_ADDRESS"
    currency_env = prefix + "_FEE_CURRENCY"
    decimals_env = prefix + "_FEE_DECIMALS"
    rpc_env = prefix + "_RPC_URL"
    wallet = _env(wallet_env)
    token_contract = _env(token_env)
    rpc = _env(rpc_env)
    native_currency = "ETH" if chain_key == "ethereum" else "BNB"
    reasons = []
    if not wallet:
        reasons.append(wallet_env + " is missing")
    elif not _valid_optional_evm(wallet):
        reasons.append(wallet_env + " is not a valid EVM address")
    if token_contract and not _valid_optional_evm(token_contract):
        reasons.append(token_env + " is not a valid token contract address")
    currency = _env(currency_env, native_currency if not token_contract else "")
    decimals_raw = _env(decimals_env, "18" if not token_contract else "")
    if token_contract and not currency:
        reasons.append(currency_env + " is required when " + token_env + " is set")
    if token_contract and not decimals_raw:
        reasons.append(decimals_env + " is required when " + token_env + " is set")
    decimals = int(decimals_raw) if decimals_raw.isdigit() else (18 if not token_contract else None)
    if decimals is not None and not (0 <= decimals <= 36):
        reasons.append(decimals_env + " must be between 0 and 36")
    if not rpc:
        reasons.append(rpc_env + " is missing")
    elif not re.fullmatch(r"https://.+", rpc):
        reasons.append(rpc_env + " must be an https URL")
    return {
        "chain": chain_key,
        "configured": not reasons,
        "status": "CONFIGURED" if not reasons else "NOT_CONFIGURED",
        "fee_bps": FEE_BPS,
        "fee_percent": FEE_PERCENT,
        "receiving_wallet": wallet or None,
        "currency": currency or (native_currency if not token_contract else None),
        "token_contract": token_contract or None,
        "native": not bool(token_contract),
        "decimals": decimals,
        "rpc_configured": bool(rpc),
        "fee_wallet_env": wallet_env,
        "token_env": token_env,
        "reason": "; ".join(reasons) or None,
    }


def all_chain_fee_configs():
    return [get_chain_fee_config(chain) for chain in SUPPORTED_CHAINS]


def require_chain_fee_config(chain):
    config = get_chain_fee_config(chain)
    if not config["configured"]:
        raise FeeNotConfigured(
            "Platform fee collection for " + config["chain"] + " is NOT CONFIGURED"
            + (": " + config["reason"] if config["reason"] else ".")
        )
    return config


def _decimal(value, name="amount"):
    if value is None or isinstance(value, bool):
        raise ValueError(name + " is required")
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise ValueError(name + " must be a number")
    if not amount.is_finite() or amount < 0:
        raise ValueError(name + " must be a finite non-negative number")
    return amount


def calculate_fee_amount(actual_amount, chain="solana"):
    """1% of the actual confirmed amount, rounded DOWN to the fee currency unit.

    The input is in the fee currency's whole units (SOL, ETH, BNB or configured
    token). The result is rounded down to the chain/token decimals so the
    platform never overcharges. The same 1% rule applies to BUY and SELL.
    """
    config = get_chain_fee_config(chain)
    decimals = config["decimals"]
    if decimals is None:
        raise FeeNotConfigured("Fee decimals for " + config["chain"] + " are NOT CONFIGURED.")
    amount = _decimal(actual_amount)
    unit = Decimal(1).scaleb(-int(decimals))
    fee = (amount * Decimal(FEE_BPS) / Decimal(10000)).quantize(unit, rounding=ROUND_DOWN)
    return fee


def calculate_fee_usd(fee_amount_in_currency, price_usd):
    """USD value of a collected fee amount in the fee currency."""
    amount = _decimal(fee_amount_in_currency, "fee amount")
    price = _decimal(price_usd, "price")
    return float((amount * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def fee_preview(chain, side, actual_or_estimated_amount=None, price_usd=None, estimated=False):
    """Public fee disclosure payload shown before a trade is confirmed."""
    config = get_chain_fee_config(chain)
    side_key = str(side or "").upper()
    if side_key not in ("BUY", "SELL"):
        raise ValueError("Side must be BUY or SELL.")
    payload = {
        "chain": config["chain"],
        "side": side_key,
        "fee_bps": FEE_BPS,
        "fee_percent": FEE_PERCENT,
        "configured": config["configured"],
        "status": config["status"],
        "receiving_wallet": config["receiving_wallet"],
        "currency": config["currency"],
        "token_contract": config["token_contract"],
        "decimals": config["decimals"],
        "estimated": bool(estimated),
        "fee_amount": None,
        "fee_usd": None,
        "reason": config["reason"],
        "notice": (
            "A 1% HUNTX platform fee applies to every confirmed BUY and SELL. "
            "The final fee is calculated from the actual confirmed on-chain execution value. "
            "Failed, reverted or cancelled transactions are never charged. "
            "Network gas and router fees are separate and are not part of the HUNTX fee."
        ),
    }
    if actual_or_estimated_amount is not None and config["decimals"] is not None:
        fee_amount = calculate_fee_amount(actual_or_estimated_amount, config["chain"])
        payload["fee_amount"] = format(fee_amount, "f")
        if price_usd is not None:
            payload["fee_usd"] = calculate_fee_usd(fee_amount, price_usd)
    return payload


def sol_tx_fee_lamports(actual_sol_atomic, chain="solana"):
    """1% of an actual SOL-denominated amount (lamports), rounded down."""
    config = get_chain_fee_config(chain)
    if config["decimals"] != 9 or config["token_contract"]:
        raise FeeNotConfigured("Solana fee must be configured in native SOL for lamport collection.")
    atomic = int(actual_sol_atomic)
    if atomic < 0:
        raise ValueError("Actual SOL amount cannot be negative.")
    fee = (Decimal(atomic) * Decimal(FEE_BPS) / Decimal(10000)).to_integral_value(rounding=ROUND_DOWN)
    return int(fee)


def build_unsigned_solana_transfer_v0(payer, recipient, lamports, blockhash):
    """Build an unsigned v0 Solana transaction with one System transfer."""
    from solders.hash import Hash
    from solders.message import MessageV0
    from solders.pubkey import Pubkey
    from solders.signature import Signature
    from solders.system_program import TransferParams, transfer
    from solders.transaction import VersionedTransaction

    if int(lamports) <= 0:
        raise ValueError("Transfer amount must be positive.")
    payer_key = Pubkey.from_string(payer)
    recipient_key = Pubkey.from_string(recipient)
    ix = transfer(TransferParams(from_pubkey=payer_key, to_pubkey=recipient_key, lamports=int(lamports)))
    message = MessageV0.try_compile(payer_key, [ix], [], Hash.from_string(blockhash))
    unsigned = VersionedTransaction.populate(
        message, [Signature.default()] * int(message.header.num_required_signatures)
    )
    return base64.b64encode(bytes(unsigned)).decode("ascii")


def solana_fee_tx_received_lamports(tx, fee_wallet, expected_lamports):
    """Verify a confirmed Solana transaction paid at least expected lamports net to the fee wallet."""
    if not tx:
        raise FeeVerificationError("Fee transaction is not indexed yet.")
    meta = tx.get("meta") or {}
    if meta.get("err") is not None:
        raise FeeVerificationError("Fee transaction failed on-chain; no fee was collected.")
    message = (tx.get("transaction") or {}).get("message") or {}
    keys = message.get("accountKeys") or []
    key_strings = [item.get("pubkey") if isinstance(item, dict) else str(item) for item in keys]
    if fee_wallet not in key_strings:
        raise FeeVerificationError("Confirmed transaction does not pay the configured fee wallet.")
    index = key_strings.index(fee_wallet)
    pre = meta.get("preBalances") or []
    post = meta.get("postBalances") or []
    if index >= len(pre) or index >= len(post):
        raise FeeVerificationError("Confirmed transaction is missing fee wallet balance data.")
    received = int(post[index]) - int(pre[index])
    if received < int(expected_lamports):
        raise FeeVerificationError(
            "Confirmed fee payment is below the required 1% amount ("
            + str(received) + " < " + str(int(expected_lamports)) + " lamports)."
        )
    return received


def _evm_rpc(rpc_url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = Request(
        rpc_url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "HUNTX-AI/1.0"},
        method="POST",
    )
    with urlopen(request, timeout=20) as response:
        data = json.loads(response.read().decode("utf-8"))
    if data.get("error"):
        raise FeeVerificationError("EVM RPC error: " + str(data["error"])[:180])
    return data.get("result")


def verify_evm_fee_transfer(chain, fee_tx_hash, expected_fee_atomic):
    """Verify a confirmed Ethereum/BNB Chain fee transfer to the configured fee wallet.

    For a native fee currency the transaction must send at least the fee to the
    fee wallet. For a configured ERC-20/BEP-20 fee token, receipt Transfer logs
    from that exact token contract to the fee wallet are summed. Reverted or
    missing transactions raise FeeVerificationError.
    """
    config = require_chain_fee_config(chain)
    chain_key = config["chain"]
    if chain_key not in ("ethereum", "bsc"):
        raise ValueError("EVM fee verification supports ethereum and bsc only.")
    if not fee_tx_hash or not EVM_TX_HASH_RE.fullmatch(str(fee_tx_hash)):
        raise FeeVerificationError("A valid 0x-prefixed 32-byte fee transaction hash is required.")
    rpc_env = "ETH_RPC_URL" if chain_key == "ethereum" else "BSC_RPC_URL"
    rpc_url = _env(rpc_env)
    if not rpc_url:
        raise FeeNotConfigured(rpc_env + " is missing; " + chain_key + " fee collection is NOT CONFIGURED.")
    receipt = _evm_rpc(rpc_url, "eth_getTransactionReceipt", [fee_tx_hash])
    if not receipt:
        raise FeeVerificationError("Fee transaction receipt is not available yet.")
    status = receipt.get("status")
    try:
        success = int(status, 16) == 1 if isinstance(status, str) else int(status) == 1
    except (TypeError, ValueError):
        success = False
    if not success:
        raise FeeVerificationError("Fee transaction reverted or failed on-chain; no fee was collected.")
    block_number = receipt.get("blockNumber")
    fee_wallet = config["receiving_wallet"].lower()
    expected = int(expected_fee_atomic)
    if config["token_contract"]:
        contract = config["token_contract"].lower()
        received = 0
        for log in receipt.get("logs") or []:
            if str(log.get("address") or "").lower() != contract:
                continue
            topics = log.get("topics") or []
            if len(topics) < 3 or str(topics[0]).lower() != TRANSFER_TOPIC:
                continue
            to_topic = str(topics[2]).lower()
            if to_topic[-40:] != fee_wallet[2:]:
                continue
            try:
                received += int(str(log.get("data") or "0x0"), 16)
            except ValueError:
                continue
        if received < expected:
            raise FeeVerificationError(
                "Confirmed token fee transfer is below the required 1% amount ("
                + str(received) + " < " + str(expected) + ")."
            )
        return {"verified": True, "received_atomic": received, "block_number": block_number, "fee_tx_hash": fee_tx_hash}
    tx = _evm_rpc(rpc_url, "eth_getTransactionByHash", [fee_tx_hash])
    if not tx:
        raise FeeVerificationError("Fee transaction is not available yet.")
    if str(tx.get("to") or "").lower() != fee_wallet:
        raise FeeVerificationError("Confirmed transaction does not send the native fee to the configured fee wallet.")
    try:
        received = int(str(tx.get("value") or "0x0"), 16)
    except ValueError:
        received = 0
    if received < expected:
        raise FeeVerificationError(
            "Confirmed native fee transfer is below the required 1% amount ("
            + str(received) + " < " + str(expected) + ")."
        )
    return {"verified": True, "received_atomic": received, "block_number": block_number, "fee_tx_hash": fee_tx_hash}
