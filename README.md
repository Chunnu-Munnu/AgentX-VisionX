# AgentX Challenge 1: Anticipatory Commerce (Team VISION-X)

| | |
|---|---|
| Competition | AgentX: The Agentic Commerce Challenge, Techfest 2026-27, IIT Bombay |
| Challenge | **Challenge 1: Anticipatory Commerce** |
| Team | VISION-X · Team ID **TM-0E3AB9FE986** · Competition ID AX-EC94DB2E54C5 |
| Members | Amogh Sharma (Team Leader), Ananya, Pratyush Bhatia, Adarsh Rajesh · PES University |
| Round 1 deadline | **30 Nov 2026, 11:59 PM IST** (only the team leader's submission counts) |

A shopping agent that reads a request one word at a time, predicts the filters (category, colour, size, brand, budget), runs one early search, and commits to a product only when the expected value of committing is positive. Plain Python 3.9+, standard library only: no GPU, no network, no API keys, no vendor service. Code and the per-module guide are in [`code/`](code/README.md); the one-page design is [`code/ARCHITECTURE.md`](code/ARCHITECTURE.md).

## Setup and reproduction

```bash
cd code
python -m unittest discover -s tests                # 29 tests
python run_eval.py                                  # official evaluate.py on dev.jsonl -> outputs/dev_*
python run_eval.py --data ../data/heldout_D.jsonl   # any held-out set
python run_eval.py --kit ../data/ps1-anticipatory-commerce-v2 --out ../outputs/kit_v2   # revised kit, same scores
python tune_gate.py                                 # 5-fold CV of the commit gate
python demo.py                                      # word-by-word trace for the video
```

The organisers' starter kit is included unchanged in `data/ps1-anticipatory-commerce/` (v1) and `data/ps1-anticipatory-commerce-v2/` (v2: same catalogue, dev set and search; only Rezolve wording removed from README and a docstring).

## Results (official evaluate.py, honest reading)

| Set (300 requests) | Baseline | Round 1 | **Final** | Safe mode (`AGENTX_MARGIN=0.15`) |
|---|---|---|---|---|
| dev.jsonl (real, public) | 20.0 | 47.7 | **47.7** (acc 1.000, 4 wrong commits, earliness 15.1 % of best 16.3 %, 1.00 search) | 42.9 (1 wrong) |
| heldout_A (tuning) | 11.7 | 43.9 | 43.8 (acc 1.000, 6 wrong) | 40.7 (0) |
| heldout_B (tuning) | 8.9 | 33.5 | 42.4 (acc 0.990, 5 wrong) | 39.4 (1) |
| heldout_C (tuning in round 2) | 13.1 | 39.0 | 44.6 (acc 1.000, 8 wrong) | 40.3 (0) |
| **heldout_D (blind)** | 15.2 | 35.4 | **35.2** (acc 0.833, 4 wrong) | 33.2 (0) |

- Dev was already at 47.7 of a ceiling of about 49.8 (0.4 + 0.6 × 16.3 %) and did not move in round 2.
- Round 2 (this update) added colour and category vocabulary, more correction phrases, a hold when the request ends on "oh"/"and"/"also", and two rules so generic words ("tops") and common modifiers ("training", "party") no longer override hard evidence. That lifted B and C, which we read while making the changes.
- **D is the only blind number.** It was written before any round-2 change and scored only twice (old code 35.4, final 35.2). The improvements did not transfer to wording nobody had typed into the tables. Expect the hidden set to land between D and dev depending on how much new wording it uses (the kit says "some").
- All held-out sets come from our own generator (`code/make_heldout_set.py`, ground truth from catalogue.csv), not from the organisers.
- Gate 5-fold cross-validation on dev: 46.8 on held-out folds vs 47.7 in-sample.
- Latency 0.33 ms/word on dev (p95 about 1 ms), laptop CPU.

Details: `outputs/robustness_summary.txt`.

## What the problem statement asks for, and where it is

| Deliverable (PS, Round 1) | File | Status |
|---|---|---|
| Abstract, max 500 words: impact, cost estimate, innovation, build summary | `paper/AgentX_TM-0E3AB9FE986_Abstract.pdf` (source `paper/paper.html`) | Done. 1 page, 498 words on the page including title and table, single-column IEEE, black text, black border, Team VISION-X + Team ID header and footer, all four members. Prose run through the humanizer |
| 3-minute demo video | `demo_video_script.md` (2:55 shot list and narration) | **You record it** |
| Code repository | this folder (git repo, one local commit) | **You push it** (public GitHub) |
| Outputs on the public dev set | `outputs/dev_results.jsonl` (evaluate.py `--log` format), `outputs/dev_metrics.txt`, `outputs/dev_commit_trace.txt` | Done, regenerated with the final code |
| 1-page architecture note (Technical-depth evidence in the scorecard) | `paper/AgentX_TM-0E3AB9FE986_Architecture_Note.pdf` (from `code/ARCHITECTURE.md`) | Done, 1 page |
| Robustness evidence (corrections, late constraints) | `outputs/robustness_summary.txt`, per-tag tables inside each `*_metrics.txt` | Done |
| "List of Rezolve Labs capabilities used" | `Code_Repository_Link.txt` says "none" | See the note below |

**Rezolve Labs note.** Per the 22 Nov update you relayed, the Rezolve requirement was removed, and the v2 starter kit's README indeed drops all Rezolve text. However, the file `AgentX_Problem_Statement_v2.pdf` in this folder still contains the requirement (it is the version that *adds* the "Rezolve Labs capabilities (required)" sections and the "list of Rezolve Labs capabilities used" deliverable; the older `AgentX_Problem_Statement.pdf` does not have them). If the organisers' current PDF on techfest.org still says "must use", ask in the portal's Doubt section. Everything is written so it stays true either way: no reported number uses any vendor service, and an optional, never-run Rezolve search adapter (`code/agentx/backends.py`, `code/rezolve_setup.py`) is described as such.

## Submission format (from the PS)

All deliverables go in **one Google Drive folder**, which must contain the documents, the code repository link and the demo video. The **team leader** pastes the folder link into the **"Submission Link"** field on techfest.org.

Ready-to-upload folder: `upload/AgentX_VISION-X_TM-0E3AB9FE986/`

```
AgentX_VISION-X_TM-0E3AB9FE986/
├── 00_Contents.txt
├── AgentX_TM-0E3AB9FE986_Abstract.pdf
├── AgentX_TM-0E3AB9FE986_Architecture_Note.pdf
├── AgentX_TM-0E3AB9FE986_Demo.mp4 -- PLACEHOLDER.txt   <- replace with the recorded video
├── Code_Repository_Link.txt                            <- replace <<PASTE PUBLIC GITHUB URL HERE>>
└── outputs/  dev_results.jsonl, dev_metrics.txt, dev_commit_trace.txt,
              dev_metrics_safe_mode_margin0.15.txt, robustness_summary.txt,
              gate_kfold.txt, heldout_A/B/C/D_metrics.txt, synthetic_stress_metrics.txt
```

## Folder map

```
06_AgentX_Agentic_Commerce/
├── README.md, demo_video_script.md, .gitignore
├── paper/    paper.html, architecture_note.html, AgentX_TM-0E3AB9FE986_Abstract.pdf, AgentX_TM-0E3AB9FE986_Architecture_Note.pdf
├── code/     agent.py, agentx/ (parser, lexicon, gate, backends, llm), run_eval.py, demo.py, tune_gate.py,
│             make_heldout_set.py, make_stress_set.py, rezolve_setup.py (optional), tests/, README.md, ARCHITECTURE.md, LICENSE
├── data/     ps1-anticipatory-commerce/ (kit v1), ps1-anticipatory-commerce-v2/ (kit v2), heldout_A/B/C/D.jsonl, synthetic_stress.jsonl
├── outputs/  dev_*, heldout_*, synthetic_stress_*, robustness_summary.txt, gate_kfold.txt, kit_v2/
└── upload/   AgentX_VISION-X_TM-0E3AB9FE986/  (Drive staging, git-ignored)
Not in git: problem statement PDFs, kit zips, the unused Challenge 2 kit, upload/.
```

## Problem statement versions (checked 29 Nov 2026)
`AgentX_Problem_Statement_CURRENT_portal_29Nov.pdf` is the copy techfest.org serves today (AgentX.docx_2_compressed.pdf). It has **no Rezolve requirement**; Rezolve is mentioned only as the party that ships the starter kit. `AgentX_Problem_Statement_v2.pdf` (the file the 22 Nov email links to) is the older Rezolve-required version, so ignore it. The Rezolve claims removed in this round therefore match the current rules. One wording change in the current version: "Teams may use any model, open or commercial, for reasoning as part of the solution."
