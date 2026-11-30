"""Incremental filter parser.

`parse(words, lex, final=False)` reads the words heard so far and returns a `Reading`:
the current value of each filter (the last mention wins, which is also how corrections
like "black, no wait, white" resolve), where each value was heard, whether the tail of the
prefix is still an unfinished phrase ("extra ...", "forty five ...", "Kesar ..."), where
correction markers occurred, and how sure it is of each value.

Re-parsing the whole prefix on every word is cheap (requests are < 30 words) and keeps the
parser stateless, so a word that changes the meaning of the one before it ("running" ->
"running sneakers", "size eight actually six") is handled without special undo logic.

Generalisation (the hidden set uses wording dev.jsonl does not):
  * tokens are normalised: hyphens and slashes split ("navy-blue", "forty-five", "x-large"),
    letters and digits split ("UK9", "W32", "rs4000", "9uk"), currency and "/-" stripped,
    possessives dropped ("Pacevo's");
  * an unknown token is matched to the vocabulary by edit distance ("sneekers", "Paceov",
    "Northwft"), never if it is a common English word; such values are marked soft;
  * a value right after a negator is excluded ("size 10 not 9", "blue, not black");
  * a value the category does not carry is a misreading: sizes are dropped, colours fall
    back to the nearest colour the category stocks, brands are dropped (all marked soft);
  * soft values never decide an early commit on their own (see agent.py).
"""
import re
from dataclasses import dataclass, field
from functools import lru_cache

from .lexicon import (COLOUR_NEIGHBOURS, COMMON_WORDS, CORRECTION_MARKERS, CURRENCY, EN_UNITS, HI_FRACTION,
                      HI_UNITS, HI_WHOLE, HINDI_WORDS, LATE_MARKERS, LETTER_SIZES, MULTIPLIERS,
                      NEGATORS, PRICE_POST_CUES, PRICE_PRE_CUES, SIZE_POST_CUES, SIZE_PRE_CUES)

FIELDS = ("category", "colour", "size", "brand", "max_price")
_DIGITS = re.compile(r"^\d+(?:,\d{2,3})*(?:\.\d+)?k?$")
_STRIP = " \t\"'`()[]{}!?;:,.…—–-*~"
_HI_MULT_NEXT = {"sau", "hazaar", "hazar", "number"}
_TENS = {"twenty", "thirty", "forty", "fourty", "fifty", "sixty", "seventy", "eighty", "ninety"}
_LETTERS_DIGITS = re.compile(r"^([a-z]+)\.?(\d+(?:[.,]\d+)*k?)$")      # uk9, w32, rs4000, rs.4000
_DIGITS_LETTERS = re.compile(r"^(\d+(?:[.,]\d+)*)([a-z]+)$")           # 9uk, 4000rs, 32w
_PREFIX_ALIAS = {"w": "waist", "sz": "size", "rs": "rs", "inr": "rs", "uk": "uk", "eu": "eu",
                 "us": "us", "size": "size", "waist": "waist", "no": "number"}
_SIZE_GAP_OK = {"is", "of", "number", "uk", "eu", "us", "in", "size", "=", "should", "be"}
GENERIC_CATEGORIES = {
    "shoes": ("running shoes", "sneakers"), "shoe": ("running shoes", "sneakers"),
    "footwear": ("running shoes", "sneakers", "sandals"), "joote": ("running shoes", "sneakers"),
    "jootey": ("running shoes", "sneakers"), "pants": ("track pants", "jeans"),
    "pant": ("track pants", "jeans"), "trousers": ("track pants", "jeans"),
    "bottoms": ("track pants", "jeans"), "top": ("t-shirts", "shirts"), "tops": ("t-shirts", "shirts"),
}

_PRICE_PRE = sorted((tuple(c.split()) for c in PRICE_PRE_CUES), key=len, reverse=True)
_PRICE_POST = sorted((tuple(c.split()) for c in PRICE_POST_CUES), key=len, reverse=True)
_CORR = sorted((tuple(c.split()) for c in CORRECTION_MARKERS), key=len, reverse=True)
_NEG = sorted((tuple(c.split()) for c in NEGATORS), key=len, reverse=True)
_LATE = sorted((tuple(c.split()) for c in LATE_MARKERS), key=len, reverse=True)
_CORR_FIRST = {c[0] for c in _CORR if len(c) > 1} | {"let", "on", "hang", "galti"}
HESITATIONS = {"hmm", "hm", "um", "umm", "uh", "uhh", "err", "erm", "er", "wait"}


