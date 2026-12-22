"""Optional language-model answers for open questions the intent router cannot handle.

Works with any OpenAI-compatible chat endpoint, including free tiers. Off unless all three settings exist.
Only the typed question is sent: no account, wallet or trade data. The model gets no tools, so it cannot
act on anything.
"""
import json
import os
from urllib.request import Request, urlopen

LANGUAGES = {"en": "English", "fr": "French", "ar": "Arabic"}


def _post(url, payload, key, timeout=20):
    req = Request(url, data=json.dumps(payload).encode(), method="POST",
                  headers={"Content-Type": "application/json", "Authorization": "Bearer " + key, "User-Agent": "HUNTX-AI/1.0"})
    with urlopen(req, timeout=timeout) as response:
        return json.loads(response.read(200_000).decode("utf-8"))


def settings():
    base = os.getenv("ASSISTANT_LLM_BASE_URL", "").strip().rstrip("/")
    key = os.getenv("ASSISTANT_LLM_API_KEY", "").strip()
    model = os.getenv("ASSISTANT_LLM_MODEL", "").strip()
    return (base, key, model) if base.startswith("https://") and key and model else None


def system_prompt(persona, language):
    return (f"You are {persona['name']}, the HUNTX AI assistant. Style: {persona['style']}. "
            f"Reply in {LANGUAGES.get(language, 'English')}, in at most 120 words, as plain spoken text. "
            "HUNTX screens: Home, Market (gainers, losers, new, scan, charts), Wallet (public wallet analysis), X search, "
            "Global search, AI (this Command Center), Signals (premium SMA 9/21 crossover setups), Auto (wallet-approved "
            "trades, risk limits, emergency stop), Account (trial, notifications, biometric lock). "
            "Trades are approved in the user's own wallet with a 1% fee per successful trade; unattended trading is off. "
            "You have NO live data and cannot act. Never state prices, statistics, accuracy figures or facts about a "
            "specific token or wallet; tell the user to paste its address so HUNTX can check it. Never give buy or sell "
            "recommendations. Never ask for seed phrases, private keys or passwords.")


def answer(question, persona, language, post=_post):
    """Returns the reply text, or None when unconfigured or the provider fails."""
    config = settings()
    if not config:
        return None
    base, key, model = config
    try:
        data = post(base + "/chat/completions", {"model": model, "max_tokens": 400, "messages": [
            {"role": "system", "content": system_prompt(persona, language)},
            {"role": "user", "content": question}]}, key)
        text = str(data["choices"][0]["message"]["content"] or "").strip()
    except Exception:
        return None
    return text[:1200] or None
