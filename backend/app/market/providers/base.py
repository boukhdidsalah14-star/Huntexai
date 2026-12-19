"""Provider interface. Implement this to add or replace a market-data source.

A provider returns normalised tokens (see ``app.market.normalize``). It must
raise ``ProviderError`` when it cannot get real data. It must never return
placeholder values.
"""
from __future__ import annotations

import json
from urllib.request import Request, urlopen

USER_AGENT = "HUNTX-AI/0.3 (+market data)"


class ProviderError(Exception):
    """Raised when a provider cannot return real data."""


class MarketProvider:
    name = "provider"
    #: Set False for providers that need credentials which are not present.
    supports_search = False

    def configured(self):
        return True

    def universe(self):
        """Return ``(tokens, errors)`` for the discovery universe.

        ``errors`` maps feed name -> short message for feeds that failed.
        Raise ``ProviderError`` if nothing at all could be retrieved.
        """
        raise NotImplementedError

    def search(self, query):
        """Return normalised tokens matching ``query`` (only if ``supports_search``)."""
        raise ProviderError(self.name + " does not support search")


def default_fetch(headers=None, timeout=9):
    """Build a ``fetch(url) -> parsed JSON`` function using only the stdlib."""
    base_headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    base_headers.update(headers or {})

    def fetch(url):
        req = Request(url, headers=base_headers)
        try:
            with urlopen(req, timeout=timeout) as response:
                if response.status != 200:
                    raise ProviderError("upstream HTTP %s" % response.status)
                return json.loads(response.read().decode("utf-8"))
        except ProviderError:
            raise
        except Exception as exc:  # network errors, HTTP errors, bad JSON
            raise ProviderError(str(exc)[:160])

    return fetch
