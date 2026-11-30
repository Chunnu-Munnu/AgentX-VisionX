"""Fit and check the expected-value commit gate (agentx/gate.py) with k-fold cross-validation.

    python tune_gate.py                 # 5-fold CV on dev.jsonl, then a check on the held-out sets
    python tune_gate.py --write         # also print the P_TABLE fitted on all of dev

How: the agent is run once per data set with commits switched off, logging every word at which
a single hard-evidence candidate exists (the moments the gate is asked). Each log row knows
whether that candidate is the target, so any gate setting can be scored exactly and quickly by
replaying "commit at the first row where the gate says yes" through the kit's formula.

Folds: the correction-rate table and the margin / words-per-field / tail knobs are fitted on four
folds of dev and scored on the fifth. The held-out sets (make_heldout_set.py) are never used for
fitting; they only report what the dev-fitted gate does on unseen wording.
"""
import argparse
import importlib.util
import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "data" / "ps1-anticipatory-commerce"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))

spec = importlib.util.spec_from_file_location("kit_evaluate", KIT / "evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

from agent import Agent  # noqa: E402
from agentx.gate import CommitGate  # noqa: E402

GRID = {"margin": [0.0, 0.02, 0.04, 0.06, 0.08, 0.1], "words_per_field": [2.0, 2.5, 3.0],
        "tail_words": [1.0, 2.0, 3.0], "unknown_penalty": [0.0, 0.05, 0.1]}
SMOOTH = 10.0


def load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def collect(reqs):
    """Run with commits off; return per-request info and gate-question rows."""
    rows = []

    class Rec(Agent):
        def __init__(self, tools):
            super().__init__(tools, gate=CommitGate(margin=1e9))
            self.record = rows

    results, _ = ev.run(Rec, reqs)
    info = {}
    for q, r in zip(reqs, results):
        info[q["id"]] = {"n": len(q["words"]), "target": q["target"], "final_ok": r["correct"],
                         "wasted": min(r["wasted"], 10), "tags": q.get("tags", [])}
    by_req = defaultdict(list)
    for rid, t, pid, feats in rows:
        by_req[rid].append((t, pid == info[rid]["target"], feats))
    return info, by_req


def fit_table(by_req, ids, gate):
    wrong, total = defaultdict(float), defaultdict(float)
    for rid in ids:
        for _, ok, f in by_req.get(rid, []):
            k = gate.key(f)
            total[k] += 1
            wrong[k] += 0 if ok else 1
    prior = (sum(wrong.values()) + 1) / (sum(total.values()) + 2)
    # two levels: (unstated, corrected) backs off to the global rate, full cells back off to it
    parent_w, parent_n = defaultdict(float), defaultdict(float)
    for k in total:
        parent_w[k[:2]] += wrong[k]
        parent_n[k[:2]] += total[k]
    table = {}
    for pk in itertools.product([0, 1, 2], [False, True]):
        table[pk] = round((parent_w[pk] + SMOOTH * prior) / (parent_n[pk] + SMOOTH), 4)
        for since, punct in itertools.product([False, True], [",", ""]):
            k = pk + (since, punct)
            table[k] = round((wrong[k] + SMOOTH * table[pk]) / (total[k] + SMOOTH), 4)
    return table


def simulate(info, by_req, ids, gate):
    tot, wrong_commits, early = 0.0, 0, 0.0
    for rid in ids:
        q = info[rid]
        s = 0.4 if q["final_ok"] else 0.0
        for t, ok, f in by_req.get(rid, []):
            if gate.expected_value(f) > gate.margin:
                if ok and q["final_ok"]:
                    s = 0.4 + 0.6 * (q["n"] - t) / q["n"]
                    early += (q["n"] - t) / q["n"]
                elif not ok:
                    s -= 1.0
                    wrong_commits += 1
                break
        tot += s - 0.02 * q["wasted"]
    return 100 * tot / len(ids), wrong_commits, early / len(ids)


def best_params(info, by_req, ids):
    best = None
    for vals in itertools.product(*GRID.values()):
        kw = dict(zip(GRID, vals))
        g = CommitGate(**kw, table={})
        g.table = fit_table(by_req, ids, g)
        sc = simulate(info, by_req, ids, g)
        if best is None or sc[0] > best[0][0]:
            best = (sc, kw, g)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    dev = load(KIT / "dev.jsonl")
    info, by_req = collect(dev)
    ids = [q["id"] for q in dev]
    random.Random(0).shuffle(ids)
    folds = [ids[i::args.folds] for i in range(args.folds)]
    print(f"{args.folds}-fold CV on dev.jsonl (gate fitted on the other folds, scored on this one)")
    print("fold  in-sample  held-out  wrong  earliness  params")
    outs = []
    for k, test in enumerate(folds):
        train = [i for i in ids if i not in set(test)]
        (sc_in, _, _), kw, g = best_params(info, by_req, train)
        sc, wc, early = simulate(info, by_req, test, g)
        outs.append((sc, wc, early, sc_in))
        print(f"{k + 1:4}  {sc_in:9.1f}  {sc:8.1f}  {wc:5}  {early:8.1%}  {kw}")
    print(f"mean  {sum(o[3] for o in outs) / len(outs):9.1f}  {sum(o[0] for o in outs) / len(outs):8.1f}"
          f"  {sum(o[1] for o in outs):5}  {sum(o[2] for o in outs) / len(outs):8.1%}")

    (sc, wc, early), kw, g = best_params(info, by_req, ids)
    print(f"\nall of dev: score {sc:.1f}, wrong commits {wc}, earliness {early:.1%}, params {kw}")
    for name in ("heldout_A", "heldout_B"):
        path = HERE.parent / "data" / f"{name}.jsonl"
        if path.exists():
            hi, hb = collect(load(path))
            s2 = simulate(hi, hb, list(hi), g)
            print(f"{name} with the dev-fitted gate: score {s2[0]:.1f}, wrong commits {s2[1]}, "
                  f"earliness {s2[2]:.1%}")
    if args.write:
        print("\nP_TABLE = {")
        for k in sorted(g.table):
            print(f"    {k}: {g.table[k]},")
        print("}")
        print("DEFAULTS =", {**kw})


if __name__ == "__main__":
    main()
