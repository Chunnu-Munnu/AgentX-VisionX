"""Vocabulary for the incremental parser.

Canonical values (categories, colours, brands, sizes) and which values each category carries
are read from catalogue.csv once, at start-up, which the kit allows ("read catalogue.csv as
much as you like to build vocabularies"). Products themselves are only ever looked up through
counted searches.

On top of the catalogue values sit hand-written synonym tables (English, Hinglish, Indian
retail words). From every entry the lexicon derives the variants people actually type:
singular/plural, hyphenated, joined ("navyblue", "trackpants") and spaced forms. Unknown
words are matched to the vocabulary by edit distance (`Lexicon.fuzzy`), guarded by a list
of common words so that "hold" never becomes "gold".
"""
import csv
from functools import lru_cache
from pathlib import Path

# ---------------------------------------------------------------- synonyms
CATEGORY_SYNONYMS = {
    "running shoes": ["running shoes", "running shoe", "running sneakers", "runners", "runner",
                      "jogging shoes", "sports shoes", "sport shoes", "running trainers", "trainers",
                      "marathon shoes", "athletic shoes", "jogging sneakers", "running kicks",
                      "road running shoes", "trail runners", "trail running shoes"],
    "sneakers": ["sneakers", "casual sneakers", "casual shoes", "canvas shoes", "lifestyle shoes",
                 "kicks", "street shoes", "canvas sneakers", "low tops", "low top sneakers", "high tops",
                 "plimsolls"],
    "sandals": ["sandals", "slides", "floaters", "flip flops", "flipflops", "chappals", "slippers",
                "sliders", "beach sandals", "flip flop"],
    "kurtas": ["kurtas", "kurta", "kurti", "kurtis", "ethnic kurta"],
    "t-shirts": ["t-shirts", "t shirts", "tshirts", "tees", "tee", "tee shirts", "teeshirt",
                 "round neck tee", "round neck t-shirt", "graphic tee", "graphic t-shirt",
                 "crew neck tee"],
    "shirts": ["shirts", "casual shirt", "formal shirt", "button down shirt", "button up shirt",
               "oxford shirt"],
    "hoodies": ["hoodies", "hooded sweatshirt", "sweatshirt", "sweat shirt", "hoody",
                "pullover hoodie", "zip hoodie", "fleece hoodie", "zip up hoodie"],
    "jackets": ["jackets", "bomber", "windcheater", "bomber jacket", "puffer jacket", "coat", "parka",
                "windbreaker", "rain jacket", "puffer"],
    "jeans": ["jeans", "denims", "denim", "pair of jeans", "denim jeans", "denim pants",
              "skinny jeans", "jeans pant", "jeans pants"],
    "track pants": ["track pants", "trackpant", "joggers", "track suit pants", "trackies",
                    "sweatpants", "sweat pants", "track bottoms", "jogger pants", "gym pants",
                    "training pants"],
    "dresses": ["dresses", "frock", "gown", "midi dress", "maxi dress", "one piece", "skater dress",
                "evening dress", "sundress", "party dress"],
    "caps": ["caps", "baseball cap", "hat", "topi", "snapback", "dad cap", "peak cap"],
    "backpacks": ["backpacks", "rucksack", "bag pack", "bagpack", "bag", "school bag",
                  "laptop bag", "college bag", "daypack", "laptop backpack", "travel bag"],
    "wallets": ["wallets", "purse", "card holder", "batua", "billfold"],
    "watches": ["watches", "wrist watch", "wristwatch", "ghadi", "ghari", "analog watch",
                "timepiece", "chronograph", "digital watch", "analogue watch"],
    "headphones": ["headphones", "headset", "earphones", "earbuds", "over-ear headphones", "cans", "tws",
                   "neckband"],
}

