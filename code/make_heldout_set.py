"""Generate HELD-OUT style test sets whose wording the parser was never written against.

    python make_heldout_set.py            # -> ../data/heldout_A/B/C/D.jsonl
    python make_heldout_set.py D          # only pool D

Two vocabulary pools, written before the parser was reworked:
  pool A ("tune")  - phrases we were allowed to look at while improving the parser.
  pool B ("blind") - a second, disjoint phrase bank. We did NOT add its phrases to the parser's
                     tables; it measures what the generic machinery (fuzzy matching, number
                     formats, negation, safe fallbacks) recovers on wording it has never seen.

Each request: a catalogue product, category + colour always, brand / size / budget optional
(the same shape as dev.jsonl), and the full filters must match exactly one product. Around
a fifth carry a correction (immediate, end-of-request, "X not Y" and multi-step), a fifth a
late constraint, a tenth Hindi-English words, and value words get typos at a fixed rate.
`earliest` is computed like dev.jsonl's: the first word after which the filters said so far
match only the target, for good. Ground truth comes from catalogue.csv only.

Pool C was scored blind once in round 1; its failures were then used for the round-2 parser
work. Pool D was written at the start of round 2, before any code change, and is scored only
twice: on the old code and on the final code. Nobody looks at its individual failures.
"""
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "data" / "ps1-anticipatory-commerce" / "catalogue.csv"

