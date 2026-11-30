"""Watch the agent think, word by word (for the demo video).

    python demo.py "show me maroon size M, oops, XS Tanaro kurta max 1500 for a wedding"
    python demo.py --id dev-0003            # a request from dev.jsonl
    python demo.py                          # three showcase requests
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parent / "data" / "ps1-anticipatory-commerce"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))

from evaluate import Tools  # noqa: E402
from agent import Agent  # noqa: E402

SHOWCASE = ["dev-0291", "dev-0191", "dev-0003"]


def show(agent, tools, text, target=None):
    tools.searches = 0
    agent.start("demo")
    print(f"\nREQUEST: {text}")
    print(f"{'#':>2}  {'word':14} {'cands':>5}  {'conf':>4}  filters")
    for i, w in enumerate(text.split(), 1):
        out = agent.observe(w)
        n = agent.trace[-1][1]
        f = " ".join(f"{k}={v}" for k, v in out["filters"].items() if v is not None)
        mark = f"   <== COMMIT {out['commit']}" if "commit" in out else ""
        print(f"{i:2}  {w:14} {('-' if n is None else n):>5}  {out['confidence']:4.2f}  {f}{mark}")
    final = agent.finish()
    ok = "" if target is None else ("  (correct)" if final == target else f"  (target {target})")
    print(f"FINAL ANSWER: {final}{ok}   searches used: {tools.searches}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*")
    ap.add_argument("--id", action="append")
    args = ap.parse_args()
    tools = Tools()
    agent = Agent(tools)
    if args.text:
        show(agent, tools, " ".join(args.text))
        return
    reqs = {json.loads(l)["id"]: json.loads(l) for l in open(KIT / "dev.jsonl", encoding="utf-8")}
    for rid in args.id or SHOWCASE:
        show(agent, tools, reqs[rid]["text"], reqs[rid]["target"])


if __name__ == "__main__":
    main()