COLOUR_SYNONYMS = {
    "black": ["black", "kaala", "kala", "kaali", "kali", "jet black", "pitch black", "matte black",
              "onyx", "ebony", "jet"],
    "white": ["white", "safed", "safaid", "off white", "snow white", "ivory", "optic white", "bright white",
              "pearl white"],
    "grey": ["grey", "gray", "charcoal", "ash grey", "dark grey", "light grey", "slate grey",
             "slate gray", "charcoal grey", "heather grey", "heather gray", "graphite", "ash",
             "smoke grey", "melange grey"],
    "navy": ["navy", "navy blue", "dark blue", "midnight blue", "ink blue", "indigo"],
    "blue": ["blue", "aasmani", "neela", "nila", "neeli", "nili", "sky blue", "royal blue", "light blue",
             "cobalt", "cobalt blue", "azure", "denim blue", "baby blue", "powder blue", "teal",
             "turquoise"],
    "red": ["red", "laal", "lal", "crimson", "scarlet", "ruby", "cherry red", "brick red", "tomato red"],
    "green": ["green", "hara", "hari", "emerald", "forest green", "bottle green", "mint green", "lime green",
              "mint"],
    "olive": ["olive", "olive green", "army green", "military green"],
    "maroon": ["maroon", "burgundy", "wine", "wine red", "oxblood"],
    "beige": ["beige", "cream", "khaki", "sand", "off beige", "ecru", "fawn", "stone"],
    "brown": ["brown", "bhura", "bhoora", "bhuri", "chocolate brown", "coffee", "coffee brown", "mocha", "chestnut", "espresso"],
    "pink": ["pink", "gulabi", "baby pink", "rose", "hot pink", "blush pink", "fuchsia"],
    "yellow": ["yellow", "peela", "pila", "peeli", "mustard", "lemon yellow", "mustard yellow", "canary yellow"],
    "gold": ["gold", "golden", "sunehra", "sunehri", "rose gold", "gold tone"],
    "silver": ["silver", "chandi", "chrome", "metallic silver", "silver tone"],
    "tan": ["tan", "tan brown", "caramel", "light tan"],
}
# When the parsed colour is not one the category carries, it is a misreading; these are the
# nearest colours to fall back to, in order.
COLOUR_NEIGHBOURS = {
    "navy": ["blue", "black"], "blue": ["navy"], "green": ["olive"], "olive": ["green"],
    "red": ["maroon", "pink"], "maroon": ["red", "brown"], "pink": ["red", "maroon"],
    "brown": ["tan", "beige", "maroon"], "tan": ["brown", "beige"], "beige": ["tan", "white"],
    "yellow": ["gold", "beige"], "gold": ["yellow", "beige"], "silver": ["grey", "white"],
    "grey": ["silver", "black"], "white": ["silver", "beige"], "black": ["grey", "navy"],
}

LETTER_SIZES = {
    "xs": "XS", "s": "S", "m": "M", "l": "L", "xl": "XL", "xxl": "XXL", "2xl": "XXL",
}
SIZE_PHRASES = {
    "extra small": "XS", "x small": "XS", "small": "S", "medium": "M", "large": "L",
    "extra large": "XL", "x large": "XL", "double xl": "XXL", "extra extra large": "XXL",
    "xx large": "XXL", "double extra large": "XXL", "chhota": "S", "bada": "L",
}

# number words ------------------------------------------------------------
EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
HI_UNITS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "chhah": 6, "che": 6, "saat": 7, "sat": 7, "aath": 8, "ath": 8, "nau": 9, "das": 10,
    "gyarah": 11, "gyaarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14,
    "pandrah": 15, "pandhrah": 15, "solah": 16, "satrah": 17, "athrah": 18, "atharah": 18,
    "unnis": 19, "unnees": 19, "bees": 20, "pachees": 25, "pachis": 25, "tees": 30,
    "chalis": 40, "chaalees": 40, "pachaas": 50, "pachas": 50,
}
HI_FRACTION = {"saadhe": 0.5, "sadhe": 0.5, "sava": 0.25, "savaa": 0.25, "paune": -0.25}
HI_WHOLE = {"dhai": 2.5, "dhaai": 2.5, "dedh": 1.5, "derh": 1.5}
MULTIPLIERS = {"hundred": 100, "sau": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000,
               "k": 1000, "grand": 1000, "lakh": 100000, "thousands": 1000}

