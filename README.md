# AgentX · Challenge 1: Anticipatory Commerce

**Team VISION-X** · Team ID **TM-0E3AB9FE986** · PES University
Amogh Sharma (Team Leader), Ananya, Pratyush Bhatia, Adarsh Rajesh

> A shopping agent that finds the right product **before the shopper finishes typing** and only commits when committing is a good bet.

**Dev score 47.7 vs the 20.0 baseline** (official `evaluate.py`, ceiling ≈ 49.8) · **100% accuracy** · **1 search per request** · **0.33 ms per word on a laptop CPU** · pure Python standard library, no GPU, no API keys, fully offline.

---

## 1. The problem

A request arrives **one word at a time** ("black running shoes, size nine, under two thousand…"). After each word the agent can wait, search the catalogue, or commit to a product.

| Event | Reward |
|---|---|
| Correct commit | up to **+0.6**, more the earlier it happens |
| Wrong commit | **−1.0** |
| Each extra search | **−0.02** |

So the problem isn't only parsing. It's **deciding when a guess is safe**: commit too early and corrections ("no, make it green") cost a full point; commit too late and the earliness bonus is lost.

## 2. How the agent works

```
 word ─► Incremental parser ─► Filters so far ─► One pool search ─► Local filter ─► Candidates
          (re-reads prefix)    category, colour,   (counted,          (no extra      │
          last mention wins,   size, brand,        once per request)  searches)      ▼
          negation, typos,     budget, soft flags                          Expected-value commit gate
          Hinglish, numbers                                                commit only if  E[gain] − E[penalty] > margin
                                                                               │
                                                     hold on: trailing comma, "oh", "and", "also", "hmm" ◄┘
                                                                               │
                                                     final re-read of the whole request ─► answer
```

| Part | What it does | Why |
|---|---|---|
| **Incremental parser** (`code/agentx/parser.py`) | Re-reads the whole prefix after every word; the last mention of a value wins; handles negation, corrections, typos, abbreviations, English and Hindi number words | Corrections are the main source of wrong commits, so the parser must never be stuck on an early value |
| **Lexicon** (`code/agentx/lexicon.py`) | Builds canonical values and synonyms from `catalogue.csv`, with guarded fuzzy matching | Generalises to new wording without hand-writing every phrase |
| **One-search pool** (`code/agent.py`) | Searches once when the category is known, then narrows the result page locally | Keeps the search cost at exactly 1.00 per request |
| **Expected-value commit gate** (`code/agentx/gate.py`) | Estimates the chance a correction is still coming (fitted on dev) and commits only when expected gain beats expected loss by a margin | Turns "is it safe yet?" into a measurable, tunable decision |
| **Hold cues** | Waits after a trailing comma, "oh", "and", "also", "hmm" | On dev, a correction follows a trailing comma 39% of the time |
| **Final re-read** | Checks the chosen product against the full request before answering | Catches last-word changes |

One knob, `AGENTX_MARGIN`, trades earliness for safety. At `0.15` ("safe mode") the agent makes one wrong commit on dev and none on three of four held-out sets.

Full design note: [`code/ARCHITECTURE.md`](code/ARCHITECTURE.md).

## 3. Results

All numbers come from the organisers' own `evaluate.py` with default settings, 300 requests per set.

| Set | Baseline | **Ours** | Safe mode (margin 0.15) |
|---|---|---|---|
| **dev.jsonl** (public) | 20.0 | **47.7** · acc 1.000 · 4 wrong commits | 42.9 · 1 wrong |
| held-out A | 11.7 | 43.8 · acc 1.000 | 40.7 · 0 wrong |
| held-out B | 8.9 | 42.4 · acc 0.990 | 39.4 · 1 wrong |
| held-out C | 13.1 | 44.6 · acc 1.000 | 40.3 · 0 wrong |
| **held-out D (blind)** | 15.2 | **35.2** · acc 0.833 | 33.2 · 0 wrong |

**On dev:** commits on average at 15.1% of the request (best possible 16.3%), exactly 1.00 search per request, 0.33 ms per word (p95 ≈ 1 ms). 5-fold cross-validation of the commit gate gives 46.8 on held-out folds against 47.7 in-sample, so the gate is not overfitted.