def digit_value(tok):
    if not _DIGITS.match(tok):
        return None
    k = tok.endswith("k")
    v = float(tok.rstrip("k").replace(",", ""))
    return v * 1000 if k else v


@lru_cache(maxsize=50000)
def tokenize(word):
    """One spoken/typed word -> (tokens, currency_flags, ends_clause)."""
    raw = word.strip().replace("’", "'").replace("‘", "'")
    ends = raw.rstrip("\"')]}").endswith((",", ".", "!", "?", ";", ":", "…"))
    w = raw.lower()
    w = re.sub(r"/-$", "", w.strip(_STRIP))
    w = w.strip(_STRIP)
    if w.endswith("'s"):
        w = w[:-2]
    toks, cur = [], []
    if w.startswith("₹"):
        toks.append("₹")
        cur.append(True)
        w = w[1:].strip(_STRIP)
    parts = [w] if _DIGITS.match(w) else [p for p in re.split(r"[-/]+", w) if p]
    for p in parts:
        p = p.strip(_STRIP)
        if not p:
            continue
        m = _LETTERS_DIGITS.match(p)
        if m and not _DIGITS.match(p) and m.group(1) in _PREFIX_ALIAS:
            pre = _PREFIX_ALIAS[m.group(1)]
            toks += [pre, m.group(2)]
            cur += [pre == "rs", pre == "rs"]
            continue
        m = _DIGITS_LETTERS.match(p)
        if m and not _DIGITS.match(p) and m.group(2) not in ("xl", "xxl", "xs"):
            post = {"w": "waist", "rs": "rs", "inr": "rs", "uk": "uk", "no": "number"}.get(
                m.group(2), m.group(2))
            toks += [m.group(1), post]
            cur += [post == "rs", post == "rs"]
            continue
        toks.append(p)
        cur.append(p in ("rs", "inr"))
    return tuple(toks), tuple(cur), ends


@dataclass
class Reading:
    fields: dict = field(default_factory=lambda: {f: None for f in FIELDS})
    pos: dict = field(default_factory=dict)          # field -> index of the word that set it
    soft: set = field(default_factory=set)           # fields whose value is a guess
    open_tail: bool = False                          # the last word(s) may still change meaning
    price_open: bool = False                         # a price is being spoken right now
    corrections: list = field(default_factory=list)  # word indices of correction markers
    late_markers: list = field(default_factory=list)
    negations: list = field(default_factory=list)    # word indices of excluded values
    unknown: list = field(default_factory=list)      # word indices of words not understood
    fuzzy: list = field(default_factory=list)        # word indices of typo-corrected words
    bare_numbers: list = field(default_factory=list)  # (value, word index) with no size/price cue
    cat_group: tuple = None                          # "shoes" -> (running shoes, sneakers)
    prefix_cat: str = None                           # "hooded top" -> hoodies (soft)
    hindi: int = 0
    hesitation: bool = False                         # "hmm" / an unknown word after the last value
    pending_corr: bool = False                       # the prefix ends on "make", "change", "I", ...
    n: int = 0

    def known(self, hard_only=False):
        return {k: v for k, v in self.fields.items()
                if v is not None and not (hard_only and k in self.soft)}


def _match(toks, i, table):
    for phrase in table:
        if tuple(toks[i:i + len(phrase)]) == phrase:
            return len(phrase)
    return 0


def _is_numberish(toks, i):
    t = toks[i]
    if digit_value(t) is not None or t in EN_UNITS or t in MULTIPLIERS or t in HI_FRACTION \
            or t in HI_WHOLE:
        return True
    if t in HI_UNITS:   # Hindi units only count next to a multiplier, "number" or a fraction
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        prv = toks[i - 1] if i > 0 else None
        return nxt in _HI_MULT_NEXT or prv in HI_FRACTION or nxt is None and prv in HI_FRACTION
    return False


