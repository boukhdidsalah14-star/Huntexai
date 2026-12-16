"""Public Solana wallet overview. This endpoint never accepts seed phrases or private keys."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
import json, re, time

router = APIRouter(prefix="/wallet", tags=["wallet"])
RPC = "https://api.mainnet-beta.solana.com"
TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
_CACHE = {}

def _rpc(method, params):
    body = json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode()
    req = Request(RPC, data=body, headers={"Content-Type":"application/json","User-Agent":"HUNTX-AI/0.2"})
    with urlopen(req, timeout=12) as response:
        data = json.loads(response.read().decode())
    if data.get("error"):
        raise RuntimeError(str(data["error"])[:180])
    return data.get("result")

@router.get("/solana/{address}")
def solana_wallet(address: str):
    if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", address):
        raise HTTPException(400, "Enter a valid public Solana wallet address.")
    cached = _CACHE.get(address)
    if cached and time.time() - cached["at"] < 60:
        return {**cached["data"], "cacheHit": True}
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            balance_f = pool.submit(_rpc, "getBalance", [address, {"commitment":"confirmed"}])
            tokens_f = pool.submit(_rpc, "getTokenAccountsByOwner", [address, {"programId":TOKEN_PROGRAM}, {"encoding":"jsonParsed","commitment":"confirmed"}])
            sigs_f = pool.submit(_rpc, "getSignaturesForAddress", [address, {"limit":30,"commitment":"confirmed"}])
            balance = balance_f.result()
            token_result = tokens_f.result()
            signatures = sigs_f.result() or []
        sol = (balance or {}).get("value", 0) / 1_000_000_000
        holdings = []
        for item in (token_result or {}).get("value", []):
            try:
                info = item["account"]["data"]["parsed"]["info"]
                amount = info.get("tokenAmount") or {}
                ui = amount.get("uiAmount")
                if ui is None:
                    ui = float(amount.get("uiAmountString") or 0)
                if float(ui or 0) > 0:
                    holdings.append({"mint":info.get("mint"),"amount":ui,"decimals":amount.get("decimals",0)})
            except Exception:
                continue
        # Enrich token accounts with public DEX prices where available.
        mint_list = [h["mint"] for h in holdings[:30] if h.get("mint")]
        market_by_mint = {}
        if mint_list:
            try:
                req = Request("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mint_list),
                              headers={"User-Agent":"HUNTX-AI/0.2","Accept":"application/json"})
                with urlopen(req, timeout=9) as response:
                    pairs = json.loads(response.read().decode("utf-8"))
                for pair in pairs or []:
                    base = pair.get("baseToken") or {}
                    mint = base.get("address")
                    if not mint:
                        continue
                    current = market_by_mint.get(mint)
                    if not current or float((pair.get("liquidity") or {}).get("usd") or 0) > float((current.get("liquidity") or {}).get("usd") or 0):
                        market_by_mint[mint] = pair
            except Exception:
                pass
        token_value_total = 0.0
        for holding in holdings:
            pair = market_by_mint.get(holding.get("mint"), {})
            base = pair.get("baseToken") or {}
            price = float(pair.get("priceUsd") or 0)
            holding["symbol"] = base.get("symbol")
            holding["name"] = base.get("name")
            holding["logo"] = (pair.get("info") or {}).get("imageUrl")
            holding["priceUsd"] = price or None
            holding["change24h"] = (pair.get("priceChange") or {}).get("h24")
            holding["estimatedValueUsd"] = float(holding.get("amount") or 0) * price if price else None
            if holding["estimatedValueUsd"] is not None:
                token_value_total += holding["estimatedValueUsd"]
        recent = [{"signature":s.get("signature"),"slot":s.get("slot"),"blockTime":s.get("blockTime"),"success":s.get("err") is None} for s in signatures]
        successful = sum(1 for s in recent if s["success"])
        last = next((s.get("blockTime") for s in recent if s.get("blockTime")), None)
        data = {
            "ok": True, "chain":"solana", "address":address,
            "solBalance":sol, "tokenCount":len(holdings), "tokenHoldings":holdings[:40], "tokenPortfolioValueUsd":round(token_value_total, 2),
            "recentTransactionCount":len(recent), "successfulRecentTransactions":successful,
            "failedRecentTransactions":len(recent)-successful,
            "lastActivity":datetime.fromtimestamp(last,timezone.utc).isoformat() if last else None,
            "recentTransactions":recent[:12],
            "notice":"Public on-chain snapshot. Token USD values are estimates where DEX prices are available; historical PnL, wallet labels and smart-money attribution are not provided by this basic RPC scan."
        }
        _CACHE[address] = {"at":time.time(),"data":data}
        return {**data,"cacheHit":False}
    except Exception as exc:
        raise HTTPException(502, "Solana public RPC unavailable: " + str(exc)[:140])