# cue words ----------------------------------------------------------------
PRICE_PRE_CUES = [
    "under", "below", "within", "max", "maximum", "upto", "up to", "less than", "lesser than",
    "not more than", "no more than", "budget", "budget of", "budget is", "at most", "lower than",
    "cheaper than", "not above", "not over", "around", "about", "price", "costing",
    "not exceeding", "capped at", "my budget is", "for under", "max budget", "maximum budget",
    "not beyond", "below rs",
]
PRICE_POST_CUES = ["tak", "se kam", "ke andar", "ke neeche", "se neeche", "rupees", "rupee",
                   "rs", "inr", "bucks", "or less", "max", "and below", "or below"]
CURRENCY = {"rs", "inr", "rupees", "rupee", "₹"}
SIZE_PRE_CUES = {"size", "uk", "waist", "us", "eu", "sz"}
SIZE_POST_CUES = {"uk", "waist", "number", "size", "inch", "no"}

CORRECTION_MARKERS = [
    "no wait", "oops", "sorry", "i mean", "i meant", "make that", "make it", "actually",
    "no no", "or rather", "rather", "wait", "change that", "nahi", "nahin", "matlab",
    "scratch that", "correction", "instead", "not that", "my bad", "no", "hold on",
    "change it", "change", "switch", "swap", "galti", "err no", "um no", "uh no",
    "or maybe", "on second thought", "my mistake", "let me correct", "hang on",
]
# A value right after one of these is excluded, not set ("size 10 not 9", "blue, not black").
NEGATORS = ["not", "except", "but not", "instead of", "rather than", "anything but", "other than",
            "apart from", "na ki"]
LATE_MARKERS = ["oh and", "also", "one more thing", "and make sure", "make sure",
                "aur haan", "ek aur baat", "oh", "btw"]

# Words that are understood and carry no filter. Also the guard list for fuzzy matching: a
# token in this set is never "corrected" into a vocabulary word.
COMMON_WORDS = set("""
a an the i i'm im me my mine we you your yours u he she it its they them this that these those
is am are was were be been being do does did done have has had having get got give go going
want wanted wants need needs needed like love would could should can will shall may might must
please pls plz kindly thanks thank thx ty cheers hi hey hello yo hii hiya ok okay so and or but
if then than for from with without by of on in at to into onto up down out over under about
any some all one more most much many few lot lots also just only even still very really too
show find search searching looking look looks buy buying purchase order see seen help fetch
pull hunting hunt after got gotta wanna gonna something anything thing things stuff
good great nice cool best better fine new old cheap budget price priced cost costs costing
size sizes colour color colours colors brand brands make made company label type kind sort
pair pairs item items product products piece pieces stock available availability
um uh umm uhh hmm hm er err erm like basically literally actually maybe perhaps
gift present wedding party office college school gym trip travel daily use work home
brother sister mom mum dad father mother wife husband son daughter friend cousin uncle aunt
week today tomorrow asap soon now urgent urgently fast quick quickly
what which where when how why who there here yes yeah yep nope no not none nothing
flashy fancy simple plain classic casual formal regular normal comfortable comfy
light dark deep bright pale pastel baby soft hard all coloured colored tone ish
hold cold bold gold good food mood wood told sold fold card cart care case cash cape
blur glue true blew clue pick pint link pine mink sink wink bank tank tant
rest read road rode wear ware were mere more mare name same some come home hope
bike mike lake take sake wake hide side wide ride tide time mine fine line nine wine
send sand band hand land wand rand bend mend lend tend rose nose hose pose dose
reed feed seed need weed deed reel feel heel peel steel steal sheet sweet
sale sole pole hole role mole male mail nail tail rail pail fail sail
shoe shoes boot boots wearables clothes clothing outfit outfits apparel footwear accessory
top tops bottom bottoms pant pants trouser trousers
diwali holi eid christmas birthday anniversary festival
hai kya ka ki ke ko se mein me wala wali wale chahiye chaiye dikhao dikha dikhana na naa
milega milegi milenge mere mera meri liye mujhe hume humein bhai bhaiya yaar aur haan
aapke aapka paas acha accha theek thik koi kuch bas sirf bhi toh to jaldi
as at because before after between both during each further into itself nor off once other
our ours own such their theirs themselves through until while whom yourself again against
ever every else enough least less own per via upon onto whether either neither though
festive occasion event outing vacation holiday beach summer winter rainy monsoon sangeet
sale discount offer deal deals quality genuine original stylish trendy latest premium
durable lightweight waterproof cotton wool silk polyester fabric material fit loose tight
oversized fitted style design look pattern printed print solid
training evening night rain trail digital low high peak zip fleece walking
""".split())
# Hindi-English helper words, counted as code-mixed evidence (not used for filters)
HINDI_WORDS = {"hai", "kya", "ka", "ki", "ke", "wala", "wali", "chahiye", "dikhao", "milega",
               "mere", "liye", "mujhe", "bhaiya", "aapke", "paas", "aur", "haan", "tak", "kam",
               "andar", "neeche", "jaldi", "yaar", "bhai"}


