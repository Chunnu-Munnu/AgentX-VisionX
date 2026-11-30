# Demo video script (2:55): AgentX Challenge 1

Export as `AgentX_TM-0E3AB9FE986_Demo.mp4`, 1080p, **3:00 or shorter**.

**Title card (0:00 to 0:08), on screen:**
> AgentX: The Agentic Commerce Challenge · Challenge 1: Anticipatory Commerce
> Team VISION-X · Team ID TM-0E3AB9FE986 · Competition ID AX-EC94DB2E54C5
> Amogh Sharma (Team Leader), Ananya, Pratyush Bhatia, Adarsh Rajesh · PES University

**Before recording:** in the VS Code terminal run `cd code; python serve_ui.py`, open http://localhost:8000 in a browser at 100% zoom, full screen (F11). Set the Speed slider to about 0.65 s/word. Keep Safe mode off. Nothing needs network, keys or a GPU.

| Time | Clicks / on screen | Narration |
|---|---|---|
| 0:00 to 0:08 | Title card | "We're Team VISION-X from PES University. This is our shopping agent for AgentX Challenge 1." |
| 0:08 to 0:25 | Live agent tab, idle | "Requests arrive one word at a time, and the agent must name the right product before the shopper finishes. An early commit earns up to 0.6, a wrong one costs a full point, every extra search costs 0.02. So the problem is knowing when a guess is safe." |
| 0:25 to 0:50 | Click **Plain · dev-0291**. Point at the filter chips, the Candidates counter, the gate meter; COMMIT banner at word 5 | "Everything here is the real agent, stepped word by word. Grey, Packwise, rucksack fill the filters. When the category arrives it makes its one search, filters the page locally, and one product is left. Expected gain beats penalty plus margin, so it commits at word 5 of 12, with one search." |
| 0:50 to 1:20 | Click **Correction · dev-0191**. Pause on "eight," (red penalty bar, HOLD badge), then "no," (correction cue), then COMMIT on "green"; colour chip flashes | "Now a correction. After 'size eight,' only one shoe is left, but a comma right after the last value is followed by a correction 39 percent of the time on dev. Penalty outweighs gain, so it holds. 'No, change that to green' arrives, the colour chip flips, and it commits on green. Final answer correct." |
| 1:20 to 1:45 | Click **Late change**. Badge shows HOLD on "thousand,", "oh", "and", "make it"; COMMIT on "10" | "A late change in wording dev never uses. 'Low tops' is read as sneakers. One shoe is left at 'thousand,' but the comma, 'oh', 'and', 'make it' each hold the gate. The size changes to ten, and only then does it commit." |
| 1:45 to 2:00 | Click **Hinglish (held-out A) · hoA-0183** | "Held-out Hinglish: 'aasmani' is sky blue, 'do hazaar' is two thousand. It holds at 'oh, and', then commits correctly, still with one search." |
| 2:00 to 2:10 | Toggle **Safe mode** on: the same request reruns with margin 0.15 | "Safe mode raises the margin from 0.02 to 0.15: fewer early commits, almost no wrong ones." Toggle it off. |
| 2:10 to 2:30 | Click **Results** tab. Point at KPIs, then the chart | "On the 300 dev requests we score 47.7 against the baseline's 20, accuracy 1.000, exactly one search per request, 0.33 milliseconds per word. On held-out sets A to C we get 42 to 45; set D, scored only twice, gives 35.2. Unseen words are our main gap." |
| 2:30 to 2:45 | Switch to VS Code terminal (new terminal, `cd code`), run `python run_eval.py`; highlight `SCORE 47.7 (baseline 20.0)` | "Here is the same number from the organisers' own evaluate.py, unchanged." |
| 2:45 to 2:55 | Back to the browser, **How it works** tab | "Parser, one pool search, local filtering, an expected-value commit gate and a final re-read. Pure Python, no GPU. Thank you." |

Narration is about 380 words at roughly 135 words a minute. If over time, cut the Hinglish row.
