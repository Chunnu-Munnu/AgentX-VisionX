# Demo video script (2:55): AgentX Challenge 1

Export as `AgentX_TM-0E3AB9FE986_Demo.mp4`, 1080p, **3:00 or shorter**.

**Title card (0:00 to 0:08), on screen:**
> AgentX: The Agentic Commerce Challenge · Challenge 1: Anticipatory Commerce
> Team VISION-X · Team ID TM-0E3AB9FE986 · Competition ID AX-EC94DB2E54C5
> Amogh Sharma (Team Leader), Ananya, Pratyush Bhatia, Adarsh Rajesh · PES University

Record a terminal at font size 18 or more, at least 120 columns wide (`cls` first). Run every command from `code/`. Nothing needs network, keys or a GPU. Narration is about 390 words, roughly 135 words a minute, which leaves a few seconds of slack.

| Time | On screen | Narration |
|---|---|---|
| 0:00 to 0:08 | Title card | "We're Team VISION-X from PES University. This is our shopping agent for AgentX Challenge 1." |
| 0:08 to 0:28 | The PS line *"black running shoes, size nine, under two thousand…"*, then the scoring formula from the kit README | "Requests arrive one word at a time, and the agent has to find the right product before the shopper finishes. Committing early earns up to 0.6 points per request. A wrong commit costs a full point, and each extra search costs 0.02. So the whole problem is knowing when a guess is safe." |
| 0:28 to 0:55 | `python demo.py --id dev-0291`: the table scrolls, COMMIT at word 5 of 12 | "A plain request. Each row is one word, and the parser re-reads the whole prefix every time. 'Grey', 'Packwise' and 'rucksack' each fill a filter. When the category arrives the agent makes its one search, filters the page locally, and is left with exactly one product. It commits at word 5 of 12, with one search." |
| 0:55 to 1:25 | `python demo.py --id dev-0191`: one candidate at "eight," but no commit; COMMIT on "green" | "Corrections. After 'size eight,' only one shoe is left, but the word ends in a comma right after the last filter. On dev a correction follows that 39 percent of the time, so committing has negative expected value and the agent waits. 'No, change that to green' arrives, the last mention wins, and it commits on green." |
| 1:25 to 1:50 | `python demo.py "need jet black low tops UK 9 from Pacevo under six thousand, oh and make it size 10"` | "A late constraint in wording dev never uses. 'Low tops' is read as sneakers. One shoe is left at 'thousand,' but the comma, then 'oh', then 'and make it' all hold the commit. The size change arrives and it commits on ten." |
| 1:50 to 2:15 | `python run_eval.py`: highlight SCORE 47.7 vs 20.0, accuracy 1.000, earliness 15.1 % of a possible 16.3 %, searches 1.00 | "On the 300 public dev requests, scored by the official evaluate.py, we get 47.7 against the baseline's 20. The ceiling there is about 49.8. Accuracy is 100 percent, there is one search per request, and the four wrong commits are corrections at the very end of a request." |
| 2:15 to 2:40 | `outputs/robustness_summary.txt` (the R0 / R1 / R2 table, D row highlighted) | "Dev is not the test, so we generate held-out sets from the catalogue with new phrasings, typos, Hinglish and number formats. Sets we tuned on reach 42 to 45. Set D we wrote before our last changes and scored only twice: 35.2, flat. Unseen words are our main gap, and a semantic fallback is next." |
| 2:40 to 2:55 | `$env:AGENTX_MARGIN="0.15"; python run_eval.py --out $env:TEMP\safe`, show wrong commits 1 and SCORE 42.9; then the architecture note PDF | "One margin knob sets the risk: at 0.15 it makes one wrong commit on dev and none on three of four held-out sets. It's plain Python, about a third of a millisecond per word, with no GPU and no API cost. Thanks for watching." |

**Recording tips**
- If a take runs long, cut the low-tops segment (1:25 to 1:50) first.
- After the safe-mode run, close the terminal or run `Remove-Item Env:AGENTX_MARGIN` so later runs use the default.
- Keep the final cut at 3:00 or under. Upload it to the Drive folder as `AgentX_TM-0E3AB9FE986_Demo.mp4`.