# ----------------------------------------------------------------------------- phrase banks
CATS = {
    "A": {
        "running shoes": ["running shoes", "jogging shoes", "marathon shoes", "athletic shoes", "runners"],
        "sneakers": ["sneakers", "kicks", "street shoes", "casual sneakers"],
        "sandals": ["sandals", "sliders", "beach sandals", "flipflops", "floaters"],
        "t-shirts": ["t-shirt", "round neck tee", "graphic tee", "tee-shirt", "tshirt"],
        "shirts": ["shirt", "button-up shirt", "oxford shirt", "formal shirt"],
        "hoodies": ["hoodie", "pullover hoodie", "zip hoodie", "sweat shirt"],
        "jackets": ["jacket", "bomber jacket", "puffer jacket", "coat"],
        "jeans": ["jeans", "denim pants", "skinny jeans", "jeans pant"],
        "track pants": ["track pants", "sweatpants", "track bottoms", "jogger pants"],
        "dresses": ["dress", "midi dress", "maxi dress", "one-piece"],
        "kurtas": ["kurta", "kurti", "ethnic kurta"],
        "caps": ["cap", "snapback", "baseball cap"],
        "backpacks": ["backpack", "laptop backpack", "travel bag", "rucksack"],
        "wallets": ["wallet", "billfold", "purse"],
        "watches": ["watch", "analog watch", "timepiece", "wristwatch"],
        "headphones": ["headphones", "earbuds", "cans", "over-ear headphones"],
    },
    "B": {
        "running shoes": ["road runners", "training shoes", "running footwear", "running shoe"],
        "sneakers": ["lifestyle sneakers", "plimsolls", "everyday sneakers", "sneaker"],
        "sandals": ["slide sandals", "open sandals", "flip-flop", "chappal"],
        "t-shirts": ["polo tee", "half sleeve tshirt", "tees", "crew-neck t-shirt"],
        "shirts": ["full sleeve shirt", "office shirt", "linen shirt", "shirts"],
        "hoodies": ["zip-up hoodie", "pullover", "hoody", "hooded top"],
        "jackets": ["windbreaker", "puffer", "winter jacket", "jackets"],
        "jeans": ["slim fit jeans", "denim trousers", "denims"],
        "track pants": ["lowers", "training pants", "trackies", "track-pants"],
        "dresses": ["sundress", "party dress", "gown", "dresses"],
        "kurtas": ["kurta top", "cotton kurta", "kurtas"],
        "caps": ["trucker cap", "sports cap", "peak cap", "caps"],
        "backpacks": ["knapsack", "school backpack", "daypack", "back pack"],
        "wallets": ["leather wallet", "card wallet", "bifold"],
        "watches": ["chronograph", "wrist-watch", "watches", "analogue watch"],
        "headphones": ["wireless headphones", "neckband", "head phones", "headset"],
    },
    "C": {
        "running shoes": ["running shoes", "jogging shoes", "sport shoes", "running sneakers", "trail runners"],
        "sneakers": ["casual shoes", "sneakers", "low tops", "canvas shoes"],
        "sandals": ["slides", "floaters", "sandals", "slippers", "flip flops"],
        "t-shirts": ["tee", "t shirt", "tshirt", "v-neck tee", "basic tee"],
        "shirts": ["shirt", "casual shirt", "check shirt", "denim shirt"],
        "hoodies": ["hoodie", "hooded sweatshirt", "sweatshirt", "fleece hoodie"],
        "jackets": ["jacket", "jackets", "rain jacket", "parka"],
        "jeans": ["jeans", "pair of jeans", "denims", "straight jeans"],
        "track pants": ["track pants", "joggers", "trackpants", "gym pants"],
        "dresses": ["dress", "frock", "evening dress", "skater dress"],
        "kurtas": ["kurta", "kurti", "straight kurta", "long kurta"],
        "caps": ["cap", "baseball cap", "hat", "dad cap"],
        "backpacks": ["backpack", "bag pack", "rucksack", "office bag", "college backpack"],
        "wallets": ["wallet", "purse", "mens wallet", "slim wallet"],
        "watches": ["watch", "wrist watch", "analog wristwatch", "digital watch"],
        "headphones": ["headphones", "headset", "earphones", "bluetooth headphones", "tws earbuds"],
    },
    # pool D: written at the start of round 2, before any parser change; scored blind (before/after only)
    "D": {
        "running shoes": ["running trainers", "jogging sneakers", "runner shoes", "running kicks", "sports shoes"],
        "sneakers": ["court shoes", "lace-ups", "skate shoes", "sneaks", "casual sneakers"],
        "sandals": ["strap sandals", "chappals", "sliders", "flip-flops", "slipper"],
        "t-shirts": ["tee shirt", "crewneck tee", "graphic t", "half-sleeve tee", "oversized tee"],
        "shirts": ["formal shirt", "button down shirt", "full-sleeve shirt", "checked shirt", "collared shirt"],
        "hoodies": ["hoodie sweatshirt", "hoodies", "zipper hoodie", "kangaroo hoodie"],
        "jackets": ["denim jacket", "biker jacket", "overcoat", "quilted jacket", "shacket"],
        "jeans": ["denim jeans", "baggy jeans", "regular fit jeans", "jean"],
        "track pants": ["trackpant", "jogger", "sweat pants", "athleisure pants"],
        "dresses": ["a-line dress", "bodycon dress", "shift dress", "wrap dress"],
        "kurtas": ["kurta set", "ethnic kurti", "anarkali kurta", "printed kurta"],
        "caps": ["ball cap", "trucker hat", "baseball hat", "cricket cap"],
        "backpacks": ["laptop bag", "school bag", "hiking backpack", "bagpack"],
        "wallets": ["money wallet", "cardholder", "bi-fold wallet", "gents wallet"],
        "watches": ["dress watch", "quartz watch", "sports watch", "hand watch"],
        "headphones": ["headphone", "ANC headphones", "gaming headset", "wireless earbuds", "earpods"],
    },
}
COLS = {
    "A": {
        "grey": ["grey", "gray", "slate grey", "charcoal"], "navy": ["navy", "navy-blue", "midnight blue"],
        "blue": ["blue", "cobalt", "royal blue"], "black": ["black", "pitch black", "jet black"],
        "white": ["white", "snow white", "off-white"], "red": ["red", "scarlet", "crimson"],
        "green": ["green", "forest green", "emerald"], "olive": ["olive", "olive green"],
        "maroon": ["maroon", "wine", "burgundy"], "beige": ["beige", "sand", "cream"],
        "brown": ["brown", "chocolate brown", "coffee"], "pink": ["pink", "baby pink", "rose"],
        "yellow": ["yellow", "lemon yellow", "mustard"], "gold": ["gold", "golden"],
        "silver": ["silver", "chrome"], "tan": ["tan", "tan brown"],
    },
    "B": {
        "grey": ["graphite", "smoke grey", "ash grey"], "navy": ["dark navy", "navy blue"],
        "blue": ["azure", "light-blue", "sky blue"], "black": ["onyx", "coal black", "all black"],
        "white": ["ivory", "pearl white", "milky white"], "red": ["cherry red", "bright red"],
        "green": ["bottle green", "dark green"], "olive": ["military green", "olive-green"],
        "maroon": ["oxblood", "deep maroon"], "beige": ["fawn", "sand beige", "light beige"],
        "brown": ["dark brown", "chestnut"], "pink": ["blush pink", "pastel pink"],
        "yellow": ["canary yellow", "bright yellow"], "gold": ["gold-tone", "goldish"],
        "silver": ["steel", "silver-tone"], "tan": ["caramel", "tan coloured"],
    },
    "C": {
        "grey": ["grey", "gray", "light grey", "heather grey"], "navy": ["navy", "navy blue", "dark blue", "ink blue"],
        "blue": ["blue", "sky blue", "denim blue", "baby blue"], "black": ["black", "jet black", "matte black"],
        "white": ["white", "off white", "optic white", "bright white"], "red": ["red", "crimson", "brick red", "ruby"],
        "green": ["green", "emerald", "mint green", "lime green"], "olive": ["olive", "olive green", "army green"],
        "maroon": ["maroon", "burgundy", "wine red"], "beige": ["beige", "cream", "khaki", "off-beige"],
        "brown": ["brown", "coffee brown", "mocha"], "pink": ["pink", "hot pink", "light pink"],
        "yellow": ["yellow", "mustard", "mustard yellow", "sunflower yellow"], "gold": ["gold", "golden", "rose gold"],
        "silver": ["silver", "metallic silver"], "tan": ["tan", "light tan"],
    },
    "D": {
        "grey": ["dark grey", "stone grey", "grey melange", "grey colour"],
        "navy": ["navy colour", "deep navy", "navy shade"],
        "blue": ["light blue", "electric blue", "blue colour", "ocean blue"],
        "black": ["black colour", "solid black", "midnight black"],
        "white": ["plain white", "pure white", "white colour"], "red": ["dark red", "blood red", "red colour"],
        "green": ["sea green", "jungle green", "green colour"], "olive": ["olive colour", "khaki green", "olive shade"],
        "maroon": ["maroon colour", "dark maroon", "wine colour"], "beige": ["nude", "beige colour", "biscuit"],
        "brown": ["walnut brown", "brown colour", "dark chocolate"], "pink": ["dusty pink", "peach pink", "pink colour"],
        "yellow": ["yellow colour", "neon yellow", "haldi yellow"], "gold": ["gold colour", "gold finish"],
        "silver": ["silver colour", "silver finish"], "tan": ["tan colour", "camel"],
    },
}
FAMILIES = [("running shoes", "sneakers", "sandals"),
            ("t-shirts", "shirts", "hoodies", "jackets", "kurtas", "dresses"),
            ("jeans", "track pants"), ("caps", "backpacks", "wallets", "watches", "headphones")]
