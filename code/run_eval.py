"""Run the kit's official evaluate.py on our agent and save the outputs.

    python run_eval.py                       # dev.jsonl -> ../outputs/
    python run_eval.py --data other.jsonl    # any file in the same format
    python run_eval.py --kit ../data/ps1-anticipatory-commerce-v2   # score with another kit's evaluate.py

Writes:
    ../outputs/dev_results.jsonl   one line per request (the kit's --log format)
    ../outputs/dev_metrics.txt     the scorer's printout, including the baseline comparison
    ../outputs/dev_commit_trace.txt per-request summary: when we committed vs the best possible
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KIT = ROOT / "data" / "ps1-anticipatory-commerce"
OUT = ROOT / "outputs"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", default=str(KIT), help="kit folder holding evaluate.py (and dev.jsonl)")
    ap.add_argument("--data", default=None, help="requests file (default: <kit>/dev.jsonl)")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    kit = Path(args.kit).resolve()
    args.data = args.data or str(kit / "dev.jsonl")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = "dev" if Path(args.data).stem == "dev" else Path(args.data).stem
    log = out / f"{stem}_results.jsonl"
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, str(kit / "evaluate.py"), "--agent", "agent.py",
                           "--data", args.data, "--log", str(log)],
                          capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(HERE))
    # (relative agent path: evaluate.py splits --agent on ":" which breaks Windows drive letters)
    text = proc.stdout.replace(str(log), f"outputs/{log.name}")
    sys.stdout.write(text)
    if proc.returncode:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)
    (out / f"{stem}_metrics.txt").write_text(text, encoding="utf-8")

    reqs = {json.loads(l)["id"]: json.loads(l) for l in open(args.data, encoding="utf-8") if l.strip()}
    lines = ["id         tags                    words  committed_at  best_possible  final_ok  wrong"]
    for l in open(log, encoding="utf-8"):
        r = json.loads(l)
        at = r["commits"][0][0] if r["commits"] else "-"
        best = reqs[r["id"]].get("earliest", "-")
        lines.append(f"{r['id']:10} {','.join(r['tags']) or 'plain':23} {r['words']:5}  {str(at):12}  "
                     f"{str(best):13}  {str(r['correct']):8}  {r['wrong_commits']}")
    (out / f"{stem}_commit_trace.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
