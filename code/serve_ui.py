"""Interactive demo UI for the agent (standard library only, fully offline).

    cd code && python serve_ui.py            # then open http://localhost:8000
    python serve_ui.py --port 8080

The page streams a request word by word. Every value it shows comes from stepping the real
Agent exactly as the kit's evaluate.py does (start -> observe(word) ... -> finish), with the
kit's counted Tools; the server records what the agent computed at each word.
"""
import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KIT = ROOT / "data" / "ps1-anticipatory-commerce"
OUT = ROOT / "outputs"
UI = HERE / "ui"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(HERE))

from evaluate import Tools  # noqa: E402
from agent import Agent, TRAILING_JOINERS  # noqa: E402
from agentx.gate import CommitGate  # noqa: E402

PRESETS = [
    {"label": "Plain", "id": "dev-0291", "file": "dev"},
    {"label": "Correction", "id": "dev-0191", "file": "dev"},
    {"label": "Late change", "id": None, "file": None,
     "text": "need jet black low tops UK 9 from Pacevo under six thousand, oh and make it size 10"},
    {"label": "Hinglish (held-out A)", "id": "hoA-0183", "file": "heldout_A"},
]


def _load(name):
    p = KIT / "dev.jsonl" if name == "dev" else ROOT / "data" / f"{name}.jsonl"
    return {json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()}


class TracingAgent(Agent):
    """The real Agent; _confidence is wrapped only to record what it computed."""

    def _confidence(self, r, cands):
        conf, feats = super()._confidence(r, cands)
        self._last = (r, cands, conf, feats)
        return conf, feats


def hold_reason(agent, r, cands, conf):
    """Name the branch of Agent._confidence that produced this value (same checks, same order)."""
    if not cands or not agent.pool_complete:
        return "no candidate pool yet" if agent.pool is None else "no product matches"
    if len(cands) > 1:
        return f"{len(cands)} products still match"
    if not agent._candidates(r):
        return "a guessed value contradicts the only match"
    if r.fields["category"] is None or "category" in r.soft:
        return "category is still a guess"
    if r.open_tail:
        return "phrase still open"
    w = agent.words[-1]
    if agent.hold_at_full_stop and w.rstrip("\"')").endswith((".", "!", "?")):
        return "full stop: a late edit often follows"
    last_value = max(r.pos.values(), default=-1)
    if r.corrections and r.corrections[-1] > last_value:
        return "correction cue: waiting for the new value"
    if r.negations and r.negations[-1] >= last_value:
        return "negation: waiting for the new value"
    if r.pending_corr or (agent.hold_on_hesitation and r.hesitation):
        return "hesitation: a correction may be starting"
    if w.strip(",.!?;:").lower() in TRAILING_JOINERS:
        return f"“{w.strip(',.!?;:')}”: more is coming"
    if conf < 1.0:
        return "comma after the last value" if w.rstrip("\"')").endswith((",", ";", ":")) \
            else "expected gain below margin"
    return None


def run(text, margin):
    tools = Tools()
    agent = TracingAgent(tools, gate=CommitGate(margin=margin))
    agent.start("ui")
    steps = []
    for i, w in enumerate(text.split(), 1):
        agent._last = None
        out = agent.observe(w)
        step = {"i": i, "word": w, "filters": out["filters"], "confidence": out["confidence"],
                "searches": tools.searches, "commit": out.get("commit")}
        if agent._last:
            r, cands, conf, feats = agent._last
            step["n_cands"] = None if cands is None else len(cands)
            step["top"] = [{k: p.get(k) for k in ("product_id", "title", "brand", "colour", "size", "price")}
                           for p in (cands or [])[:5]]
            step["soft"] = sorted(r.soft)
            step["corrections"] = len(r.corrections)
            step["hold"] = None if out.get("commit") else hold_reason(agent, r, cands, conf)
            if feats is not None:
                g = agent.gate
                p = g.p_wrong(feats)
                sh = g.share(feats)
                step["gate"] = {"p_wrong": round(p, 4), "share": round(sh, 4),
                                "gain": round((1 - p) * 0.6 * sh, 4), "penalty": round(p * 1.0, 4),
                                "ev": round(g.expected_value(feats), 4), "margin": g.margin}
        steps.append(step)
    final = agent.finish()
    product = next((p for p in (agent.pool or []) if p["product_id"] == final), None)
    return {"text": text, "margin": margin, "steps": steps, "final": final,
            "final_product": product and {k: product.get(k) for k in ("product_id", "title", "brand", "price")},
            "searches": tools.searches, "committed": agent.committed}


def metrics():
    def grab(path):
        t = path.read_text(encoding="utf-8")
        g = lambda pat: (lambda m: m.groups() if m else None)(re.search(pat, t))  # noqa: E731
        s, a, srch, lat, earl = (g(r"SCORE\s+([\d.]+)\s+\(baseline ([\d.]+)\)"),
                                 g(r"accuracy\s+([\d.]+)\s+\(baseline ([\d.]+)\)"),
                                 g(r"searches/request\s+([\d.]+)"), g(r"latency\s+([\d.]+) ms/word"),
                                 g(r"\(([\d.]+)% of the request"))
        wrong = g(r"wrong commits\s+(\d+)")
        return {"score": float(s[0]), "baseline": float(s[1]), "accuracy": float(a[0]),
                "baseline_accuracy": float(a[1]), "searches": float(srch[0]), "latency_ms": float(lat[0]),
                "earliness_pct": float(earl[0]) if earl else None, "wrong_commits": int(wrong[0]) if wrong else None}
    rows = []
    for label, fn in [("Dev", "dev_metrics.txt"), ("Held-out A", "heldout_A_metrics.txt"),
                      ("Held-out B", "heldout_B_metrics.txt"), ("Held-out C", "heldout_C_metrics.txt"),
                      ("Held-out D", "heldout_D_metrics.txt"),
                      ("Dev, safe mode", "dev_metrics_safe_mode_margin0.15.txt")]:
        if (OUT / fn).exists():
            rows.append(dict(set=label, file=f"outputs/{fn}", **grab(OUT / fn)))
    return rows


def presets():
    files = {}
    res = []
    for p in PRESETS:
        q = dict(p)
        if p["id"]:
            files.setdefault(p["file"], _load(p["file"]))
            rec = files[p["file"]][p["id"]]
            q["text"], q["target"] = rec["text"], rec["target"]
        res.append(q)
    return res


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj):
        self._send(200, json.dumps(obj), "application/json")

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/api/run":
                text = (q.get("text") or [""])[0].strip()[:400]
                margin = float((q.get("margin") or ["0.02"])[0])
                return self._json(run(text, margin) if text else {"error": "empty request"})
            if u.path == "/api/metrics":
                return self._json(metrics())
            if u.path == "/api/presets":
                return self._json(presets())
        except Exception as e:  # show the error in the page rather than a dropped connection
            return self._send(500, json.dumps({"error": str(e)}), "application/json")
        name = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        f = (UI / name).resolve()
        if UI.resolve() not in f.parents or not f.is_file():
            return self._send(404, "not found", "text/plain")
        ctype = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
                 ".svg": "image/svg+xml"}.get(f.suffix, "application/octet-stream")
        self._send(200, f.read_bytes(), ctype + "; charset=utf-8")

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"AgentX demo UI on http://localhost:{args.port}  (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
