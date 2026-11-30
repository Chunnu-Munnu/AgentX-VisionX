# Architecture note: Team VISION-X (TM-0E3AB9FE986), AgentX Challenge 1

```
 word t ─► Incremental parser ─► filters_t (+ soft flags), open_tail, corrections, negations
              (stateless re-read of words[0..t])
                     │ category heard, tail closed
                     ▼
            ONE faceted search  (category only, k=150, completeness flag)   ── counted
                     │ candidate pool (all products of that category, cached per category)
                     ▼
            Local narrowing by HARD filters_t  ──► candidates_t
                     │
                     ▼
            EV commit gate ──► {"commit": id} once, never twice
                     │
 end of request ─► finish(): re-parse full text, resolve, tie-break on leftovers,
                   optional LLM re-read when unsure, then relax the least reliable filters
```

**1. Parser (`agentx/parser.py`, `agentx/lexicon.py`).** On every word the parser re-reads the whole prefix (requests are under 30 words). Re-reading means no undo logic when a later word changes an earlier one ("running" → "running sneakers"; "size eight actually six"). For each field the last mention wins, which also resolves corrections ("black, no wait, white", "make that Urbanyx"). A value right after a negator is excluded ("size 10 not 9", "blue, not black"). Tokens are normalised before matching: hyphens and slashes split ("navy-blue", "forty-five", "x-large"), letters and digits split ("UK9", "W32", "rs4000"), currency and "/-" stripped, possessives dropped. Numbers are read in English ("four and a half thousand", "0.8k", "₹3,999") and Hindi ("saadhe teen hazaar", "pandrah sau", "das number"). Context decides size versus price. Unknown words are matched to the catalogue-derived vocabulary by edit distance ("Paceov", "sneekers") or as abbreviations ("lrg"), never if they are common words ("hold" stays "hold", not "gold"). A value the category does not stock is a misreading: sizes are dropped, colours move to the nearest stocked colour, brands are dropped. Every guess (typo fix, repaired value, "hooded top" → hoodies) is marked **soft**. A generic word ("tops", "pants") never overrides a hard size or brand that its categories do not stock ("low tops UK 9").

**2. Search (`agentx/backends.py`).** One wide search per request: category only, page size 150, with a completeness flag (fewer than k results came back). Later filters narrow that page locally; pages are cached per category, so a category correction costs at most one more search. `AGENTX_MAX_SEARCHES` caps the total. On dev this is 1.00 search per request.

**3. Commit gate (`agent.py`, `agentx/gate.py`).** A product is a commit candidate only when it is the only product left on **hard** evidence (soft values removed), the pool is complete, the tail is closed, no correction or negation is waiting for its value, and the prefix does not end on a hesitation ("hmm", an unknown word), a correction opener ("make", "change") or a joiner that announces more ("oh", "and", "also"). Hard filters are a superset of the truth, so such a candidate can only be wrong if the shopper later corrects something. The gate prices that risk:

  commit if (1 − p) · 0.6 · share − p · 1.0 > margin

`share` is the expected rest of the request (2 words per unstated filter plus 1). `p` comes from a 24-cell table of correction rates fitted on dev (`tune_gate.py`). The cells are keyed by unstated fields, whether a correction was already resolved, whether a word has followed the last value, and the current word's punctuation. Cells are smoothed toward their parents, and no rate goes below 1 %. The key signal: right after the last value with a comma, a correction follows 39 % of the time; one plain word later it is about 1 %. With 5-fold cross-validation on dev the gate scores 46.8 on held-out folds against 47.7 in-sample. `margin` is the risk knob: 0.02 by default, and 0.15 is safe mode.

**4. Final check (`finish`).** The agent re-parses the whole request. One match: that is the answer, even if it differs from the committed one. Several matches: keep the committed product if it is among them, else use leftover evidence (a bare number as a size, an unknown word close to one candidate's colour or brand). When unsure, the optional LLM extractor re-reads the request. Last, the agent relaxes soft values, price, size, brand and colour in turn and ranks by title overlap. A correction whose new value was not understood retracts the old value instead of keeping it.

**External services.** None are needed. The revised starter kit (v2) and the organisers' 22 Nov update removed the requirement to use Rezolve Labs, so every number we report comes from the kit's own local `search.py`, fully offline. Two adapters stay in the code, both off by default and neither used for any result: an external product-search adapter (`RezolveBackend`, written against Rezolve Labs' product search, never run against a live account) and an LLM re-read (`agentx/llm.py`, any OpenAI-compatible or Anthropic endpoint). Both count every call with `tools.record_search()` and fall back to the local path on any error.

**Robustness evidence.** `make_heldout_set.py` builds 300-request sets from catalogue ground truth, with phrasings, typos, Hinglish, number formats and multi-step corrections not in dev. Round 1 → round 2: B 33.5 → 42.4, C 39.0 → 44.6 (both used while tuning), dev and A unchanged. Set D was written before the round-2 changes and scored only before and after: 35.4 → 35.2, so the new vocabulary did not carry over to wording nobody had typed into the tables. See `../outputs/robustness_summary.txt`.

**Cost and latency.** CPU-only: 0.33 to 0.44 ms per word on a laptop (p95 about 1.1 ms), no GPU, no API calls. One search per request on dev (1.06 to 1.19 on the harder held-out sets). A million 15-word requests a day is about 1.5 to 2 CPU-hours, so the search store, not the agent, sets the hosting cost.
