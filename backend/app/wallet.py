"""Live public Solana wallet and token intelligence.

Only public addresses are accepted. No seed phrases, private keys or signed
transactions are requested or stored. Values are estimates from live DEX quotes.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode
from fastapi import APIRouter, HTTPException
import json
import math
import os
import re
import time

router = APIRouter(prefix="/wallet", tags=["wallet"])
DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
TOKEN_PROGRAMS = (
    ("spl-token", "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"),
    ("token-2022", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"),
)
WRAPPED_SOL_MINT = "So11111111111111111111111111111111111111112"
ADDR = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
_CACHE = {}
_CACHE_TTL = 45
_RPC_TIMEOUT = 12


def _rpc_urls():
    configured = os.getenv("SOLANA_RPC_URL") or os.getenv("SOLANA_RPC") or ""
    urls = [configured.strip(), DEFAULT_RPC, "https://solana-rpc.publicnode.com"]
    return list(dict.fromkeys(url for url in urls if url))


def _rpc(method, params):
    """Try the configured RPC first, then independent public mainnet endpoints."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    errors = []
    for endpoint in _rpc_urls():
        try:
            req = Request(endpoint, data=body, headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "HUNTX-AI/0.3",
            })
            with urlopen(req, timeout=_RPC_TIMEOUT) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("error"):
                raise RuntimeError("RPC returned an error")
            return data.get("result")
        except Exception as exc:
            errors.append(type(exc).__name__)
    raise RuntimeError("All configured Solana RPC endpoints failed (" + ", ".join(errors[:3]) + ").")


def _number(value):
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _market_pairs(mints):
    """Fetch public DEX pair quotes in bounded batches; keep the deepest pair per mint."""
    result = {}
    unique = list(dict.fromkeys(mint for mint in mints if mint))
    for offset in range(0, min(len(unique), 120), 30):
        batch = unique[offset:offset + 30]
        try:
            url = "https://api.dexscreener.com/tokens/v1/solana/" + ",".join(quote(x, safe="") for x in batch)
            req = Request(url, headers={"User-Agent": "HUNTX-AI/0.3", "Accept": "application/json"})
            with urlopen(req, timeout=10) as response:
                pairs = json.loads(response.read().decode("utf-8"))
            for pair in pairs if isinstance(pairs, list) else []:
                base = pair.get("baseToken") or {}
                mint = base.get("address")
                if not mint or mint not in batch:
                    continue
                liquidity = _number((pair.get("liquidity") or {}).get("usd")) or 0
                previous = result.get(mint)
                previous_liquidity = _number((previous.get("liquidity") or {}).get("usd")) or 0 if previous else -1
                if previous is None or liquidity > previous_liquidity:
                    result[mint] = pair
        except Exception:
            continue
    return result


def _aggregate_token_accounts(results):
    """Aggregate multiple associated token accounts by mint without losing precision."""
    totals = {}
    for result in results:
        for item in (result or {}).get("value", []):
            try:
                info = item["account"]["data"]["parsed"]["info"]
                amount = info.get("tokenAmount") or {}
                raw = Decimal(str(amount.get("amount") or "0"))
                decimals = int(amount.get("decimals") or 0)
                mint = str(info.get("mint") or "")
                if not mint or raw <= 0 or decimals < 0 or decimals > 18:
                    continue
                row = totals.setdefault(mint, {"mint": mint, "_raw": Decimal(0), "decimals": decimals, "program": set()})
                if row["decimals"] != decimals:
                    continue
                row["_raw"] += raw
                row["program"].add("token-2022" if str((item.get("account") or {}).get("owner") or item.get("owner") or "") == TOKEN_PROGRAMS[1][1] else "spl-token")
            except (KeyError, TypeError, ValueError, InvalidOperation):
                continue
    holdings = []
    for row in totals.values():
        amount = row["_raw"] / (Decimal(10) ** row["decimals"])
        holdings.append({
            "mint": row["mint"], "amount": float(amount), "decimals": row["decimals"],
            "tokenPrograms": sorted(row["program"]),
        })
    return holdings


def _enrich_holdings(holdings):
    mints = [item["mint"] for item in holdings[:120] if item.get("mint")]
    market = _market_pairs(mints + [WRAPPED_SOL_MINT])
    priced_value = 0.0
    priced_count = 0
    for item in holdings:
        pair = market.get(item["mint"]) or {}
        base = pair.get("baseToken") or {}
        price = _number(pair.get("priceUsd"))
        if price is not None and price <= 0:
            price = None
        item.update({
            "symbol": base.get("symbol"), "name": base.get("name"),
            "logo": (pair.get("info") or {}).get("imageUrl"),
            "priceUsd": price, "change24h": _number((pair.get("priceChange") or {}).get("h24")),
            "liquidityUsd": _number((pair.get("liquidity") or {}).get("usd")),
            "estimatedValueUsd": round(item["amount"] * price, 8) if price is not None else None,
            "priceSource": "dexscreener" if price is not None else None,
        })
        if item["estimatedValueUsd"] is not None:
            priced_value += item["estimatedValueUsd"]
            priced_count += 1
    return market, priced_value, priced_count