HI_COLS = {"black": ["kaala", "kaali"], "white": ["safed"], "red": ["laal"], "blue": ["neela", "aasmani"],
           "green": ["hara"], "yellow": ["peela"], "brown": ["bhura"], "pink": ["gulabi"],
           "gold": ["sunehra"]}
BRAND_T = {"A": ["by {}", "from {}", "{} brand", "only {}", "{}", "{}'s", "made by {}"],
           "B": ["{} company", "brand {}", "{} make", "of {}", "{} label", "from the brand {}"],
           "C": ["by {}", "from {}", "{} brand", "{}", "the {} one", "anything from {}", "only {}"],
           "D": ["by {}", "from {}", "{}", "{} brand", "made by {}", "of {} brand", "{} company's"]}
OPENERS = {
    "A": ["hey can you show me", "pls show", "i want to buy", "searching for", "need", "help me find",
          "hello, I'm after", "can I get", "looking out for", "yo, got"],
    "B": ["could you pull up", "I'd love", "show something like", "find me", "do you guys have",
          "got any", "I would like to see", "kindly fetch", "any chance you have", "i am hunting for"],
    "C": ["show me", "I need", "looking for", "can you find me", "I want", "do you have", "please show",
          "get me", "hey I'm looking for", "need to buy"],
    "D": ["can u show", "I'm looking to buy", "please find", "suggest", "show me some", "I want to order",
          "hi, do you sell", "recommend", "want", "i'd like"],
}
HI_OPENERS = ["mujhe chahiye", "mere liye dikhao", "bhai ek", "yaar, ek", "kya milega"]
FILLERS = {"A": ["please", "thanks", "asap", "for my cousin", "for diwali", "for college", "pls", ""],
           "B": ["if available", "cheers", "for a party", "for my trip", "thx", "for my husband", "jaldi", ""],
           "C": ["please", "thanks", "for my dad", "for a wedding", "need it this week", "if you have it",
                 "for office", "urgent", ""],
           "D": ["please", "thank you", "for my brother", "for gym", "before friday", "for my sister's wedding", ""]}
