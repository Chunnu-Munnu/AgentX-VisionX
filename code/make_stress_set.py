"""Generate a SYNTHETIC stress set with phrasings that do not appear in dev.jsonl.

    python make_stress_set.py      # -> ../data/synthetic_stress.jsonl (200 requests, seed 7)

This is our own test data, not Rezolve's. It checks that the agent generalises beyond the
dev wording (the hidden set "uses some wording you will not find in dev.jsonl"). Targets are
computed from catalogue.csv so that the full filters match exactly one product.
"""
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "data" / "ps1-anticipatory-commerce" / "catalogue.csv"
OUT = ROOT / "data" / "synthetic_stress.jsonl"

CAT_WORDS = {
    "running shoes": ["trainers", "sports shoes", "running shoe"], "sneakers": ["canvas shoes", "sneaker"],
    "sandals": ["flip flops", "chappals", "slippers"], "kurtas": ["kurti", "kurtas"],
    "t-shirts": ["tee shirt", "tees", "t-shirts"], "shirts": ["formal shirt", "shirts"],
    "hoodies": ["sweatshirt", "hoody"], "jackets": ["jackets", "windcheater"],
    "jeans": ["denim", "denim jeans"], "track pants": ["track pant", "jogger"],
    "dresses": ["frock", "dresses"], "caps": ["baseball cap", "hat"],
    "backpacks": ["school bag", "laptop bag", "backpacks"], "wallets": ["purse", "card holder"],
    "watches": ["wristwatches", "watches"], "headphones": ["earphones", "headsets"],
}
COL_WORDS = {"grey": ["charcoal", "gray"], "navy": ["dark blue", "navy"], "black": ["jet black", "black"],
             "white": ["off white", "white"], "red": ["crimson", "red"], "beige": ["cream", "khaki"],
             "maroon": ["burgundy", "maroon"], "gold": ["golden"], "olive": ["army green", "olive"]}
SIZE_WORDS = {"S": ["small size", "S"], "M": ["medium size", "M"], "L": ["size large", "L"],
              "XL": ["XL size", "extra large"], "XS": ["extra small", "XS size"], "XXL": ["2XL", "double XL"]}
NUM = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven"}
OPENERS = ["kindly show me", "please find", "I am searching for", "could you get me", "want to buy",
           "need some", "looking to buy"]
PRICE = ["priced below {}", "cheaper than {}", "at most {} rupees", "no more than Rs {}", "lower than {}"]
FILLER = ["for college", "for a trip", "for my sister", "asap", "cheers", "for daily use", ""]
CORR = ["no sorry", "scratch that", "oops I mean", "my bad,", "correction,"]


def words_for(f, v):
    if f == "category":
        return random.choice(CAT_WORDS.get(v, [v]))
    if f == "colour":
        return random.choice(COL_WORDS.get(v, [v]))
    if f == "brand":
        return random.choice([v, f"from {v}", f"{v} brand"])
    if f == "size":
        if v.isdigit() and int(v) <= 11:
            return random.choice([f"UK {v}", f"size {NUM[int(v)]}", f"size {v}"])
        if v.isdigit():
            return random.choice([f"waist {v}", f"{v} waist"])
        return random.choice(SIZE_WORDS[v])
    return random.choice(PRICE).format(v)


def main():
    random.seed(7)
    rows = list(csv.DictReader(open(CAT, encoding="utf-8")))
    for r in rows:
        r["price"] = int(r["price"])
    out = []
    while len(out) < 200:
        p = random.choice(rows)
        filt = {"category": p["category"], "colour": p["colour"], "brand": p["brand"],
                "size": p["size"] or None,
                "max_price": int((p["price"] // 500 + 1) * 500)}
        for f in ("brand", "max_price", "size", "colour"):
            if filt[f] is not None and random.random() < 0.2:
                filt[f] = None
        match = [q for q in rows if all(filt[k] is None or str(q[k]) == str(filt[k])
                 for k in ("category", "colour", "brand", "size"))
                 and (filt["max_price"] is None or q["price"] <= filt["max_price"])]
        if len(match) != 1:
            continue
        order = [f for f in ("colour", "brand", "category", "size", "max_price") if filt[f] is not None]
        random.shuffle(order)
        tags, parts = [], [random.choice(OPENERS)]
        kind = random.random()
        late = order.pop() if kind < 0.2 and len(order) > 2 else None
        for f in order:
            parts.append(words_for(f, filt[f]))
        if 0.2 <= kind < 0.4 and filt["colour"]:
            wrong = random.choice([c for c in COL_WORDS if c != filt["colour"]])
            parts.insert(1, f"{wrong} {random.choice(CORR)}")
            tags.append("correction")
        if late:
            parts.append(random.choice(["oh and", "also"]) + " " + words_for(late, filt[late]))
            tags.append("late_constraint")
        parts.append(random.choice(FILLER))
        text = " ".join(x for x in parts if x).replace(" ,", ",")
        out.append({"id": f"syn-{len(out) + 1:04d}", "text": text, "words": text.split(),
                    "filters": filt, "target": match[0]["product_id"], "tags": tags,
                    "synthetic": True})
    with open(OUT, "w", encoding="utf-8") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(out)} synthetic requests -> {OUT}")


if __name__ == "__main__":
    main()