def _wallet_snapshot(address):
    with ThreadPoolExecutor(max_workers=4) as pool:
        balance_f = pool.submit(_rpc, "getBalance", [address, {"commitment": "confirmed"}])
        signatures_f = pool.submit(_rpc, "getSignaturesForAddress", [address, {"limit": 30, "commitment": "confirmed"}])
        token_futures = [
            (name, pool.submit(_rpc, "getTokenAccountsByOwner", [address, {"programId": program_id},
                {"encoding": "jsonParsed", "commitment": "confirmed"}]))
            for name, program_id in TOKEN_PROGRAMS
        ]
        balance = balance_f.result()
        signatures = signatures_f.result() or []
        token_results, token_program_coverage = [], {}
        for name, future in token_futures:
            try:
                token_results.append(future.result())
                token_program_coverage[name] = "LIVE"
            except Exception:
                token_program_coverage[name] = "UNAVAILABLE"
        if not token_results:
            raise RuntimeError("Both Solana token account programs were unavailable.")
    lamports = int((balance or {}).get("value") or 0)
    sol = lamports / 1_000_000_000
    holdings = _aggregate_token_accounts(token_results)
    market, token_value, priced_count = _enrich_holdings(holdings)
    sol_pair = market.get(WRAPPED_SOL_MINT) or {}
    sol_price = _number(sol_pair.get("priceUsd"))
    if sol_price is not None and sol_price <= 0:
        sol_price = None
    sol_value = sol * sol_price if sol_price is not None else None
    recent = [{
        "signature": item.get("signature"), "slot": item.get("slot"),
        "blockTime": item.get("blockTime"), "success": item.get("err") is None,
    } for item in signatures]
    successful = sum(1 for item in recent if item["success"])
    last = next((item.get("blockTime") for item in recent if item.get("blockTime")), None)
    token_unpriced = max(0, len(holdings) - priced_count)
    unpriced_assets = token_unpriced + (1 if sol > 0 and sol_value is None else 0)
    total = token_value + (sol_value or 0)
    has_price = priced_count > 0 or sol_price is not None
    price_complete = unpriced_assets == 0
    data = {
        "ok": True, "chain": "solana", "address": address,
        "dataState": "LIVE", "dataSource": "Solana mainnet RPC",
        "scannedAt": datetime.now(timezone.utc).isoformat(),
        "solBalance": sol, "solPriceUsd": sol_price, "tokenProgramCoverage": token_program_coverage,
        "solEstimatedValueUsd": round(sol_value, 2) if sol_value is not None else None,
        "tokenCount": len(holdings), "tokenHoldings": holdings[:120],
        "tokenPortfolioValueUsd": round(token_value, 2),
        "portfolioValueUsd": round(total, 2) if sol_value is not None or priced_count else None,
        "pricedTokenCount": priced_count, "unpricedTokenCount": token_unpriced,
        "unpricedAssetCount": unpriced_assets, "portfolioValueComplete": price_complete,
        "priceState": "UNAVAILABLE" if not has_price else ("LIVE" if price_complete else "PARTIAL"),
        "priceSource": "DexScreener" if has_price else None,
        "recentTransactionCount": len(recent),
        "successfulRecentTransactions": successful,
        "failedRecentTransactions": len(recent) - successful,
        "lastActivity": datetime.fromtimestamp(last, timezone.utc).isoformat() if last else None,
        "recentTransactions": recent[:12],
        "notice": "Public on-chain snapshot. USD values are estimates only for assets with a current DEX quote; unpriced holdings are excluded. This is not historical PnL, wallet attribution or a security audit.",
    }
    return data


@router.get("/solana/{address}")
def solana_wallet(address: str):
    if not ADDR.fullmatch(address):
        raise HTTPException(400, "Enter a valid public Solana wallet address.")
    cached = _CACHE.get(address)
    if cached and time.time() - cached["at"] < _CACHE_TTL:
        return {**cached["data"], "cacheHit": True, "dataState": "CACHED"}
    try:
        data = _wallet_snapshot(address)
        _CACHE[address] = {"at": time.time(), "data": data}
        return {**data, "cacheHit": False}
    except Exception:
        raise HTTPException(502, "Solana wallet data is temporarily unavailable. Retry or configure a dedicated SOLANA_RPC_URL.")


