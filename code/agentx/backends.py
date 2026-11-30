"""Search backends. Every call is counted against the request's search budget.

- `LocalBackend` wraps the harness's `tools.search` (the kit's search.py), which counts itself.
  This is the only backend used for any number we report.
- `RezolveBackend` is an OPTIONAL adapter for an external product-search API (written against
  Rezolve Labs' product-discovery search). The revised problem statement no longer requires
  any vendor service, the adapter has never been run against a live account, and nothing in
  the agent depends on it. It stays off unless AGENTX_SEARCH=rezolve and both keys are set,
  and it calls `tools.record_search()` once per HTTP call, as the kit requires.

Both return `(products, complete)`: a list of product dicts and whether the list holds every
match (local: fewer than k came back; external: `hasMore` is false).
"""
import json
import os
import urllib.request

REZOLVE_API = os.environ.get("REZOLVE_API_BASE", "https://api.rezolvelabs.com/api/v1")


class LocalBackend:
    name = "local"

    def __init__(self, tools):
        self.tools = tools

    def search(self, query="", filters=None, k=10):
        hits = self.tools.search(query=query, filters=filters, k=k + 1)
        return hits[:k], len(hits) <= k


class RezolveBackend:
    """Optional, untested: Rezolve Labs `product-discovery/search`. Needs REZOLVE_API_KEY and
    REZOLVE_KB_ID. Not required by the competition and not used for any reported result."""

    name = "rezolve"

    def __init__(self, tools, api_key=None, kb_id=None, timeout=10):
        self.tools = tools
        self.key = api_key or os.environ["REZOLVE_API_KEY"]
        self.kb = kb_id or os.environ["REZOLVE_KB_ID"]
        self.timeout = timeout

    @staticmethod
    def _filters(filters):
        out = {}
        for k, v in (filters or {}).items():
            if v is None:
                continue
            if k == "max_price":
                out["price_lte"] = v
            elif k == "min_price":
                out["price_gte"] = v
            else:
                out[k] = v
        return out

    @staticmethod
    def _row(item):
        """Flatten one search result into a catalogue-shaped dict (best effort on field names)."""
        row = {}
        for src in (item.get("metadata") or {}, item.get("fields") or {}, item.get("data") or {}, item):
            if isinstance(src, dict):
                for k, v in src.items():
                    row.setdefault(k, v)
        row["product_id"] = str(row.get("product_id") or row.get("id"))
        try:
            row["price"] = int(float(row.get("price", 0)))
        except (TypeError, ValueError):
            row["price"] = 0
        for k in ("category", "colour", "size", "brand", "title", "description"):
            row[k] = "" if row.get(k) is None else str(row.get(k))
        return row

    def search(self, query="", filters=None, k=10):
        body = {"knowledgeBaseId": self.kb, "query": query or " ".join(
            str(v) for v in (filters or {}).values() if v is not None) or "product",
            "filters": self._filters(filters), "limit": k}
        req = urllib.request.Request(
            f"{REZOLVE_API}/product-discovery/search", data=json.dumps(body).encode(),
            headers={"X-API-KEY": self.key, "Content-Type": "application/json"}, method="POST")
        self.tools.record_search(1)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            payload = json.load(resp)
        data = payload.get("data", payload)
        items = data.get("results") or data.get("items") or data.get("products") or []
        return [self._row(x) for x in items][:k], not data.get("hasMore", False)


class FallbackBackend:
    """Rezolve first; if a call fails (network, quota, schema), answer from the local search so
    a request never goes unanswered. Both calls are counted."""

    name = "rezolve+local"

    def __init__(self, primary, backup):
        self.primary, self.backup = primary, backup

    def search(self, query="", filters=None, k=10):
        try:
            return self.primary.search(query=query, filters=filters, k=k)
        except Exception:
            return self.backup.search(query=query, filters=filters, k=k)


def make_backend(tools):
    """Default: the kit's local search (no network, no cost). The optional external adapter is
    used only when AGENTX_SEARCH=rezolve and REZOLVE_API_KEY and REZOLVE_KB_ID are all set."""
    choice = os.environ.get("AGENTX_SEARCH", "local").lower()
    if choice == "rezolve" and os.environ.get("REZOLVE_API_KEY") and os.environ.get("REZOLVE_KB_ID"):
        return FallbackBackend(RezolveBackend(tools), LocalBackend(tools))
    return LocalBackend(tools)