MID = {"A": ["um", "uh", "like", "hmm"], "B": ["you know", "basically", "kind of", "err"],
       "C": ["um", "uh", "like", "hmm", "erm"], "D": ["um", "like", "uhh", "I guess"]}
PRICE_T = {
    "A": ["under {}", "below {}", "max {}", "within {}", "budget {}", "less than {}", "up to {}",
          "upto {}", "at most {}", "{} max", "{} or less", "not exceeding {}", "capped at {}",
          "budget of {}", "my budget is {}"],
    "B": ["no more than {}", "cheaper than {}", "max budget {}", "{} is my limit", "spending limit {}",
          "not above {}", "{} and below", "priced under {}", "costing less than {}",
          "within a {} budget", "below {} only"],
    "C": ["under {}", "below {}", "within {}", "budget {}", "less than {}", "not more than {}", "up to {}",
          "max {}", "not over {}", "{} or under", "no more than {}", "budget around {}"],
    "D": ["under {}", "within {}", "around {} max", "max price {}", "{} budget", "no more than {}",
          "under a budget of {}", "should be under {}", "less than {}", "not beyond {}", "{} tops"],
}
HI_PRICE_T = ["{} tak", "{} se kam", "{} ke andar"]
CORR_IMM = {"A": ["no wait", "oops", "sorry", "I mean", "make that", "actually", "no no", "or rather",
                  "hold on", "scratch that", "no sorry"],
            "B": ["on second thought", "wait no", "let me correct that,", "I meant to say", "um no",
                  "not that,", "rather", "err no"],
            "C": ["no wait", "sorry", "I mean", "actually", "oops", "no no", "wait", "hmm no", "uh sorry",
                  "or maybe", "my mistake"],
            "D": ["no wait", "sorry", "I mean", "correction", "nope", "uh no", "my bad", "actually", "wait no"]}
CORR_END = {"A": ["actually, make it", "sorry, I meant", "wait, I meant", "no, change that to",
                  "actually no, make it", "hmm, make that"],
            "B": ["on second thought,", "correction:", "let me change it to", "uh no, I want",
                  "hang on, switch to", "no no, I need"],
            "C": ["sorry, I meant", "actually, make it", "wait, I meant", "no, change that to", "oh wait, I want",
                  "actually I'd prefer", "scratch that,", "sorry, not that, I want"],
            "D": ["actually, make it", "sorry, I meant", "oh wait, change it to", "no, I'd rather have",
                  "hmm actually,", "correction, I want"]}
HI_CORR = ["nahi", "nahi nahi", "matlab"]
LATE = {"A": ["oh and", "also", "oh, and", "one more thing,", "and make sure it's", "btw"],
        "B": ["by the way,", "forgot to mention,", "plus", "oh I almost forgot,", "and it should be",
              "ek aur cheez,"],
        "C": ["oh and", "also", "and make sure it's", "one more thing,", "oh, and it has to be", "btw",
              "and preferably", "also it should be"],
        "D": ["oh and", "also", "and it should be", "oh, also", "and make it", "one more thing,"]}

EN = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
      "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}
HI = {1: "ek", 2: "do", 3: "teen", 4: "chaar", 5: "paanch", 6: "chhe", 7: "saat", 8: "aath", 9: "nau",
      10: "das", 11: "gyarah", 12: "barah", 13: "terah", 14: "chaudah", 15: "pandrah", 16: "solah",
      17: "satrah", 18: "atharah", 19: "unnis"}


def en_words(n, hyphen=False):
    if n < 20:
        return EN[n]
    t, u = divmod(n, 10)
    return TENS[t] + (("-" if hyphen else " ") + EN[u] if u else "")