def _number_run(toks, i, stops=()):
    """Return (end_index, value, has_words) of the number phrase starting at i, or None.

    `stops` holds token indices that ended a clause ("," or ".") - a number never runs past one.
    """
    if not _is_numberish(toks, i):
        return None
    j, total, cur, frac, words = i, 0.0, 0.0, 0.0, False
    while j < len(toks) and (j == i or (j - 1) not in stops):
        t = toks[j]
        # "four and a half thousand", "two thousand and five hundred"
        if t == "and" and j > i and j + 1 < len(toks):
            if toks[j + 1:j + 3] == ["a", "half"] and j + 3 < len(toks) and toks[j + 3] in MULTIPLIERS:
                cur += 0.5
                j += 3
                continue
            if _is_numberish(toks, j + 1) and toks[j - 1] in MULTIPLIERS:
                j += 1
                continue
            break
        if not _is_numberish(toks, j):
            break
        dv = digit_value(t)
        if dv is not None:
            if j > i and toks[j - 1] not in HI_FRACTION and digit_value(toks[j - 1]) is not None:
                break                       # two digit tokens in a row are two numbers
            if j > i and toks[j - 1] in MULTIPLIERS and toks[j - 1] != "hundred" and dv < 1000:
                break                       # "2k 9" -> 2000 then 9
            if t.endswith("k"):
                total += dv
            else:
                cur += dv
        elif t in MULTIPLIERS:
            if j == i:
                return None                 # a bare "k"/"hundred" is not a number
            m = MULTIPLIERS[t]
            if m == 100:
                cur = (cur or 1) * 100
            else:
                total += (cur or 1) * m
                cur = 0
            words = words or t not in ("k",)
        elif t in HI_FRACTION:
            frac, words = HI_FRACTION[t], True
        elif t in HI_WHOLE:
            cur += HI_WHOLE[t]
            words = True
        else:
            if j > i and digit_value(toks[j - 1]) is not None:
                break                       # "1149 one-piece": a digit then a word number
            u = EN_UNITS.get(t, HI_UNITS.get(t))
            if t in EN_UNITS and j > i and toks[j - 1] in EN_UNITS and EN_UNITS[toks[j - 1]] < 20 \
                    and u >= 10:
                break                       # "six ten" is two numbers
            if t in EN_UNITS and j > i and toks[j - 1] in EN_UNITS and EN_UNITS[toks[j - 1]] < 10:
                break                       # "nine five" is two numbers
            cur += u + frac
            frac, words = 0.0, True
        j += 1
    return j, total + cur, words


def _tokens(words, lex):
    toks, cur, tw, stops, fz, unk = [], [], [], set(), set(), set()
    for wi, w in enumerate(words):
        ts, cs, ends = tokenize(w)
        for t, c in zip(ts, cs):
            if t not in lex.known_tokens and digit_value(t) is None:
                g = lex.fuzzy(t) or lex.compound_category(t)
                if g:
                    t = g
                    fz.add(len(toks))
                elif t.isalpha() and len(t) > 1:
                    unk.add(len(toks))
            toks.append(t)
            cur.append(c)
            tw.append(wi)
        if ends and toks:
            stops.add(len(toks) - 1)
    # "2 XL" -> 2xl
    for k in range(len(toks) - 1):
        if toks[k] == "2" and toks[k + 1] == "xl":
            toks[k], toks[k + 1] = "", "2xl"
    return toks, cur, tw, stops, fz, unk


