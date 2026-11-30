"""Expected-value commit gate.

When exactly one product is left on hard evidence, committing now can only be wrong if the
shopper corrects something later. The gate estimates

    p     = P(a later correction changes the answer | what has been said so far)
    share = expected share of the request still to come

and commits when  (1 - p) * W_EARLY * share - p * P_WRONG  > margin,
i.e. when the expected earliness gain beats the expected wrong-commit penalty by a margin
that covers the option value of waiting a word or two.

`p` comes from a small table of correction rates fitted on dev.jsonl (tune_gate.py, k-fold),
keyed by: how many fields are still unstated (0, 1, 2+), whether a correction has already
been resolved, whether any word has followed the last value (the first moment after a value
is the risky one: "size 6 UK, wait, I meant 8"), and the punctuation of the current word. Rates are smoothed towards a prior,
so a bucket with little data falls back to the global rate.
"""
W_EARLY, P_WRONG = 0.6, 1.0

# Fitted by tune_gate.py on all 300 dev requests (python tune_gate.py --write; the k-fold
# check is in outputs/gate_kfold.txt). Keys: (unstated fields capped at 2, correction already
# resolved[, any word since the last value, punctuation of the current word]).
P_TABLE = {
    (0, False): 0.03,
    (0, False, False, ''): 0.0401,
    (0, False, False, ','): 0.3937,
    (0, False, True, ''): 0.0012,
    (0, False, True, ','): 0.03,
    (0, True): 0.0019,
    (0, True, False, ''): 0.0004,
    (0, True, False, ','): 0.0019,
    (0, True, True, ''): 0.0002,
    (0, True, True, ','): 0.0019,
    (1, False): 0.0198,
    (1, False, False, ''): 0.022,
    (1, False, False, ','): 0.0709,
    (1, False, True, ''): 0.0078,
    (1, False, True, ','): 0.0198,
    (1, True): 0.0063,
    (1, True, False, ''): 0.0025,
    (1, True, False, ','): 0.0063,
    (1, True, True, ''): 0.0027,
    (1, True, True, ','): 0.0063,
    (2, False): 0.0574,
    (2, False, False, ''): 0.0715,
    (2, False, False, ','): 0.0478,
    (2, False, True, ''): 0.063,
    (2, False, True, ','): 0.0574,
    (2, True): 0.0141,
    (2, True, False, ''): 0.0108,
    (2, True, False, ','): 0.0128,
    (2, True, True, ''): 0.0108,
    (2, True, True, ','): 0.0141,
}
DEFAULTS = {"margin": 0.02, "words_per_field": 2.0, "tail_words": 1.0, "unknown_penalty": 0.0}
# No rate estimated from 300 requests is trusted below 1 in 100.
P_FLOOR = 0.01


class CommitGate:
    def __init__(self, margin=None, words_per_field=None, tail_words=None, table=None,
                 unknown_penalty=None):
        self.margin = DEFAULTS["margin"] if margin is None else margin
        self.words_per_field = DEFAULTS["words_per_field"] if words_per_field is None else words_per_field
        self.tail_words = DEFAULTS["tail_words"] if tail_words is None else tail_words
        self.unknown_penalty = DEFAULTS["unknown_penalty"] if unknown_penalty is None else unknown_penalty
        self.table = dict(P_TABLE if table is None else table)

    @staticmethod
    def features(r, words, lex):
        cat = r.fields["category"]
        sized = bool(lex.sizes_by_category.get(cat, {""}) - {""}) if cat else True
        unstated = sum(1 for f in ("colour", "brand", "max_price") if r.fields[f] is None)
        unstated += 1 if sized and r.fields["size"] is None else 0
        last_value = max(r.pos.values(), default=-1)
        corrected = bool(r.corrections) and last_value > r.corrections[-1]
        w = words[-1].rstrip("\"')")
        punct = "," if w.endswith((",", ";", ":")) else ""
        since = len(words) - 1 - last_value
        return {"t": len(words), "unstated": unstated, "corrected": corrected, "punct": punct,
                "since": since, "unknown": len(r.unknown), "fuzzy": len(r.fuzzy)}

    @staticmethod
    def key(f):
        return (min(f["unstated"], 2), f["corrected"], f["since"] > 0, f["punct"])

    def p_wrong(self, f):
        k = self.key(f)
        p = self.table.get(k, self.table.get(k[:2], 0.15))
        # words we did not understand in the prefix: one may have been a correction cue
        p += self.unknown_penalty * min(f["unknown"], 3)
        return min(max(p, P_FLOOR), 0.95)

    def share(self, f):
        est = self.words_per_field * f["unstated"] + self.tail_words
        return est / (f["t"] + est)

    def expected_value(self, f):
        p = self.p_wrong(f)
        return (1 - p) * W_EARLY * self.share(f) - p * P_WRONG
