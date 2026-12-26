"""Ethereum and BNB Chain (BSC) buyer-authorized trade execution helpers.

The buyer's own EVM wallet (EIP-1193, for example MetaMask) always signs and
broadcasts every transaction. This module only builds unsigned transactions
from a 0x AllowanceHolder Swap API v2 quote and verifies confirmed on-chain
results before HUNTX records a trade or calculates the 1% platform fee.
HUNTX never receives, stores or asks for a private key or seed phrase.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_DOWN
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app import fees as fee_engine

NATIVE_PSEUDO = "0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE"
EVM_CHAINS = {
    "ethereum": {
        "chain_id": 1,
        "name": "Ethereum",
        "native_currency": "ETH",
        "wrapped_native": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2",
        "rpc_env": "ETH_RPC_URL",
        "explorer_tx": "https://etherscan.io/tx/",
        "dexscreener_chain": "ethereum",
    },
    "bsc": {
        "chain_id": 56,
        "name": "BNB Chain",
        "native_currency": "BNB",
        "wrapped_native": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
        "rpc_env": "BSC_RPC_URL",
        "explorer_tx": "https://bscscan.com/tx/",
        "dexscreener_chain": "bsc",
    },
}
EVM_CHAIN_KEYS = ("ethereum", "bsc")
TX_HASH_RE = re.compile(r"^0x[a-fA-F0-9]{64}$")
ADDRESS_RE = re.compile(r"^0x[a-fA-F0-9]{40}$")


class EvmExecutionError(RuntimeError):
    """Base EVM execution error."""


class EvmNotConfigured(EvmExecutionError):
    """A required EVM provider or fee setting is missing or invalid."""


class EvmQuoteError(EvmExecutionError):
    """A swap quote could not be prepared or failed validation."""


class EvmVerificationError(EvmExecutionError):
    """A confirmed EVM transaction could not be verified."""


class EvmAuthorizationError(EvmVerificationError):
    """The transaction was not signed by the connected buyer wallet."""


class EvmPending(EvmExecutionError):
    """The transaction is submitted but not confirmed yet."""


def _env(name, default=""):
    value = os.getenv(name)
    if value is None:
        return default
    return str(value).strip() or default


def evm_chain(chain):
    key = fee_engine.normalize_chain(chain)
    if key not in EVM_CHAINS:
        raise ValueError("EVM execution supports ethereum and bsc only.")
    return key


def chain_config(chain):
    key = evm_chain(chain)
    return EVM_CHAINS[key]


def native_currency(chain):
    return chain_config(chain)["native_currency"]


def explorer_tx_url(chain, tx_hash):
    return chain_config(chain)["explorer_tx"] + str(tx_hash)


def is_address(value):
    if not isinstance(value, str):
        return False
    return bool(ADDRESS_RE.fullmatch(value)) and int(value, 16) != 0


def is_tx_hash(value):
    return isinstance(value, str) and bool(TX_HASH_RE.fullmatch(value))


def to_int(value, default=0):
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    text = str(value).strip()
    if not text:
        return default
    try:
        if text.lower().startswith("0x"):
            return int(text, 16)
        return int(Decimal(text))
    except (ValueError, InvalidOperation):
        return default


def _pad_uint(value):
    amount = int(value)
    if amount < 0:
        raise ValueError("ABI uint256 cannot be negative.")
    return format(amount, "064x")


def _pad_address(address):
    if not is_address(address):
        raise ValueError("Invalid EVM address.")
    return "0" * 24 + address.lower()[2:]


def encode_approve(spender, amount):
    return "0x095ea7b3" + _pad_address(spender) + _pad_uint(amount)


def encode_transfer(recipient, amount):
    return "0xa9059cbb" + _pad_address(recipient) + _pad_uint(amount)


def _http_json(url, headers=None, timeout=20):
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "HUNTX-AI/1.0",
            **(headers or {}),
        },
        method="GET",
    )
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def rpc(chain, method, params):
    config = chain_config(chain)
    rpc_url = _env(config["rpc_env"])
    if not rpc_url:
        raise EvmNotConfigured(config["rpc_env"] + " is missing; " + config["name"] + " is NOT CONFIGURED.")
    try:
        return fee_engine._evm_rpc(rpc_url, method, params)
    except fee_engine.FeeVerificationError as exc:
        raise EvmExecutionError(str(exc))


def required_confirmations():
    raw = _env("EVM_CONFIRMATIONS")
    if raw.isdigit():
        value = int(raw)
        if 1 <= value <= 64:
            return value
    return 1


def max_slippage_bps():
    raw = _env("EVM_MAX_SLIPPAGE_BPS")
    if raw.isdigit():
        value = int(raw)
        if 1 <= value <= 1000:
            return value
    return 100


def slippage_bps(requested=None):
    cap = max_slippage_bps()
    if requested is None or requested == "":
        return cap
    if isinstance(requested, bool) or not re.fullmatch(r"\d+", str(requested).strip()):
        raise ValueError("slippage_bps must be a positive integer.")
    value = int(str(requested).strip())
    if value < 1 or value > cap:
        raise ValueError("slippage_bps must be between 1 and the server maximum of " + str(cap) + " bps.")
    return value


def zerox_settings():
    key = _env("ZEROX_API_KEY")
    base = _env("ZEROX_API_URL", "https://api.0x.org").rstrip("/")
    return key, base


def zerox_configured():
    key, base = zerox_settings()
    return bool(key) and base.startswith("https://")


def get_evm_trade_status(chain):
    key = evm_chain(chain)
    config = EVM_CHAINS[key]
    fee_config = fee_engine.get_chain_fee_config(key)
    api_key, base = zerox_settings()
    rpc_url = _env(config["rpc_env"])
    reasons = []
    if not fee_config["configured"]:
        reasons.append(fee_config["reason"] or "Platform fee configuration is incomplete")
    if not api_key:
        reasons.append("ZEROX_API_KEY is missing")
    if not base.startswith("https://"):
        reasons.append("ZEROX_API_URL must be an https URL")
    if not rpc_url:
        reasons.append(config["rpc_env"] + " is missing")
    configured = not reasons
    return {
        "chain": key,
        "chain_id": config["chain_id"],
        "name": config["name"],
        "native_currency": config["native_currency"],
        "configured": configured,
        "status": "CONFIGURED" if configured else "NOT_CONFIGURED",
        "reason": "; ".join(reasons) or None,
        "router": "0x AllowanceHolder Swap API v2",
        "quote_provider_configured": bool(api_key) and base.startswith("https://"),
        "rpc_configured": bool(rpc_url),
        "max_slippage_bps": max_slippage_bps(),
        "confirmations": required_confirmations(),
        "fee": fee_config,
        "wallet_authorization": "The buyer's own EVM wallet signs and broadcasts every transaction. HUNTX never receives the private key. The backend verifies the confirmed receipt, sender wallet, transaction target, calldata, value and token transfer logs.",
        "trade_page": "/evm-trade.html",
    }


def has_code(chain, address):
    code = rpc(chain, "eth_getCode", [address, "latest"])
    return bool(code) and str(code).lower() not in ("0x", "0x0")


def _eth_call(chain, to, data):
    return rpc(chain, "eth_call", [{"to": to, "data": data}, "latest"])


def erc20_decimals(chain, token):
    result = _eth_call(chain, token, "0x313ce567")
    decimals = to_int(result, -1)
    if decimals < 0 or decimals > 36:
        raise EvmExecutionError("Could not read valid ERC-20/BEP-20 decimals from this token contract.")
    return decimals


def erc20_balance_of(chain, token, owner):
    result = _eth_call(chain, token, "0x70a08231" + _pad_address(owner))
    if result in (None, "", "0x"):
        return 0
    return to_int(result, 0)


def best_dex_pair(chain, token):
    key = evm_chain(chain)
    config = EVM_CHAINS[key]
    try:
        pairs = _http_json(
            "https://api.dexscreener.com/tokens/v1/" + config["dexscreener_chain"] + "/" + token,
            timeout=12,
        )
    except Exception:
        return None
    candidates = []
    for pair in pairs if isinstance(pairs, list) else []:
        if not isinstance(pair, dict):
            continue
        base = pair.get("baseToken") or {}
        if str(base.get("address") or "").lower() != str(token).lower():
            continue
        candidates.append(pair)
    if not candidates:
        return None
    return max(candidates, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))


def fetch_native_usd_price(chain):
    key = evm_chain(chain)
    config = EVM_CHAINS[key]
    pair = best_dex_pair(key, config["wrapped_native"])
    try:
        price = Decimal(str((pair or {}).get("priceUsd")))
    except (InvalidOperation, ValueError):
        price = Decimal(0)
    if not price.is_finite() or price <= 0:
        raise EvmExecutionError("Could not verify live " + config["native_currency"] + "/USD price.")
    return float(price)


def fetch_token_metadata(chain, token):
    pair = best_dex_pair(chain, token)
    if not pair:
        return {}
    base = pair.get("baseToken") or {}
    return {
        "symbol": base.get("symbol") or None,
        "name": base.get("name") or None,
        "logo": ((pair.get("info") or {}).get("imageUrl")) or None,
        "pool_address": pair.get("pairAddress") or None,
    }


def _parse_quote_expiration(value):
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return datetime.fromtimestamp(int(value), timezone.utc)
        text = str(value).strip()
        if text.isdigit():
            return datetime.fromtimestamp(int(text), timezone.utc)
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def get_swap_quote(chain, sell_token, buy_token, sell_amount, taker, slippage):
    key = evm_chain(chain)
    config = EVM_CHAINS[key]
    if not is_address(taker):
        raise EvmQuoteError("A valid taker wallet address is required.")
    api_key, base = zerox_settings()
    if not api_key:
        raise EvmNotConfigured("ZEROX_API_KEY is missing; " + config["name"] + " trade execution is NOT CONFIGURED.")
    if not base.startswith("https://"):
        raise EvmNotConfigured("ZEROX_API_URL must be an https URL; " + config["name"] + " trade execution is NOT CONFIGURED.")
    sell = int(sell_amount)
    if sell <= 0:
        raise EvmQuoteError("Sell amount must be positive.")
    params = {
        "chainId": str(config["chain_id"]),
        "sellToken": sell_token,
        "buyToken": buy_token,
        "sellAmount": str(sell),
        "taker": taker,
        "slippageBps": str(int(slippage)),
    }
    url = base + "/swap/allowance-holder/quote?" + urlencode(params)
    try:
        payload = _http_json(url, headers={"0x-api-key": api_key, "0x-version": "v2"}, timeout=25)
    except Exception as exc:
        raise EvmQuoteError("0x quote request failed: " + str(exc)[:180])
    if not isinstance(payload, dict):
        raise EvmQuoteError("0x quote response was not valid JSON.")
    if payload.get("liquidityAvailable") is False:
        raise EvmQuoteError("No executable 0x route has liquidity for this token right now.")
    tx = payload.get("transaction") or {}
    to = str(tx.get("to") or "").strip()
    data = str(tx.get("data") or "").strip()
    if not is_address(to) or not data.lower().startswith("0x") or len(data) < 10:
        raise EvmQuoteError("0x quote did not return an executable transaction.")
    try:
        quoted_sell = int(str(payload.get("sellAmount") or sell))
        buy_amount = int(str(payload.get("buyAmount") or 0))
        min_buy_amount = int(str(payload.get("minBuyAmount") or 0))
    except (TypeError, ValueError):
        raise EvmQuoteError("0x quote returned invalid amount fields.")
    if quoted_sell != sell:
        raise EvmQuoteError("0x quote changed the requested sell amount.")
    if buy_amount <= 0 or min_buy_amount <= 0 or min_buy_amount > buy_amount:
        raise EvmQuoteError("0x quote did not return a valid slippage-protected output amount.")
    value = to_int(tx.get("value"), 0)
    gas = to_int(tx.get("gas"), 0)
    gas_price = to_int(tx.get("gasPrice"), 0)
    issues = payload.get("issues") or {}
    allowance_issue = issues.get("allowance")
    allowance = None
    if isinstance(allowance_issue, dict):
        spender = str(allowance_issue.get("spender") or payload.get("allowanceTarget") or "").strip()
        if is_address(spender):
            allowance = {"spender": spender, "actual": str(to_int(allowance_issue.get("actual"), 0))}
    allowance_target = str(payload.get("allowanceTarget") or "").strip() or None
    if allowance_target and not is_address(allowance_target):
        raise EvmQuoteError("0x quote returned an invalid allowance target.")
    return {
        "chain": key,
        "chain_id": config["chain_id"],
        "router": "0x AllowanceHolder Swap API v2",
        "sell_token": sell_token,
        "buy_token": buy_token,
        "sell_amount": str(quoted_sell),
        "buy_amount": str(buy_amount),
        "min_buy_amount": str(min_buy_amount),
        "transaction": {
            "to": to,
            "data": data,
            "value": str(value),
            "gas": str(gas) if gas > 0 else None,
            "gasPrice": str(gas_price) if gas_price > 0 else None,
        },
        "allowance_issue": allowance,
        "allowance_target": allowance_target,
        "expiration": _parse_quote_expiration(payload.get("expiration")),
        "block_number": str(payload.get("blockNumber") or "") or None,
        "zid": payload.get("zid"),
        "total_network_fee": str(payload.get("totalNetworkFee") or "") or None,
    }


def unsigned_swap_transaction(chain, quote, wallet):
    config = EVM_CHAINS[evm_chain(chain)]
    tx = quote["transaction"]
    payload = {
        "chainId": hex(config["chain_id"]),
        "from": wallet,
        "to": tx["to"],
        "data": tx["data"],
        "value": hex(to_int(tx.get("value"), 0)),
    }
    gas = to_int(tx.get("gas"), 0)
    if gas > 0:
        payload["gas"] = hex(gas)
    return payload


def build_approval_transaction(chain, token, spender, amount, wallet):
    config = EVM_CHAINS[evm_chain(chain)]
    return {
        "chainId": hex(config["chain_id"]),
        "from": wallet,
        "to": token,
        "value": "0x0",
        "data": encode_approve(spender, int(amount)),
    }


def build_fee_transfer_transaction(chain, fee_atomic, fee_wallet, token_contract, wallet):
    config = EVM_CHAINS[evm_chain(chain)]
    if int(fee_atomic) <= 0:
        raise ValueError("Fee amount must be positive.")
    if not is_address(wallet):
        raise ValueError("A valid fee payer wallet is required.")
    if token_contract:
        if not is_address(token_contract):
            raise ValueError("Invalid fee token contract.")
        return {
            "chainId": hex(config["chain_id"]),
            "kind": "ERC20_TRANSFER",
            "from": wallet,
            "to": token_contract,
            "value": "0x0",
            "data": encode_transfer(fee_wallet, int(fee_atomic)),
        }
    if not is_address(fee_wallet):
        raise ValueError("Invalid fee receiving wallet.")
    return {
        "chainId": hex(config["chain_id"]),
        "kind": "NATIVE_TRANSFER",
        "from": wallet,
        "to": fee_wallet,
        "value": hex(int(fee_atomic)),
        "data": "0x",
    }


def fee_currency_basis_from_native(chain, native_atomic, wallet, fee_config, slippage, native_price_usd):
    """Express a confirmed native trade value in the configured fee currency.

    Native fee currency: the basis is the actual confirmed native amount.
    ERC-20/BEP-20 fee currency: the actual native value is converted to the
    configured fee token with a live 0x quote, then the 1% fee is taken from
    that amount. The returned price is the implied USD price of one fee
    currency unit, used only for USD reporting.
    """
    key = evm_chain(chain)
    native_amount_atomic = int(native_atomic)
    if native_amount_atomic <= 0:
        raise EvmQuoteError("A positive confirmed native amount is required.")
    decimals = int(fee_config["decimals"])
    native_amount = Decimal(native_amount_atomic) / Decimal(10 ** 18)
    if not fee_config.get("token_contract"):
        return native_amount, float(native_price_usd), {"converted": False, "currency": fee_config["currency"]}
    quote = get_swap_quote(key, NATIVE_PSEUDO, fee_config["token_contract"], native_amount_atomic, wallet, slippage)
    token_atomic = int(quote["buy_amount"])
    if token_atomic <= 0:
        raise EvmQuoteError("Fee-token conversion returned no output amount.")
    amount = Decimal(token_atomic) / Decimal(10 ** decimals)
    usd_value = native_amount * Decimal(str(native_price_usd))
    if amount <= 0 or usd_value <= 0:
        raise EvmQuoteError("Could not price the configured fee token.")
    price_usd = float(usd_value / amount)
    return amount, price_usd, {
        "converted": True,
        "currency": fee_config["currency"],
        "token_contract": fee_config["token_contract"],
        "token_atomic": str(token_atomic),
        "conversion": "Actual confirmed native trade value converted with a live 0x quote into the configured fee token.",
    }


def parse_erc20_transfers(receipt, token_contract):
    if not receipt:
        return []
    contract = str(token_contract).lower()
    transfer_topic = fee_engine.TRANSFER_TOPIC.lower()
    rows = []
    for log in receipt.get("logs") or []:
        if not isinstance(log, dict):
            continue
        if str(log.get("address") or "").lower() != contract:
            continue
        topics = log.get("topics") or []
        if len(topics) < 3:
            continue
        if str(topics[0]).lower() != transfer_topic:
            continue
        try:
            sender = "0x" + str(topics[1])[-40:].lower()
            recipient = "0x" + str(topics[2])[-40:].lower()
            value = int(str(log.get("data") or "0x0"), 16)
        except (TypeError, ValueError):
            continue
        if value > 0:
            rows.append({"from": sender, "to": recipient, "value": value})
    return rows


def get_transaction_receipt(chain, tx_hash):
    return rpc(chain, "eth_getTransactionReceipt", [tx_hash])


def get_transaction(chain, tx_hash):
    return rpc(chain, "eth_getTransactionByHash", [tx_hash])


def get_block_number(chain):
    return to_int(rpc(chain, "eth_blockNumber", []), 0)


def get_balance_at(chain, address, block_number):
    return to_int(rpc(chain, "eth_getBalance", [address, hex(int(block_number))]), -1)


def verify_confirmed_swap(chain, quote_snapshot, wallet, token_address, side, token_amount_atomic, token_decimals, tx_hash):
    """Verify a buyer-authorized swap transaction after it is mined.

    Raises EvmPending when not mined yet, EvmAuthorizationError when the
    transaction was not sent by the connected wallet, and
    EvmVerificationError when it failed, does not match the prepared order or
    does not show the expected token transfer. On success returns the actual
    confirmed token quantity and the actual native trade value (BUY amount or
    SELL proceeds, excluding network gas).
    """
    key = evm_chain(chain)
    config = EVM_CHAINS[key]
    if not is_tx_hash(tx_hash):
        raise EvmVerificationError("A valid 0x-prefixed 32-byte transaction hash is required.")
    receipt = get_transaction_receipt(key, tx_hash)
    if not receipt:
        raise EvmPending("The transaction is not mined or indexed yet. Retry confirmation shortly.")
    status = receipt.get("status")
    try:
        success = int(status, 16) == 1 if isinstance(status, str) else int(status) == 1
    except (TypeError, ValueError):
        success = False
    if not success:
        raise EvmVerificationError("The transaction reverted or failed on-chain; no trade is recorded and no fee is charged.")
    block_number = to_int(receipt.get("blockNumber"), 0)
    if block_number <= 0:
        raise EvmPending("The transaction receipt has no block number yet. Retry confirmation shortly.")
    confirmations = required_confirmations()
    if confirmations > 1:
        latest = get_block_number(key)
        if latest - block_number + 1 < confirmations:
            raise EvmPending(
                "The transaction is mined and waiting for confirmations ("
                + str(max(0, latest - block_number + 1)) + "/" + str(confirmations) + ")."
            )
    tx = get_transaction(key, tx_hash)
    if not tx:
        raise EvmPending("The transaction is not available yet. Retry confirmation shortly.")
    sender = str(tx.get("from") or "").lower()
    if sender != wallet.lower():
        raise EvmAuthorizationError("The confirmed transaction was not signed by the connected buyer wallet. No trade was recorded.")
    expected_to = str(quote_snapshot.get("to") or "").lower()
    if str(tx.get("to") or "").lower() != expected_to:
        raise EvmVerificationError("The confirmed transaction target does not match the prepared swap order.")
    expected_data = str(quote_snapshot.get("data") or "").strip().lower()
    actual_data = str(tx.get("input") or tx.get("data") or "").strip().lower()
    if not expected_data or actual_data != expected_data:
        raise EvmVerificationError("The confirmed transaction calldata does not match the prepared swap order.")
    expected_value = to_int(quote_snapshot.get("value"), 0)
    actual_value = to_int(tx.get("value"), 0)
    if actual_value != expected_value:
        raise EvmVerificationError("The confirmed transaction native value does not match the prepared swap order.")
    if tx.get("chainId") not in (None, ""):
        actual_chain = to_int(tx.get("chainId"), -1)
        if actual_chain != config["chain_id"]:
            raise EvmVerificationError("The confirmed transaction is on a different chain.")
    transfers = parse_erc20_transfers(receipt, token_address)
    side_key = str(side).upper()
    if side_key == "BUY":
        received = sum(item["value"] for item in transfers if item["to"] == wallet.lower())
        minimum = int(quote_snapshot.get("min_buy_amount") or 0)
        if received <= 0:
            raise EvmVerificationError("The confirmed transaction shows no token transfer to the connected wallet.")
        if minimum <= 0 or received < minimum:
            raise EvmVerificationError("Received token amount is below the slippage-protected minimum from the prepared quote.")
        actual_token_atomic = received
        native_basis_atomic = expected_value
        if native_basis_atomic <= 0:
            raise EvmVerificationError("The confirmed BUY transaction did not spend native " + config["native_currency"] + ".")
    elif side_key == "SELL":
        sold = sum(item["value"] for item in transfers if item["from"] == wallet.lower())
        required_sold = int(token_amount_atomic)
        if sold <= 0:
            raise EvmVerificationError("The confirmed transaction shows no token transfer from the connected wallet.")
        if sold < required_sold:
            raise EvmVerificationError("Sold token amount is below the amount authorized in the prepared order.")
        if actual_value != 0:
            raise EvmVerificationError("The confirmed SELL transaction must not send native value.")
        actual_token_atomic = sold
        pre_balance = get_balance_at(key, wallet, block_number - 1)
        post_balance = get_balance_at(key, wallet, block_number)
        if pre_balance < 0 or post_balance < 0:
            raise EvmVerificationError("Could not read wallet native balance effects for the confirmed SELL transaction.")
        gas_used = to_int(receipt.get("gasUsed"), 0)
        gas_price = to_int(receipt.get("effectiveGasPrice"), 0) or to_int(tx.get("gasPrice"), 0)
        if gas_used <= 0 or gas_price <= 0:
            raise EvmVerificationError("The confirmed transaction is missing gas data required to calculate actual SELL proceeds.")
        gas_cost = gas_used * gas_price
        native_basis_atomic = post_balance - pre_balance + gas_cost
        if native_basis_atomic <= 0:
            raise EvmVerificationError("Could not verify positive native " + config["native_currency"] + " SELL proceeds on-chain.")
    else:
        raise EvmVerificationError("Side must be BUY or SELL.")
    if actual_token_atomic <= 0:
        raise EvmVerificationError("Could not verify the actual executed token quantity.")
    return {
        "tx_hash": tx_hash.lower(),
        "block_number": block_number,
        "confirmations": max(1, get_block_number(key) - block_number + 1) if confirmations > 1 else 1,
        "sender": sender,
        "token_amount_atomic": str(actual_token_atomic),
        "token_decimals": int(token_decimals),
        "native_basis_atomic": str(native_basis_atomic),
        "native_currency": config["native_currency"],
        "token_transfer_count": len(transfers),
        "receipt_status": 1,
    }