def price_text(v, pool, hindi):
    """A spoken / typed form of v rupees (v is a multiple of 100, or an exact catalogue price)."""
    forms = [f"{v}", f"{v:,}", f"₹{v:,}", f"Rs.{v}", f"{v} rupees", f"rs {v}"]
    if v % 100 == 0:
        th, h = divmod(v // 100, 10)
        if h == 0:
            forms += [f"{th}k", f"{th}K", f"{en_words(th)} thousand", f"{th} thousand"]
        else:
            forms += [f"{v / 1000:g}k", f"{en_words(v // 100, hyphen=pool == 'B')} hundred",
                      f"{en_words(th)} thousand {en_words(h)} hundred" if th else f"{en_words(h)} hundred"]
            if h == 5 and th:
                forms += [f"{en_words(th)} and a half thousand", f"{th}.5 thousand"]
        if pool == "B":
            forms += [f"{v}/-", f"INR {v}", f"₹ {v}"]
            if h == 0:
                forms += [f"{th} grand"]
    if hindi and v % 100 == 0:
        th, h = divmod(v // 100, 10)
        if h == 0 and th in HI:
            forms = [f"{HI[th]} hazaar"]
        elif h == 5 and th == 1:
            forms = ["dedh hazaar", "pandrah sau"]
        elif h == 5 and th == 2:
            forms = ["dhai hazaar"]
        elif h == 5 and th in HI:
            forms = [f"saadhe {HI[th]} hazaar"]
        elif 10 < v // 100 < 20:
            forms = [f"{HI[v // 100]} sau"]
    return random.choice(forms)


def size_text(cat, v, pool, hindi):
    if v.isdigit() and int(v) <= 11:
        n = int(v)
        forms = {"A": [f"size {v}", f"UK {v}", f"{v} UK", f"size {en_words(n)}", f"uk size {v}",
                       f"size {v} uk"],
                 "B": [f"size-{v}", f"sz {v}", f"{en_words(n)} number", f"{v} number", f"UK{v}",
                       f"size {en_words(n)} please"],
                 "C": [f"size {v}", f"UK {v}", f"{v} UK", f"size {en_words(n)}", f"UK size {v}"],
                 "D": [f"size {v}", f"UK {v}", f"size no. {v}", f"{v} size", f"size {en_words(n)}"]}[pool]
        if hindi and n in HI:
            forms = [f"{HI[n]} number"]
        return random.choice(forms)
    if v.isdigit():
        return random.choice({"A": [f"waist {v}", f"{v} waist", f"size {v}"],
                              "B": [f"W{v}", f"{v} inch waist", f"waist size {v}"],
                              "C": [f"waist {v}", f"{v} waist", f"size {v}", f"{v} inch waist"],
                              "D": [f"waist {v}", f"{v} waist", f"size {v}", f"{v}W"]}[pool])
    letter = {
        "A": {"XS": ["XS", "extra small", "extra-small", "size XS"], "S": ["small", "S size", "size S"],
              "M": ["medium", "M", "size medium", "M size"], "L": ["large", "size L", "L size"],
              "XL": ["XL", "extra large", "size XL"], "XXL": ["XXL", "2XL", "double XL"]},
        "B": {"XS": ["x-small", "xs size"], "S": ["size small", "small size"],
              "M": ["med", "medium size", "size M"], "L": ["size large", "lrg", "large size"],
              "XL": ["x-large", "extra-large", "XL size"], "XXL": ["xx-large", "double extra large", "2 XL"]},
        "C": {"XS": ["XS", "extra small", "XS size"], "S": ["small", "S", "size S", "S size"],
              "M": ["medium", "M", "M size", "size M"], "L": ["large", "L", "L size", "size large"],
              "XL": ["XL", "extra large", "XL size", "x-large"], "XXL": ["XXL", "2XL", "double XL", "XXL size"]},
        "D": {"XS": ["XS", "extra small"], "S": ["small", "S", "small size"], "M": ["medium", "M", "medium size", "size M"],
              "L": ["large", "L", "large size"], "XL": ["XL", "extra large", "1XL"], "XXL": ["XXL", "2XL", "XXL size"]},
    }[pool]
    return random.choice(letter[v])


# ----------------------------------------------------------------------------- typos
def typo(word):
    """One keyboard-style edit on a word of five or more letters."""
    if len(word) < 5 or not word.isalpha():
        return word
    i = random.randrange(1, len(word) - 1)
    op = random.choice(["drop", "dup", "swap", "sub"])
    if op == "drop":
        return word[:i] + word[i + 1:]
    if op == "dup":
        return word[:i] + word[i] + word[i:]
    if op == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    return word[:i] + random.choice("aeiou") + word[i + 1:]


def maybe_typo(phrase, rate):
    out = []
    for w in phrase.split(" "):
        out.append(typo(w) if random.random() < rate else w)
    return " ".join(out)


# ----------------------------------------------------------------------------- one request
def value_phrase(f, v, cat, pool, hindi, rate):
    if f == "category":
        return maybe_typo(random.choice(CATS[pool][v]), rate)
    if f == "colour":
        if hindi and v in HI_COLS and random.random() < 0.6:
            return random.choice(HI_COLS[v])
        return maybe_typo(random.choice(COLS[pool][v]), rate)
    if f == "brand":
        if hindi and random.random() < 0.5:
            return f"{maybe_typo(v, rate)} ka"
        return random.choice(BRAND_T[pool]).format(maybe_typo(v, rate))
    if f == "size":
        return size_text(cat, v, pool, hindi)
    t = random.choice(HI_PRICE_T) if hindi and random.random() < 0.6 else random.choice(PRICE_T[pool])
    return t.format(price_text(v, pool, hindi))


def matches(rows, filt):
    return [r for r in rows if all(filt.get(k) is None or str(r[k]) == str(filt[k])
                                   for k in ("category", "colour", "brand", "size"))
            and (filt.get("max_price") is None or r["price"] <= filt["max_price"])]


def make_one(rows, by_cat, pool, rate):
    p = random.choice(rows)
    cat = p["category"]
    filt = {"category": cat, "colour": p["colour"], "size": p["size"] or None, "brand": p["brand"],
            "max_price": None}
    if random.random() < 0.75:
        step = random.choice([100, 500, 500, 1000])
        filt["max_price"] = p["price"] if random.random() < 0.1 else (p["price"] // step + 1) * step
    if random.random() < 0.2:
        filt["brand"] = None
    if filt["size"] and random.random() < 0.15:
        filt["size"] = None
    if len(matches(by_cat[cat], filt)) != 1:
        return None
    hindi = random.random() < 0.12
    fields = [f for f in ("colour", "brand", "category", "size", "max_price") if filt[f] is not None]
    random.shuffle(fields)
    if "category" in fields and random.random() < 0.5:      # category tends to come early
        fields.remove("category")
        fields.insert(random.randrange(0, 2), "category")
    kind = random.random()
    tags = []
    # segments: (text, effect) where effect = (field, value) applied at the segment's last word
    segs = [(random.choice(HI_OPENERS if hindi else OPENERS[pool]), None)]
    late = None
    if kind < 0.2 and len(fields) >= 3:
        late = fields.pop()
    corr = None
    if 0.2 <= kind < 0.42:
        corr = random.choice(["imm", "imm", "end", "end", "not", "multi"])
    w_text = None
    corr_field = random.choice([f for f in fields if f != "max_price"] or fields)

    def wrong_value(f):
        if f == "category":
            fam = next(g for g in FAMILIES if cat in g)
            return random.choice([c for c in fam if c != cat])
        if f == "colour":
            return random.choice([c for c in COLS[pool] if c != filt["colour"]])
        if f == "brand":
            return random.choice(sorted({r["brand"] for r in by_cat[cat]} - {filt["brand"]}) or ["Pacevo"])
        if f == "size":
            return random.choice(sorted({r["size"] for r in by_cat[cat]} - {filt["size"]}))
        return filt["max_price"] + random.choice([500, 1000])

    for f in fields:
        if random.random() < 0.15:
            segs.append((random.choice(MID[pool]), None))
        if corr in ("imm", "multi") and f == corr_field:
            w = wrong_value(f)
            segs.append((value_phrase(f, w, cat, pool, hindi, 0) + ",", (f, w)))
            m = random.choice(HI_CORR) if hindi and random.random() < 0.5 else random.choice(CORR_IMM[pool])
            if corr == "multi":
                w2 = wrong_value(f)
                segs.append((m, None))
                segs.append((value_phrase(f, w2, cat, pool, hindi, 0) + ",", (f, w2)))
                m = random.choice(["actually no, make it", "no wait, actually", "hmm no,"])
            segs.append((m, None))
        if corr == "not" and f == corr_field:
            w = wrong_value(f)
            w_text = value_phrase(f, w, cat, pool, hindi, 0)
            segs.append((w_text + ",", (f, w)))
            continue  # wrong value first; the "Y not X" fix comes at the end
        segs.append((value_phrase(f, filt[f], cat, pool, hindi, rate), (f, filt[f])))
    if late:
        segs[-1] = (segs[-1][0] + random.choice([".", ",", ""]), segs[-1][1])
        segs.append((random.choice(LATE[pool]), None))
        segs.append((value_phrase(late, filt[late], cat, pool, hindi, rate), (late, filt[late])))
        tags.append("late_constraint")
    if corr == "end":
        w = wrong_value(corr_field)
        # rewrite: the earlier mention of corr_field said the wrong value
        for i, (t, e) in enumerate(segs):
            if e and e[0] == corr_field:
                segs[i] = (value_phrase(corr_field, w, cat, pool, hindi, 0), (corr_field, w))
        segs[-1] = (segs[-1][0] + random.choice([".", ",", ""]), segs[-1][1])
        segs.append((random.choice(CORR_END[pool]), None))
        segs.append((value_phrase(corr_field, filt[corr_field], cat, pool, hindi, 0),
                     (corr_field, filt[corr_field])))
    if corr == "not":
        # "... wait, size 10 not 9" / "... actually blue, not black"
        segs[-1] = (segs[-1][0] + random.choice([".", ","]), segs[-1][1])
        segs.append((random.choice(["wait,", "actually,", "sorry,", "hmm,"]), None))
        segs.append((value_phrase(corr_field, filt[corr_field], cat, pool, hindi, 0),
                     (corr_field, filt[corr_field])))
        segs.append(("not " + w_text, None))
    if corr:
        tags.append("correction")
    if hindi:
        tags.append("code_mixed")
        segs.append((random.choice(["chahiye", "dikhao na", "milega?", "hai kya?", ""]), None))
    else:
        segs.append((random.choice(FILLERS[pool]), None))

    words, state, effects = [], {}, []
    for text, eff in segs:
        ws = text.split()
        if not ws:
            continue
        words += ws
        effects += [None] * (len(ws) - 1) + [eff]
    if len(words) < 4:
        return None
    # earliest: first word after which the said-so-far filters match only the target, for good
    ok_from = None
    for t, eff in enumerate(effects, 1):
        if eff and eff[1] is not None:
            state[eff[0]] = eff[1]
        elif eff and eff[1] is None:
            state.pop(eff[0], None)
        unique = "category" in state and [r["product_id"] for r in matches(rows, state)] == [p["product_id"]]
        if unique and ok_from is None:
            ok_from = t
        elif not unique:
            ok_from = None
    if ok_from is None or state != {k: v for k, v in filt.items() if v is not None}:
        return None
    return {"text": " ".join(words), "words": words, "filters": filt, "target": p["product_id"],
            "earliest": ok_from, "tags": tags, "pool": pool, "synthetic": True}


def build(pool, n, seed, rate=None):
    rate = {"A": 0.08, "B": 0.08, "C": 0.05, "D": 0.05}[pool] if rate is None else rate
    random.seed(seed)
    rows = list(csv.DictReader(open(CAT, encoding="utf-8")))
    for r in rows:
        r["price"] = int(r["price"])
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r)
    out = []
    while len(out) < n:
        q = make_one(rows, by_cat, pool, rate)
        if q:
            q = {"id": f"ho{pool}-{len(out) + 1:04d}", **q}
            out.append(q)
    return out


def main():
    import sys
    want = set(sys.argv[1:]) or {"A", "B", "C", "D"}
    for pool, seed in (("A", 101), ("B", 202), ("C", 303), ("D", 404)):
        if pool not in want:
            continue
        out = build(pool, 300, seed)
        path = ROOT / "data" / f"heldout_{pool}.jsonl"
        with open(path, "w", encoding="utf-8") as fh:
            for r in out:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"wrote {len(out)} pool-{pool} requests -> {path}")


if __name__ == "__main__":
    main()