**How to read the held-out sets:** dev is not the hidden test, so we built four extra sets from the catalogue with new phrasings, typos, Hinglish, number formats and late corrections (`code/make_heldout_set.py`, deterministic seeds). We used A–C while improving the parser. **D was written before the last round of changes and scored only twice**, so it is our honest estimate for wording the agent has never seen. Full breakdown by request type: [`outputs/robustness_summary.txt`](outputs/robustness_summary.txt).

## 4. Run it (2 minutes)

Python 3.9+; nothing to install.

```bash
git clone https://github.com/Chunnu-Munnu/AgentX-VisionX.git
cd AgentX-VisionX/code
python -m unittest discover -s tests        # 31 tests
python run_eval.py                          # official evaluate.py on dev -> ../outputs/dev_results.jsonl, dev_metrics.txt
python demo.py --id dev-0291                # watch one request word by word
python demo.py "need jet black low tops UK 9 from Pacevo under six thousand, oh and make it size 10"
python run_eval.py --data ../data/heldout_D.jsonl   # blind held-out set
python tune_gate.py                         # 5-fold CV of the commit gate
```

Safe mode (Windows PowerShell): `$env:AGENTX_MARGIN="0.15"; python run_eval.py`. On Linux/macOS: `AGENTX_MARGIN=0.15 python run_eval.py`.

The organisers' starter kit is included unchanged in `data/ps1-anticipatory-commerce/` and `data/ps1-anticipatory-commerce-v2/`. The agent reads `catalogue.csv` only to build its vocabulary and finds products only through counted searches.

### Interactive demo

```bash
cd code && python serve_ui.py               # open http://localhost:8000 (standard library only, offline)
```

Streams a request word by word through the real agent: parsed filters, candidate count and top products, the commit gate (expected gain vs penalty + margin, and why it holds), searches used, the COMMIT moment and the final answer checked against ground truth. A Results tab charts baseline vs ours on dev and held-out A to D; a safe-mode switch reruns at margin 0.15.

![Demo UI](docs/ui.png)

## 5. Dev-set outputs (Round 1 deliverable)

| File | Contents |
|---|---|
| [`outputs/dev_results.jsonl`](outputs/dev_results.jsonl) | Per-request log in the `evaluate.py --log` format |
| [`outputs/dev_metrics.txt`](outputs/dev_metrics.txt) | Score, accuracy, earliness, searches, per-tag breakdown |
| [`outputs/dev_commit_trace.txt`](outputs/dev_commit_trace.txt) | The word each commit happened on, and why |
| [`outputs/robustness_summary.txt`](outputs/robustness_summary.txt) | Held-out and safe-mode comparison |

## 6. Cost and deployment

The agent is plain Python with no model calls, so it runs on any small CPU server; one core handles thousands of words per second. There is no per-request API cost. Optional adapters for an LLM re-read and an external product search exist in the code (`code/agentx/llm.py`, `code/agentx/backends.py`). Both are **off by default and not used for any reported number**.

## 7. Limitations and next steps

- **Unseen wording is the main gap.** The blind set D scores 35.2 against 47.7 on dev; most misses are words that are not in the vocabulary yet.
- **Next:** a small semantic fallback (embedding match on unknown words) used only when the rule parser has no value, plus per-category correction rates for the gate.
- All held-out sets come from our own generator, not from the organisers, so the hidden test may differ.

## 8. Repository map

```
code/       agent.py, agentx/ (parser, lexicon, gate, backends, llm), run_eval.py, demo.py,
            tune_gate.py, make_heldout_set.py, tests/, ARCHITECTURE.md, README.md
data/       organisers' starter kit (v1, v2) and our held-out sets A–D
outputs/    dev-set outputs and held-out metrics
paper/      Round 1 abstract and architecture note (PDF + HTML source)
```

## Acknowledgements

Built for **AgentX: The Agentic Commerce Challenge** at Techfest 2026-27, IIT Bombay, with challenge partner **Rezolve AI**. Rezolve AI designed the anticipatory-commerce problem and provided the starter kit (product catalogue, dev requests, counted `search.py`) and the official `evaluate.py` used for every score in this README.

Licence: MIT (see `LICENSE`).