@router.get("/token/solana/{mint}")
def solana_token(mint: str):
    if not ADDR.fullmatch(mint):
        raise HTTPException(400, "Enter a valid public Solana token mint.")
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            info_f = pool.submit(_rpc, "getAccountInfo", [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}])
            supply_f = pool.submit(_rpc, "getTokenSupply", [mint, {"commitment": "confirmed"}])
            largest_f = pool.submit(_rpc, "getTokenLargestAccounts", [mint, {"commitment": "confirmed"}])
            account = info_f.result()
            supply_result = supply_f.result()
            largest_result = largest_f.result()
        value = (account or {}).get("value") or {}
        parsed = ((value.get("data") or {}).get("parsed") or {}).get("info") or {}
        if not value:
            raise HTTPException(404, "Token mint was not found on Solana mainnet.")
        supply_info = (supply_result or {}).get("value") or parsed
        supply_raw = _number(supply_info.get("amount"))
        decimals = int(supply_info.get("decimals") or parsed.get("decimals") or 0)
        largest = (largest_result or {}).get("value") or []
        top_accounts = []
        top_raw = 0.0
        for row in largest[:10]:
            amount = _number(row.get("amount"))
            if amount is not None:
                top_raw += amount
            top_accounts.append({"address": row.get("address"), "amount": amount, "decimals": row.get("decimals")})
        concentration = round(top_raw / supply_raw * 100, 2) if supply_raw and supply_raw > 0 else None
        pair = (_market_pairs([mint]).get(mint) or {})
        base = pair.get("baseToken") or {}
        price = _number(pair.get("priceUsd"))
        if price is not None and price <= 0:
            price = None
        return {
            "ok": True, "chain": "solana", "mint": mint,
            "name": base.get("name"), "symbol": base.get("symbol"),
            "logo": (pair.get("info") or {}).get("imageUrl"),
            "priceUsd": price, "change24h": _number((pair.get("priceChange") or {}).get("h24")),
            "liquidityUsd": _number((pair.get("liquidity") or {}).get("usd")),
            "volume24h": _number((pair.get("volume") or {}).get("h24")),
            "marketCap": _number(pair.get("marketCap") or pair.get("fdv")),
            "decimals": decimals,
            "supply": float(supply_raw / (10 ** decimals)) if supply_raw is not None else None,
            "mintAuthorityActive": parsed.get("mintAuthority") is not None if "mintAuthority" in parsed else None,
            "freezeAuthorityActive": parsed.get("freezeAuthority") is not None if "freezeAuthority" in parsed else None,
            "largest10TokenAccountsPercent": concentration,
            "largestTokenAccounts": top_accounts,
            "dataState": "LIVE", "dataSource": ["Solana mainnet RPC"] + (["DexScreener"] if pair else []),
            "scannedAt": datetime.now(timezone.utc).isoformat(),
            "notice": "Top-ten figure is the share held by the ten largest token accounts, not verified beneficial owners. Pool and exchange accounts may be included. Missing authority fields remain unverified.",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(502, "Solana token data is temporarily unavailable. Retry or configure a dedicated SOLANA_RPC_URL.")


EVM_ADDR = re.compile(r"^0x[0-9a-fA-F]{40}$")
EVM_CHAINS = {"ethereum": ("ETH", "ETHEREUM_RPC_URL", "https://ethereum-rpc.publicnode.com"),
              "bsc": ("BNB", "BSC_RPC_URL", "https://bsc-rpc.publicnode.com")}


def _evm_call(chain, method, params):
    _, env, public = EVM_CHAINS[chain]
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for endpoint in dict.fromkeys(x for x in (os.getenv(env, "").strip(), public) if x):
        try:
            request = Request(endpoint, data=body, headers={"Content-Type": "application/json", "User-Agent": "HUNTX-AI/0.3"})
            with urlopen(request, timeout=_RPC_TIMEOUT) as response:
                data = json.loads(response.read().decode("utf-8"))
            if data.get("result") is not None:
                return data["result"]
        except Exception:
            continue
    raise RuntimeError("no RPC endpoint answered")


def _ethplorer_request(chain, method, address, limit=10):
    """Keyless Ethplorer/Binplorer public indexer. freekey has strict shared rate limits."""
    hosts = {"ethereum": "https://api.ethplorer.io", "bsc": "https://api.binplorer.com"}
    api_key = os.getenv("ETHPLORER_API_KEY", "freekey").strip() or "freekey"
    params = {"apiKey": api_key}
    if method == "getAddressInfo":
        params["showTxsCount"] = "true"
    else:
        params["limit"] = str(limit)
    url = hosts[chain] + "/" + method + "/" + quote(address, safe="") + "?" + urlencode(params)
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "HUNTX-AI/1.0"})
    with urlopen(request, timeout=10) as response:
        payload = json.loads(response.read(1_500_000).decode("utf-8"))
    if isinstance(payload, dict) and payload.get("error"):
        raise RuntimeError(str(payload["error"].get("message") or "Indexer returned an error"))
    return payload