def parse(words, lex, final=False):
    """Read a prefix of the request. `final=True` means no more words will come."""
    toks, cur_flags, tw, stops, fz, unk = _tokens(words, lex)
    r = Reading(n=len(words))
    r.fuzzy = sorted({tw[k] for k in fz})
    r.unknown = sorted({tw[k] for k in unk})
    n = len(toks)
    i = 0
    last_field = None
    after_corr = False
    price_cue_at = -10
    size_cue_at = -10
    neg_at = -10
    corr_field = []    # the field set just before each correction marker
    origin = {}        # field -> token indices that produced the value

    def setf(f, v, a, b):
        """Value v for field f from tokens a..b-1 (inclusive a, exclusive b)."""
        nonlocal last_field, after_corr, neg_at
        last_field = f
        if 0 <= a - neg_at <= 2:            # "not black": exclude, don't set
            neg_at = -10
            r.negations.append(tw[a])
            if r.fields[f] == v:
                r.fields[f] = None
                r.pos.pop(f, None)
                r.soft.discard(f)
            return
        r.fields[f] = v
        r.pos[f] = tw[b - 1]
        after_corr = False
        span = range(a, b)
        soft = any(k in fz for k in span)
        if f == "colour" and a > 0 and (a - 1) in unk:
            soft = True                     # "military green": unknown modifier
        if soft:
            r.soft.add(f)
        else:
            r.soft.discard(f)
        origin[f] = span

    while i < n:
        t = toks[i]
        if not t:
            i += 1
            continue
        if t in HINDI_WORDS:
            r.hindi += 1
        # price cues come before correction markers so "no more than" is a price cue
        k = _match(toks, i, _PRICE_PRE)
        if k:
            price_cue_at = i + k - 1
            if i + k == n and not final:
                r.open_tail = True
            i += k
            continue
        kc, kn = _match(toks, i, _CORR), _match(toks, i, _NEG)
        if kn and kn >= kc:
            neg_at = i + kn - 1
            if i + kn == n and not final:
                r.open_tail = True          # "... not" - the excluded value is coming
            i += kn
            continue
        if kc:
            r.corrections.append(tw[i])
            corr_field.append(last_field)
            after_corr = True
            i += kc
            continue
        k = _match(toks, i, _LATE)
        if k:
            r.late_markers.append(tw[i])
            i += k
            continue
        if t in SIZE_PRE_CUES:
            size_cue_at = i
            if i + 1 == n and not final:
                r.open_tail = True
            i += 1
            continue
        if t in CURRENCY:
            price_cue_at = i
            i += 1
            continue

        # multi-word phrases first ("one piece" must not be read as a number)
        hit = None
        for L in range(min(lex.max_phrase, n - i), 0, -1):
            key = tuple(toks[i:i + L])
            if key in lex.phrases and (L > 1 or not _is_numberish(toks, i)):
                hit = (L, lex.phrases[key], key)
                break
        if hit is None:
            run = _number_run(toks, i, stops)
            if run:
                j, value, has_words = run
                at_end = j == n and not final and (j - 1) not in stops   # "hazaar," is finished
                nxt = toks[j] if j < n else None
                gap = size_cue_at >= i - 3 and all(toks[g] in _SIZE_GAP_OK for g in range(size_cue_at + 1, i))
                size_ctx = (size_cue_at == i - 1 or (size_cue_at >= 0 and gap)) or nxt in SIZE_POST_CUES
                strong_price = price_cue_at == i - 1 or cur_flags[i]
                price_ctx = strong_price or (_match(toks, j, _PRICE_POST) > 0 if j < n else False)
                if size_cue_at == i - 1 and not strong_price and value < 100:
                    price_ctx = False           # "size 8 max 2k", "size 10 rs 1000"
                sval = str(int(value)) if value == int(value) else None
                tail_tens = toks[j - 1] in _TENS
                if size_ctx and sval in lex.sizes and not price_ctx and not (at_end and tail_tens):
                    setf("size", sval, i, j)
                elif size_ctx and at_end and value < 100:
                    r.open_tail = True
                elif value >= 100 or price_ctx:
                    if at_end and (has_words or value < 100):
                        r.open_tail = r.price_open = True
                    elif value >= 100:
                        setf("max_price", int(round(value)), i, j)
                    elif at_end:
                        r.open_tail = r.price_open = True
                elif after_corr and last_field == "size" and sval in lex.sizes:
                    if at_end and tail_tens:
                        r.open_tail = True
                    else:
                        setf("size", sval, i, j)
                elif at_end:
                    r.open_tail = True          # "one ..." might still become a price
                elif sval in lex.sizes:
                    r.bare_numbers.append((sval, tw[j - 1]))
                i = j
                continue

        # phrases: category, colour, brand, size words; longest match first
        if hit:
            L, (f, v), key = hit
            if i + L == n and not final:
                longer = lex.open_prefixes.get(key, ())
                if any(lex.phrases[x] != (f, v) for x in longer):
                    r.open_tail = True
            setf(f, v, i, i + L)
            i += L
            continue
        if t in LETTER_SIZES:
            setf("size", LETTER_SIZES[t], i, i + 1)
            i += 1
            continue
        if t in GENERIC_CATEGORIES:
            if not (0 <= i - neg_at <= 2):
                r.cat_group = GENERIC_CATEGORIES[t]
        if i == n - 1 and not final and (t,) in lex.open_prefixes:
            r.open_tail = True              # "running", "kesar", "extra", "hooded", ...
        elif (t,) in lex.open_prefixes and not (0 <= i - neg_at <= 2) and t not in COMMON_WORDS:
            # "hooded top", "running footwear": the start of a category phrase that never
            # finished still names the category (a guess, kept soft)
            vals = {lex.phrases[x] for x in lex.open_prefixes[(t,)]}
            if len(vals) == 1 and next(iter(vals))[0] == "category":
                r.prefix_cat = next(iter(vals))[1]
        i += 1

    # risk signals for the commit gate, judged after the last value heard
    last_value = max(r.pos.values(), default=-1)
    after = [k for k in range(n) if tw[k] > last_value and toks[k]]
    r.hesitation = any(toks[k] in HESITATIONS or k in unk for k in after)
    r.pending_corr = bool(not final and n and toks[-1] in _CORR_FIRST and tw[n - 1] > last_value)
    if final and r.corrections and r.corrections[-1] > last_value and corr_field[-1]:
        # "ash grey, wait no fawn": the correction's new value was not understood, so the
        # value before it is retracted rather than kept
        f = corr_field[-1]
        if f != "category":
            r.fields[f] = None
            r.pos.pop(f, None)
            r.soft.add("retracted")
    _validate(r, lex)
    return r


