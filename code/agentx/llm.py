"""Optional LLM filter extractor, used only when the rule parser cannot pin one product
from the full request (zero or several matches). Off by default; the agent runs fully
offline without it.

Configure with environment variables (no keys live in the repo):
    AGENTX_LLM_PROVIDER   none | openai | anthropic      (default none)
    AGENTX_LLM_MODEL      model name, e.g. gpt-4o-mini or a Claude model id
    AGENTX_LLM_API_KEY    key (falls back to OPENAI_API_KEY / ANTHROPIC_API_KEY)
    AGENTX_LLM_BASE_URL   for any OpenAI-compatible server (Groq, Together, Ollama, vLLM ...)
"""
import json
import os
import re
import urllib.request

PROMPT = """You extract shopping filters from an Indian e-commerce request (English or Hindi-English).
Allowed values:
category: {categories}
colour: {colours}
brand: {brands}
size: {sizes}
max_price: integer rupees or null.
If the shopper corrects themselves, keep only the corrected value. Unmentioned -> null.
Reply with one JSON object with keys category, colour, size, brand, max_price and nothing else.

Request: {text}"""


class LLMExtractor:
    def __init__(self, lex):
        self.lex = lex
        self.provider = os.environ.get("AGENTX_LLM_PROVIDER", "none").lower()
        self.model = os.environ.get("AGENTX_LLM_MODEL", "")
        self.key = os.environ.get("AGENTX_LLM_API_KEY") or os.environ.get(
            "ANTHROPIC_API_KEY" if self.provider == "anthropic" else "OPENAI_API_KEY", "")
        self.base = os.environ.get("AGENTX_LLM_BASE_URL", "")

    @property
    def enabled(self):
        return self.provider in ("openai", "anthropic") and bool(self.model) and (
            bool(self.key) or bool(self.base))

    def _post(self, url, body, headers):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)

    def extract(self, text):
        if not self.enabled:
            return None
        prompt = PROMPT.format(categories=", ".join(self.lex.categories),
                               colours=", ".join(self.lex.colours),
                               brands=", ".join(self.lex.brands),
                               sizes=", ".join(self.lex.sizes), text=text)
        try:
            if self.provider == "anthropic":
                out = self._post(self.base or "https://api.anthropic.com/v1/messages",
                                 {"model": self.model, "max_tokens": 200,
                                  "messages": [{"role": "user", "content": prompt}]},
                                 {"x-api-key": self.key, "anthropic-version": "2023-06-01"})
                reply = out["content"][0]["text"]
            else:
                base = (self.base or "https://api.openai.com/v1").rstrip("/")
                out = self._post(f"{base}/chat/completions",
                                 {"model": self.model, "temperature": 0,
                                  "messages": [{"role": "user", "content": prompt}]},
                                 {"Authorization": f"Bearer {self.key}"} if self.key else {})
                reply = out["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", reply, re.S)
            data = json.loads(m.group(0)) if m else {}
        except Exception:
            return None
        clean = {}
        for k, allowed in (("category", self.lex.categories), ("colour", self.lex.colours),
                           ("brand", self.lex.brands), ("size", self.lex.sizes)):
            v = data.get(k)
            clean[k] = next((a for a in allowed if v is not None and str(v).lower() == a.lower()), None)
        try:
            clean["max_price"] = int(data["max_price"]) if data.get("max_price") else None
        except (TypeError, ValueError):
            clean["max_price"] = None
        return clean
