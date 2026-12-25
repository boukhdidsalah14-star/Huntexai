"""Expo remote push sender. Respects per-device category preferences (explicit false disables a category).
Delivery needs an EAS project plus FCM/APNs credentials configured in Expo; this module only calls Expo's API.
"""
import json
from urllib.request import Request, urlopen

EXPO_URL = "https://exp.host/--/api/v2/push/send"
RECEIPTS_URL = "https://exp.host/--/api/v2/push/getReceipts"


def _post(url, payload, timeout=15):
    req = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def select_tokens(devices, category):
    """devices: iterable of (token, prefs_dict). Opt-out model: only an explicit False suppresses."""
    return [t for t, prefs in devices if prefs.get(category, True) is not False]


def send(devices, category, title, body, data=None, post=_post):
    tokens = select_tokens(devices, category)
    results = {"attempted": len(tokens), "accepted": 0, "errors": [], "invalid_tokens": [], "tickets": []}
    for i in range(0, len(tokens), 100):
        batch = tokens[i:i + 100]
        try:
            resp = post(EXPO_URL, [{"to": t, "title": title, "body": body, "data": data or {}, "sound": "default"} for t in batch])
        except Exception as exc:
            results["errors"].append(str(exc)[:160])
            continue
        for tok, ticket in zip(batch, resp.get("data", [])):
            if ticket.get("status") == "ok":
                results["accepted"] += 1
                if ticket.get("id"):
                    results["tickets"].append((ticket["id"], tok))
            else:
                results["errors"].append(ticket.get("message", "unknown")[:160])
                if (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
                    results["invalid_tokens"].append(tok)
    return results


def receipts(ticket_ids, post=_post):
    """Delivery outcome per ticket id. Ids Expo has not processed yet are simply absent."""
    try:
        return (post or _post)(RECEIPTS_URL, {"ids": list(ticket_ids)}).get("data") or {}
    except Exception:
        return {}