def _indexed_evm_wallet(chain, address):
    info = _ethplorer_request(chain, "getAddressInfo", address)
    history = _ethplorer_request(chain, "getAddressHistory", address, limit=12)
    tokens = []
    for item in info.get("tokens") or []:
        token = item.get("tokenInfo") or {}
        try:
            decimals = int(token.get("decimals") or 0)
            raw = item.get("rawBalance")
            amount = (Decimal(str(raw)) / (Decimal(10) ** decimals)) if raw is not None else Decimal(str(item.get("balance") or 0))
        except (InvalidOperation, TypeError, ValueError, OverflowError):
            continue
        if amount <= 0:
            continue
        price = None
        try:
            price = Decimal(str((token.get("price") or {}).get("rate")))
            if price <= 0:
                price = None
        except (InvalidOperation, TypeError, ValueError):
            price = None
        tokens.append({
            "address": token.get("address"), "symbol": token.get("symbol") or "UNKNOWN",
            "name": token.get("name"), "decimals": decimals, "amount": str(amount),
            "priceUsd": float(price) if price is not None else None,
            "estimatedValueUsd": float(amount * price) if price is not None else None,
            "logo": token.get("image"),
        })
    transactions = []
    for item in (history.get("operations") if isinstance(history, dict) else []) or []:
        token = item.get("tokenInfo") or {}
        transactions.append({
            "signature": item.get("transactionHash"), "timestamp": item.get("timestamp"),
            "type": item.get("type") or "transfer", "from": item.get("from"),
            "to": item.get("to"), "tokenSymbol": token.get("symbol"),
            "value": item.get("value"), "success": True, "status": "INDEXED",
        })
    native = info.get("ETH") or info.get("BNB") or {}
    native_balance = native.get("balance")
    if native_balance is None and native.get("rawBalance") is not None:
        native_balance = str(Decimal(str(native["rawBalance"])) / (Decimal(10) ** 18))
    return {
        "ok": True, "chain": chain, "address": address, "asset": EVM_CHAINS[chain][0],
        "nativeBalance": str(native_balance if native_balance is not None else "0"),
        "sentTransactionCount": info.get("countTxs"), "transactionCount": info.get("countTxs"),
        "tokenHoldings": tokens, "tokenCount": len(tokens),
        "portfolioValueUsd": sum((item["estimatedValueUsd"] or 0) for item in tokens),
        "recentTransactions": transactions, "historyCount": len(transactions),
        "dataState": "LIVE", "indexer": "Ethplorer" if chain == "ethereum" else "Binplorer",
        "scannedAt": datetime.now(timezone.utc).isoformat(),
        "notice": "Live indexed EVM wallet data from " + ("Ethplorer" if chain == "ethereum" else "Binplorer") +
                  ". Powered by Ethplorer/Binplorer public APIs. Token holdings are limited by the provider's free tier; token prices are estimates when supplied. Recent history contains indexed token operations, not a complete archive.",
    }


@router.get("/evm/{chain}/{address}")
def evm_wallet(chain: str, address: str):
    """Read-only EVM wallet snapshot with public indexer data and RPC fallback."""
    if chain not in EVM_CHAINS:
        raise HTTPException(400, "Chain must be ethereum or bsc.")
    if not EVM_ADDR.fullmatch(address):
        raise HTTPException(400, "Enter a valid public wallet address.")
    indexer_error = None
    try:
        return _indexed_evm_wallet(chain, address)
    except Exception as exc:
        indexer_error = type(exc).__name__
    try:
        balance = int(_evm_call(chain, "eth_getBalance", [address, "latest"]), 16)
        sent = int(_evm_call(chain, "eth_getTransactionCount", [address, "latest"]), 16)
    except Exception:
        raise HTTPException(502, "Live wallet data is unavailable from the public indexer and RPC. Retry later.")
    return {"ok": True, "chain": chain, "address": address, "asset": EVM_CHAINS[chain][0],
            "nativeBalance": str(Decimal(balance) / Decimal(10) ** 18), "sentTransactionCount": sent,
            "tokenHoldings": [], "tokenCount": 0, "recentTransactions": [],
            "dataState": "PARTIAL", "indexer": "UNAVAILABLE", "indexerError": indexer_error,
            "scannedAt": datetime.now(timezone.utc).isoformat(),
            "notice": "Public RPC fallback only: native balance and outbound transaction count are live. Token holdings and indexed history are unavailable because the public indexer did not respond."}
