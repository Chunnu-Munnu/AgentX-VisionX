"""AgentX Challenge 1 - Anticipatory Commerce. Team VISION-X (TM-0E3AB9FE986).

Entry point for the kit's evaluate.py:

    python ../data/ps1-anticipatory-commerce/evaluate.py --agent agent.py --log ../outputs/dev_results.jsonl

How it works, per word:
  1. Re-read the prefix with the incremental parser -> current filters (with a soft flag on
     guesses such as typo-corrected words), whether the tail is an unfinished phrase, and
     where corrections happened (last mention wins).
  2. As soon as the category is heard, run ONE faceted search (category only, k large) and keep
     the returned page as the candidate pool. Later words narrow the pool locally; a new search
     is only spent when the category changes (pages are cached per category).
  3. Commit gate. A product is a commit candidate only if it is the only product left using
     HARD evidence alone (soft guesses removed), the pool is complete, the tail is closed and
     no correction is waiting for its new value. Because the hard filters are a superset of
     the truth, such a candidate can only be wrong if the shopper later corrects something.
     The gate prices that risk: p_wrong comes from a small table of correction rates keyed by
     what has been said so far (fields still unstated, whether a correction already happened,
     the punctuation of the current word); the expected remaining share comes from the number
     of unstated fields. Commit when  (1 - p) * 0.6 * share - p * 1.0  > margin.
  4. finish() re-parses the full request and checks the committed product against it; if they
     disagree, the final answer is the product the full request pins down. Ties and misses are
     settled by leftover evidence (bare sizes, typo matches against the pool), the optional LLM
     re-read, then relaxing the least reliable filters.

All knobs are constructor arguments and AGENTX_* environment variables (see README).
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentx.backends import make_backend          # noqa: E402
from agentx.gate import CommitGate                # noqa: E402
from agentx.lexicon import Lexicon, default_catalogue_path, edit_distance  # noqa: E402
from agentx.llm import LLMExtractor               # noqa: E402
from agentx.parser import FIELDS, parse           # noqa: E402


# A request that ends on one of these words is mid-sentence: the next words add or change
# something ("... Loomsy. oh wait, I want L"), so the gate waits for them.
TRAILING_JOINERS = {"oh", "ohh", "and", "also", "btw", "plus", "but", "or", "so", "aur"}


def _env(name, default, cast=float):
    v = os.environ.get(name)
    return cast(v) if v not in (None, "") else default


class Agent:
    def __init__(self, tools, margin=None, words_per_field=None, tail_words=None,
                 max_searches=None, pool_k=None, hold_at_full_stop=None, gate=None):
        self.tools = tools
        self.backend = make_backend(tools)
        self.lex = Lexicon(default_catalogue_path())
        self.llm = LLMExtractor(self.lex)
        self.gate = gate or CommitGate(
            margin=margin if margin is not None else _env("AGENTX_MARGIN", None),
            words_per_field=words_per_field if words_per_field is not None else _env("AGENTX_WPF", None),
            tail_words=tail_words if tail_words is not None else _env("AGENTX_TAIL", None))
        self.hold_at_full_stop = bool(hold_at_full_stop if hold_at_full_stop is not None
                                      else _env("AGENTX_HOLD_STOP", 1, int))
        # search budget (stretch goal: tunable limit on wasted searches)
        self.max_searches = int(max_searches if max_searches is not None else _env("AGENTX_MAX_SEARCHES", 6, int))
        self.pool_k = int(pool_k if pool_k is not None else _env("AGENTX_POOL_K", 150, int))
        self.hold_on_hesitation = bool(_env("AGENTX_HOLD_HESITATION", 1, int))
        self.record = None              # set to a list to log gate decisions (tune_gate.py)

    # ------------------------------------------------------------------ lifecycle
    def start(self, request_id):
        self.rid = request_id
        self.words = []
        self.pages = {}                 # pool key -> (products, complete)
        self.pool, self.pool_key, self.pool_complete = None, None, False
        self.n_search = 0
        self.committed = None
        self.trace = []

    def observe(self, word):
        self.words.append(word)
        r = parse(self.words, self.lex)
        self._ensure_pool(r)
        cands = self._candidates(r, hard_only=True)
        conf, feats = self._confidence(r, cands)
        out = {"filters": dict(r.fields), "confidence": round(conf, 3)}
        if self.committed is None and conf >= 1.0:
            self.committed = cands[0]["product_id"]
            out["commit"] = self.committed
        if self.record is not None and feats is not None:
            self.record.append((self.rid, len(self.words), cands[0]["product_id"], feats))
        self.trace.append((len(self.words), len(cands) if cands is not None else None, round(conf, 2)))
        return out

    def finish(self):
        r = parse(self.words, self.lex, final=True)
        self._ensure_pool(r, final=True)
        best = self._resolve(r)
        # low confidence: nothing pinned, or the answer leans on guesses / words we did not read
        unsure = best is None or bool(r.soft) or (
            bool(r.unknown) and (r.fields["category"] is None or r.fields["colour"] is None))
        if unsure and self.llm.enabled:
            alt = self.llm.extract(" ".join(self.words))
            if alt:
                r2 = parse(self.words, self.lex, final=True)
                for k, v in alt.items():
                    if v is not None:
                        r2.fields[k] = v
                        r2.soft.discard(k)
                self._ensure_pool(r2, final=True)
                best = self._resolve(r2) or best
        if best is None:
            best = self._fallback(r)
        return best or self.committed

    # ------------------------------------------------------------------ searching
    def _search(self, filters, k, query=""):
        if self.n_search >= self.max_searches:
            return None, False
        self.n_search += 1
        try:
            return self.backend.search(query=query, filters=filters, k=k)
        except Exception:
            return None, False

    def _page(self, cat):
        if cat not in self.pages:
            hits, complete = self._search({"category": cat}, self.pool_k)
            if hits is None:
                return None
            self.pages[cat] = (hits, complete)
        return self.pages[cat]

    def _ensure_pool(self, r, final=False):
        cat = r.fields["category"]
        if cat:
            key = (cat,)
        elif r.cat_group:
            key = tuple(r.cat_group)
        else:
            key = None
        if key is None or key == self.pool_key:
            return
        if not final and r.open_tail and cat and r.pos.get("category") == len(self.words) - 1:
            return                      # wait one word: "running ..." may still change
        hits, complete = [], True
        for c in key:
            page = self._page(c)
            if page is None:
                return
            hits += page[0]
            complete = complete and page[1]
        self.pool, self.pool_key, self.pool_complete = hits, key, complete

    @staticmethod
    def _matches(p, filters):
        for f in ("category", "colour", "size", "brand"):
            v = filters.get(f)
            if v is not None and str(p.get(f, "")).lower() != str(v).lower():
                return False
        mp = filters.get("max_price")
        return mp is None or p["price"] <= mp

    def _candidates(self, r, hard_only=False, pool=None):
        pool = self.pool if pool is None else pool
        if pool is None:
            return None
        f = r.known(hard_only=hard_only)
        if r.price_open:
            f.pop("max_price", None)
        return [p for p in pool if self._matches(p, f)]

    # ------------------------------------------------------------------ the gate
    def _confidence(self, r, cands):
        """1.0 means commit. Below that, a graded score for the analysis log."""
        if not cands or not self.pool_complete:
            return 0.0, None
        if len(cands) > 1:
            return round(0.5 / len(cands), 3), None
        if not self._candidates(r):     # soft evidence contradicts the only hard candidate
            return 0.2, None
        if r.fields["category"] is None or "category" in r.soft:
            return 0.4, None            # the pool itself rests on a guess ("shoes", a typo)
        if r.open_tail:
            return 0.6, None
        if self.hold_at_full_stop and self.words[-1].rstrip("\"')").endswith((".", "!", "?")):
            return 0.6, None            # the request "sounds finished": a late edit often follows
        last_value = max(r.pos.values(), default=-1)
        if r.corrections and r.corrections[-1] > last_value:
            return 0.3, None            # "sorry, I meant ..." - the new value has not arrived yet
        if r.negations and r.negations[-1] >= last_value:
            return 0.3, None
        if r.pending_corr or (self.hold_on_hesitation and r.hesitation):
            return 0.35, None           # "..., hmm" / "... make" - a correction may be starting
        if self.words[-1].strip(",.!?;:").lower() in TRAILING_JOINERS:
            return 0.35, None           # "... Loomsy. oh" / "... and": more is coming, maybe a fix
        feats = self.gate.features(r, self.words, self.lex)
        ev = self.gate.expected_value(feats)
        conf = 1.0 if ev > self.gate.margin else max(0.6, min(0.99, 0.8 + ev))
        return conf, feats

    # ------------------------------------------------------------------ final answer
    def _pool_for_final(self, r):
        if self.pool is not None:
            return self.pool
        f = {k: v for k, v in r.known().items() if k not in ("max_price",) and k not in r.soft}
        hits, _ = self._search(f or None, 200, query=" ".join(self.words))
        return hits or []

    def _resolve(self, r):
        pool = self._pool_for_final(r)
        c = self._candidates(r, pool=pool)
        if len(c) == 1:
            return c[0]["product_id"]
        if len(c) > 1:
            if self.committed in {p["product_id"] for p in c}:
                return self.committed
            narrowed = self._tie_break(r, c)
            if len(narrowed) == 1:
                return narrowed[0]["product_id"]
        if not c and r.soft:
            c = self._candidates(r, hard_only=True, pool=pool)
            if len(c) == 1:
                return c[0]["product_id"]
        return None

    def _tie_break(self, r, c):
        """Use what the rules left over: bare numbers as sizes, unknown words as typos of a
        candidate's colour or brand."""
        if r.fields["size"] is None:
            for sval, _ in reversed(r.bare_numbers):
                c2 = [p for p in c if p.get("size") == sval]
                if c2:
                    c = c2
                    break
        unknown = [self.words[i].strip(",.!?").lower() for i in r.unknown]
        for f in ("colour", "brand"):
            if r.fields[f] is not None or len(c) <= 1:
                continue
            vals = {p[f].lower() for p in c}
            close = {v for v in vals for u in unknown
                     if len(u) >= 3 and (edit_distance(u, v, 2) <= (1 if len(v) < 6 else 2) or u in v)}
            if len(close) == 1:
                c = [p for p in c if p[f].lower() in close]
        return c

    def _fallback(self, r):
        """Several or no matches: relax the least reliable filters, keyword-rank what is left."""
        text = " ".join(self.words).lower()
        pool = self._pool_for_final(r)
        filters = r.known()
        for drop in ((), tuple(r.soft), ("max_price",), ("size",), ("brand",), ("colour",),
                     ("max_price", "size"), ("brand", "colour")):
            f = {k: v for k, v in filters.items() if k not in drop}
            c = [p for p in pool if self._matches(p, f)]
            if r.cat_group and not r.fields["category"]:
                c = [p for p in c if p["category"] in r.cat_group] or c
            if c:
                c = self._tie_break(r, c)
                words = set(text.replace(",", " ").split())
                c.sort(key=lambda p: (-len(words & set(p.get("title", "").lower().replace(",", " ").split())),
                                      p["price"]))
                return c[0]["product_id"]
        return None
