# AgentX Challenge 1: Anticipatory Commerce (agent code)

**Team VISION-X** · Team ID **TM-0E3AB9FE986** · Competition ID AX-EC94DB2E54C5
Members: Amogh Sharma (Team Leader), Ananya, Pratyush Bhatia, Adarsh Rajesh (PES University)

A shopping agent that reads a request one word at a time. It predicts the shopper's filters (category, colour, size, brand, budget), runs one early search, and commits to a product once a single candidate is left on hard evidence and the expected value of committing now is positive. Before giving its final answer it re-reads the full request and checks the answer against it.

The agent is plain Python 3.9+ with the standard library only. It needs no GPU, no network and no API key. No vendor service is used.

## Results (the kit's own `evaluate.py`, default settings)

| Set (300 requests each) | Baseline | **Ours** | Safe mode (`AGENTX_MARGIN=0.15`) |
|---|---|---|---|
| dev.jsonl (real, public) | 20.0 | **47.7** (acc 1.000, 4 wrong commits) | 42.9 (1 wrong) |
| heldout_A (tuning) | 11.7 | 43.8 (acc 1.000, 6 wrong) | 40.7 (0) |
| heldout_B (tuning) | 8.9 | 42.4 (acc 0.990, 5 wrong) | 39.4 (1) |
| heldout_C (tuning in round 2) | 13.1 | 44.6 (acc 1.000, 8 wrong) | 40.3 (0) |
| heldout_D (**blind**) | 15.2 | **35.2** (acc 0.833, 4 wrong) | 33.2 (0) |

Dev in detail: earliness 15.1 % of the request (best possible 16.3 %), 1.00 search per request, 0.33 ms per word (p95 about 1 ms) on a laptop CPU. The ceiling on dev is about 0.4 + 0.6 × 16.3 % ≈ 49.8.

How to read the held-out numbers: all four sets come from our generator (`make_heldout_set.py`) with ground truth from `catalogue.csv`. A, B and C were used while improving the parser. D was written before the round-2 changes and scored only twice (35.4 on the old code, 35.2 on the final code), so it is the honest estimate for wording the parser has not seen. Full table and caveats: `../outputs/robustness_summary.txt`. Gate 5-fold cross-validation on dev: 46.8 on held-out folds vs 47.7 in-sample (`../outputs/gate_kfold.txt`).

## Setup and reproduction

```bash
git clone <repo-url> && cd <repo>/code
python --version                                    # 3.9 or newer; nothing to pip install
python -m unittest discover -s tests                # 31 parser / gate / agent / backend / UI tests
python run_eval.py                                  # dev.jsonl -> ../outputs/dev_results.jsonl, dev_metrics.txt, dev_commit_trace.txt
python run_eval.py --data ../data/heldout_D.jsonl   # any file in the same format
python run_eval.py --kit ../data/ps1-anticipatory-commerce-v2 --out ../outputs/kit_v2   # revised kit's evaluate.py (same scores)
python tune_gate.py                                 # 5-fold CV of the commit gate (about 10 s)
python make_heldout_set.py                          # regenerate heldout_A/B/C/D (deterministic seeds)
python demo.py                                      # watch three requests word by word
python demo.py "black Pacevo running shoes size nine under four thousand"
```

Or call the kit's scorer directly from inside `code/` (keep the relative agent path; evaluate.py splits `--agent` on `:`, which breaks Windows drive letters):

```bash
python ../data/ps1-anticipatory-commerce/evaluate.py --agent agent.py --log ../outputs/dev_results.jsonl
```

The kit (`catalogue.csv`, `dev.jsonl`, `search.py`, `evaluate.py`) is included under `../data/ps1-anticipatory-commerce/` exactly as the organisers published it. At run time the agent reads `catalogue.csv` only to build its vocabulary (the kit allows this) and looks products up only through counted searches.

## Interactive demo

```bash
python serve_ui.py        # http://localhost:8000; standard library only, no network
```

`serve_ui.py` steps the real `Agent` with the kit's counted `Tools` (start, observe per word, finish, as evaluate.py does) and serves `ui/index.html`, which animates each word: filters, candidates, gate gain/penalty/margin and hold reason, searches, commit, final answer. Results come from `../outputs/*_metrics.txt`.

![Demo UI](../docs/ui.png)

## Configuration (environment variables; none are needed)

| Variable | Default | Meaning |
|---|---|---|
| `AGENTX_MARGIN` | 0.02 | Commit when expected gain minus expected penalty exceeds this. 0.15 is safe mode |
| `AGENTX_WPF`, `AGENTX_TAIL` | 2.0, 1.0 | Words expected per unstated filter and trailing words (remaining-share estimate) |
| `AGENTX_HOLD_STOP` | 1 | Don't commit on a word ending in "." (late edits usually follow) |
| `AGENTX_HOLD_HESITATION` | 1 | Don't commit after "hmm"/"um" or an unknown word that follows the last value |
| `AGENTX_MAX_SEARCHES` | 6 | Hard cap on searches per request (stretch goal: tunable wasted-search limit) |
| `AGENTX_POOL_K` | 150 | Page size of the category search |
| `AGENTX_LLM_PROVIDER` | none | Optional LLM re-read at the end of a low-confidence request: `none`, `openai` (any OpenAI-compatible server) or `anthropic`, with `AGENTX_LLM_MODEL`, `AGENTX_LLM_API_KEY`, `AGENTX_LLM_BASE_URL`. Not used for any reported number |
| `AGENTX_SEARCH` | local | `local` (kit search.py). `rezolve` switches on an optional, untested external product-search adapter (needs `REZOLVE_API_KEY`, `REZOLVE_KB_ID`; see `rezolve_setup.py`). The competition no longer requires it and no reported number uses it |

## Files

| File | Role |
|---|---|
| `agent.py` | `Agent` class for the kit's evaluate.py: pool search, commit gate, final check and fallbacks |
| `agentx/parser.py` | Stateless incremental parser: token normalisation, last mention wins, negation, open-tail and correction cues, number words (English and Hindi), soft flags on guesses |
| `agentx/lexicon.py` | Canonical values from catalogue.csv, synonym tables with derived variants, typo and abbreviation matching guarded by a common-word list |
| `agentx/gate.py` | Expected-value commit gate with the correction-rate table fitted on dev |
| `agentx/backends.py` | Local search backend (used), optional external-search adapter with local fallback (off). Every call is counted |
| `agentx/llm.py` | Optional LLM filter extractor (off) |
| `run_eval.py` | Runs the official scorer and writes `../outputs/*` |
| `tune_gate.py` | Fits the gate and runs the k-fold check |
| `make_heldout_set.py` | Held-out generator (phrase banks A to D; corrections, typos, Hinglish, number formats) |
| `make_stress_set.py` | Older synthetic stress-set generator |
| `demo.py` | Word-by-word trace of the agent's reading, candidates, confidence and commit |
| `rezolve_setup.py` | Optional, untested helper for the external-search adapter |
| `ARCHITECTURE.md` | One-page architecture note |

## Licence

MIT. See `LICENSE`.