def _validate(r, lex):
    """Values the category does not carry are misreadings: drop or repair them (soft)."""
    cat = r.fields["category"]
    if cat and "category" in r.soft:
        b, col = r.fields["brand"], r.fields["colour"]
        if (b and "brand" not in r.soft and b not in lex.brands_by_category.get(cat, ())) or                 (col and "colour" not in r.soft and col not in lex.colours_by_category.get(cat, ())):
            r.fields["category"] = cat = None
            r.pos.pop("category", None)
    if cat is None and r.prefix_cat:
        r.fields["category"] = cat = r.prefix_cat
        r.soft.add("category")
        r.cat_group = None
    if cat is None:
        if not r.cat_group:
            return
        cats = r.cat_group
        # a generic word ("tops", "pants") is weaker evidence than a hard size or brand the
        # group cannot carry ("low tops UK 9"): drop the group, keep the values
        g_sizes = set().union(*(lex.sizes_by_category.get(c, set()) for c in cats))
        g_brands = set().union(*(lex.brands_by_category.get(c, set()) for c in cats))
        if (r.fields["size"] and "size" not in r.soft and r.fields["size"] not in g_sizes) or                 (r.fields["brand"] and "brand" not in r.soft and r.fields["brand"] not in g_brands):
            r.cat_group = None
            return
    else:
        cats = (cat,)
        if r.cat_group and cat not in r.cat_group:
            r.cat_group = None
    sizes = set().union(*(lex.sizes_by_category.get(c, set()) for c in cats))
    colours = set().union(*(lex.colours_by_category.get(c, set()) for c in cats))
    brands = set().union(*(lex.brands_by_category.get(c, set()) for c in cats))
    size = r.fields["size"]
    if size and size not in sizes:
        r.fields["size"] = None
        r.pos.pop("size", None)
        r.soft.discard("size")
    col = r.fields["colour"]
    if col and col not in colours:
        alt = next((c for c in COLOUR_NEIGHBOURS.get(col, []) if c in colours), None)
        r.fields["colour"] = alt
        if alt is None:
            r.pos.pop("colour", None)
            r.soft.discard("colour")
        else:
            r.soft.add("colour")
    b = r.fields["brand"]
    if b and b not in brands:
        r.fields["brand"] = None
        r.pos.pop("brand", None)
        r.soft.discard("brand")
        r.soft.add("brand_dropped")