def _variants(phrase):
    """Surface forms of one vocabulary phrase, as token tuples."""
    p = phrase.lower()
    toks = p.replace("-", " ").split()
    out = {tuple(toks), tuple(p.split())}
    if len(toks) > 1:
        out.add(("".join(toks),))
        out.add(("-".join(toks),))
    # plural / singular of the head word
    head = toks[-1]
    forms = set()
    if head.endswith("es") and len(head) > 4 and head[-3] in "sxh":
        forms.add(head[:-2])
    if head.endswith("s") and len(head) > 3 and not head.endswith("ss"):
        forms.add(head[:-1])
    elif not head.endswith("s") and len(head) > 2:
        forms.add(head + ("es" if head.endswith(("sh", "ch", "x")) else "s"))
    for h in forms:
        if len(toks) == 1 and h in COMMON_WORDS:
            continue                    # "cans" must not make "can" a headphone
        t2 = toks[:-1] + [h]
        out.add(tuple(t2))
        if len(t2) > 1:
            out.add(("".join(t2),))
    return out


def edit_distance(a, b, cap=3):
    """Optimal-string-alignment distance (insert, delete, substitute, swap neighbours)."""
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return prev[-1]


class Lexicon:
    """Canonical values from the catalogue plus synonym phrase tables."""

    def __init__(self, catalogue_path):
        with open(catalogue_path, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.categories = sorted({r["category"] for r in rows})
        self.colours = sorted({r["colour"] for r in rows})
        self.brands = sorted({r["brand"] for r in rows})
        self.sizes = sorted({r["size"] for r in rows if r["size"]})
        # which values each category carries (used to validate a parsed value)
        self.sizes_by_category, self.colours_by_category, self.brands_by_category = {}, {}, {}
        for r in rows:
            self.sizes_by_category.setdefault(r["category"], set()).add(r["size"])
            self.colours_by_category.setdefault(r["category"], set()).add(r["colour"])
            self.brands_by_category.setdefault(r["category"], set()).add(r["brand"])

        cat_table = {c: [c] + list(CATEGORY_SYNONYMS.get(c, [])) for c in self.categories}
        col_table = {c: [c] + list(COLOUR_SYNONYMS.get(c, [])) for c in self.colours}
        self.phrases = {}

        def add(phrase, val, override=True):
            for v in _variants(phrase):
                if override or v not in self.phrases:
                    self.phrases[v] = val

        for field, table in (("category", cat_table), ("colour", col_table)):
            for canon, forms in table.items():
                for f in forms:
                    add(f, (field, canon), override=False)
        for b in self.brands:
            add(b, ("brand", b))
        for k, v in SIZE_PHRASES.items():
            for t in _variants(k) if " " in k else {(k,)}:
                self.phrases[t] = ("size", v)
        for bad in [("s",), ("m",), ("l",), ("no",), ("do",), ("a",)]:
            self.phrases.pop(bad, None)
        self.max_phrase = max(len(k) for k in self.phrases)
        # first tokens of multi-word phrases: a prefix ending on one of these is "open"
        self.open_prefixes = {}
        for k in self.phrases:
            for i in range(1, len(k)):
                self.open_prefixes.setdefault(k[:i], set()).add(k)

        # vocabulary that unknown tokens may be fuzzy-matched to
        vocab = set()
        for k in self.phrases:
            vocab.update(t for t in k if len(t) >= 4 and t.isalpha())
        for table in (CORRECTION_MARKERS, PRICE_PRE_CUES, LATE_MARKERS, NEGATORS):
            for phrase in table:
                vocab.update(t for t in phrase.split() if len(t) >= 5)
        vocab.update(w for w in EN_UNITS if len(w) >= 5)
        vocab.update(("thousand", "hundred", "rupees"))
        self.fuzzy_vocab = sorted(vocab)
        self.known_tokens = set(vocab) | COMMON_WORDS | set(EN_UNITS) | set(HI_UNITS) | \
            set(HI_FRACTION) | set(HI_WHOLE) | set(MULTIPLIERS) | set(LETTER_SIZES) | \
            {t for k in self.phrases for t in k}
        for table in (CORRECTION_MARKERS, PRICE_PRE_CUES, PRICE_POST_CUES, LATE_MARKERS, NEGATORS):
            for phrase in table:
                self.known_tokens.update(phrase.split())
        self.known_tokens.update(SIZE_PRE_CUES | SIZE_POST_CUES | CURRENCY)

    @lru_cache(maxsize=20000)
    def fuzzy(self, tok):
        """Closest vocabulary token to an unknown token, or None if none is close enough or
        two different words tie. Typos first (edit distance), then abbreviations ("lrg")."""
        if len(tok) < 3 or not tok.isalpha() or tok in self.known_tokens:
            return None
        hit = self._typo(tok) if len(tok) >= 4 else None
        return hit or self._abbrev(tok)

    def _abbrev(self, tok):
        """'med' -> medium, 'blk' -> black: same first letter, letters in order, short word."""
        if len(tok) != 3:
            return None
        found = {}
        for v in self.fuzzy_vocab:
            if v[0] != tok[0] or not 4 <= len(v) <= 6:
                continue
            it = iter(v)
            if all(ch in it for ch in tok):
                key = self.phrases.get((v,)) or self.phrases.get((v[:-1],)) or v
                found.setdefault(key, v)
        return next(iter(found.values())) if len(found) == 1 else None

    def _typo(self, tok):
        cap = 1 if len(tok) < 8 else 2
        best, best_d = None, cap + 1
        for v in self.fuzzy_vocab:
            if abs(len(v) - len(tok)) > cap or (v[0] != tok[0] and len(tok) < 6):
                continue
            if len(tok) == 4 and len(v) != 5:
                continue                # 4-letter words: only a dropped letter ("blck", "whit")
            d = edit_distance(tok, v, cap)
            if d < best_d:
                best, best_d = v, d
            elif d == best_d and best and self.phrases.get((v,)) != self.phrases.get((best,)):
                best = ""               # two different words are equally close: don't guess
        return best or None

    def compound_category(self, tok):
        """'sundress' -> dresses: an unknown word ending in a category word."""
        if len(tok) < 7 or not tok.isalpha():
            return None
        for L in range(len(tok) - 3, 3, -1):
            hit = self.phrases.get((tok[-L:],))
            if hit and hit[0] == "category":
                return tok[-L:]
        return None


def default_catalogue_path():
    import os
    env = os.environ.get("AGENTX_CATALOGUE")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parent
    return here.parent.parent / "data" / "ps1-anticipatory-commerce" / "catalogue.csv"
