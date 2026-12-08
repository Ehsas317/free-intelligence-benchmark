# Free Intelligence Benchmark

Ten tasks, four free-tier AI assistants, one machine-checkable pass criterion per
task, and an attempt-level ledger. No LLM judge. No partial credit for sounding
right. The checkers are ordinary Python, so anyone can re-run them against the
raw captured answers in `bench/raw/`.

This repository backs the Medium article
**"Who Has Figured Out How to Sell Intelligence?"**.

## What is measured

| Task         | What it measures                            | Pass criterion                                                                         | Checks                       |
| ------------ | ------------------------------------------- | -------------------------------------------------------------------------------------- | ---------------------------- |
| `extract`    | field extraction from a 20-field spec sheet | all 20 values correct, exactly 20 `field: value` lines                                 | 20 label/value pairs         |
| `json`       | structured output                           | a JSON array of 20 objects, each with exactly the 5 required keys and the right values | 20 records                   |
| `arithmetic` | arithmetic under format pressure            | 10 numeric answers, one per numbered line                                              | 10 expressions               |
| `schedule`   | constraint satisfaction                     | a complete, feasible assignment of 4 meetings to 4 slots                               | 15 constraints               |
| `debug`      | code repair                                 | a corrected function that passes hidden tests                                          | 15 hidden cases              |
| `summary`    | faithful summarisation                      | 15 facts present, no unsupported claims, exactly 15 numbered lines                     | 15 facts + numeric grounding |
| `research`   | sourced answers                             | exactly 5 numbered answers, each correct and carrying a source                         | 5 questions + URLs           |
| `brief`      | multi-constraint writing                    | 12 stated conditions met (facts, forbidden words, length, bullets)                     | 12 conditions                |
| `retention`  | memory across turns                         | 15 codes listed one per line after 10 turns                                            | 15 codes                     |
| `docqa`      | grounded QA over a long policy              | exactly 15 lines, each answer correct with its section cited                           | 15 questions                 |

Every task prompt is in `bench/tasks.py` and exported verbatim to
`bench/prompts.json`. Every answer key is in `bench/tasks.py` too — the checkers
import them, so the prompt and the key cannot drift apart.

## Content and format are scored separately

Each checker returns:

- `content` — the share of the task's substance that is correct.
- `format` — the share of the prompt's stated structural requirements met.
- `pass` — both at 1.0.

The split is the point of the benchmark. A model that gets every fact right but
writes 15 bullets where the prompt said 15 numbered lines has done the work and
missed the shape; that is a different failure from being wrong, and the
scorecard prices it differently.

## Metric definitions

Let `N` be the number of **cells reached** in the evaluation set, `P` the number
that passed, and `H` the number removed as harness artifacts (an interrupted
capture, a fragment capture, a prompt that never reached the platform).
`N - H` is the number of **counted** attempts, and every rate below is
computed over counted attempts.

A _cell_ is one task in one run. It is not one prompt: the multi-turn tasks
send one prompt per turn, and a cell may need up to three capture rounds.
`bench/reconcile.py` keeps those quantities apart — planned task-runs, cells
reached, capture rounds, prompts sent, counted, artifacts — because collapsing
them is what made an earlier version of the article's accounting
unreconcilable.

- **Accuracy** = the mean, over counted attempts, of the share of the task's
  substance that was correct. One attempt on one task is the unit. It is _not_
  a fact-level rate and _not_ a percentage of attempts: it is the mean of the
  per-attempt content score. ChatGPT's 98.9% means 54 of its 60 counted
  attempts scored a perfect 1.00 on content and six scored fractions of one.
- **Completion rate** = `P / (N - H)`. Of the attempts that produced a usable
  answer, the share that passed as-is: content = 1.0 _and_ format = 1.0.
- **Countable share** = `(N - H) / N`. The share of all cells reached that
  produced a usable answer at all. Harness artifacts are excluded from every
  other denominator; an attempt that hit a quota wall is never scored as a
  model failure.
- **Defect rate** = the share of counted attempts whose content score was
  below 1.0 — the substance was wrong.
- **Repair burden** = the share of counted attempts whose content score was
  1.0 while the format score was below 1.0 — the substance was right and the
  output shape was wrong.
- **Latency** = wall-clock seconds from prompt submission to the final answer
  character in the captured stream.

`pass` requires content = 1.0 **and** format = 1.0. A task with every fact
correct but the wrong number of lines is not a pass.

## Scoring details that matter

The checkers were hardened after the first scoring pass, and every change is
pinned by a regression test:

- **Negation-aware fact matching.** `_fact_stated` splits the answer into
  clauses and rejects a clause whose polarity is inverted relative to the
  source memo. "The system does NOT support closed-loop recirculation" does
  not satisfy a fact that says it does.
- **Numeric grounding instead of trap strings.** Every numeral in a summary
  answer must appear in the source memo. This replaces three hand-written trap
  strings, which were not a general detector of unsupported claims.
- **Exact line counts.** Summary requires exactly 15 numbered lines, arithmetic
  exactly 10 `n: value` lines, schedule exactly 4 `TASK: SLOT` lines, docqa
  exactly 15 lines. `min(1.0, numbered / len(facts))` is not enforced; extra
  lines fail.
- **Format-only reading of schedule and arithmetic.** The schedule checker
  reads the assignment only from `TASK: SLOT` lines. The arithmetic checker
  requires exactly 10 `n: value` lines, so an answer that wraps its result in
  Python code fails format even when the arithmetic is right.

## What the checkers do not check

Stated plainly, because the instrument's limits are part of the result:

- The checkers verify that a required item is **present and not inverted**, that
  a required shape is **met exactly**, and that the `debug` function **passes
  15 hidden tests**.
- They do **not** verify that a model's reasoning is sound.
- They do **not** dereference the URLs cited in the `research` task. The
  research checker grades the answer text against a fixed answer key and
  requires a source to be attached; it does not fetch it.
- They do **not** score the models behind paid tiers, and they say nothing
  about serving cost, cost per successful task, or profitability.

This is a benchmark of task execution and output compliance, not a benchmark
of intelligence.

## Results and attempt reconciliation

| Platform   | Cells reached | Counted | Countable | Completion | Repair burden | Defect rate | Accuracy | Median latency |
| ---------- | ------------: | ------: | --------: | ---------: | ------------: | ----------: | -------: | -------------: |
| ChatGPT    |            60 |      60 |    100.0% |      78.3% |         11.7% |       10.0% |    98.9% |          9.92s |
| Claude     |            59 |      56 |     94.9% |      96.4% |          0.0% |        3.6% |    99.6% |          8.75s |
| Gemini     |            50 |      50 |    100.0% |      62.0% |         38.0% |        0.0% |   100.0% |         17.49s |
| Perplexity |            43 |      27 |     62.8% |      74.1% |         18.5% |        7.4% |    99.5% |          6.88s |

Every attempt is accounted for. `bench/reconcile.py` generates the full
reconciliation from the raw captures (`bench/ASSET_RECONCILIATION.md`):

| Platform   | Task-runs planned | Cells reached | Capture rounds | Prompts sent | Counted | Artifacts |
| ---------- | ----------------: | ------------: | -------------: | -----------: | ------: | --------: |
| ChatGPT    |                60 |            60 |             60 |          114 |      60 |         0 |
| Claude     |                60 |            59 |             65 |          104 |      56 |         3 |
| Gemini     |                50 |            50 |             50 |           95 |      50 |         0 |
| Perplexity |                50 |            43 |             75 |           47 |      27 |        16 |
| **Total**  |           **220** |       **212** |        **250** |      **360** | **193** |    **19** |

Eight planned task-runs were never reached (one on Claude, seven on
Perplexity), so they are absent from every denominator. Of the 19 artifacts,
16 are fragment captures the harness could not reassemble after up to three
retries, and 3 are follow-up prompts in a multi-turn task that the composer
never accepted. None is a model failure, and none is scored as one.

One correction worth making explicit, because the earlier version of this
table got it wrong: an exhausted entitlement is not a hard block. Perplexity's
own free-query counter read zero for 18 of its 43 cells, and 27 cells still
produced countable answers, including 11 completed after the counter first hit
zero. The three failed follow-up prompts coincide with an exhausted counter,
but the harness's own error was a refused composer insertion, so causation is
not established.

## Model identifiers

- **ChatGPT** — `gpt-6`, the default model slug, read from the account's own
  model-limits response. The extended-thinking ("reason") feature was blocked
  at zero remaining on 32 of the 60 attempts; it is recorded in the telemetry,
  not treated as a failure.
- **Claude** — `claude-sonnet-5-5`, read from the completion stream's
  `message_start` event.
- **Gemini** — the web app's "Hydrogen High" mode at thinking level High. The
  picker offered four Hydrogen models in that mode and the specific variant
  could not be read, so the mode is reported rather than a guessed version.
- **Perplexity** — **not captured.** The picker listed options including
  "GPT-6.2 Sol" and "GPT-6.2 Astra", but neither the DOM nor the page's own
  storage exposed which model served each answer, so no identifier is
  claimed.

```sh
# score stored runs
python3 bench/score.py chatgpt claude gemini perplexity

# the four numbers the article argues about
python3 bench/scorecard.py

# the dated entitlement ledger
python3 bench/friction.py

# the per-attempt event accounting
python3 bench/ledger.py

# the attempt reconciliation: planned, reached, rounds, prompts, counted
python3 bench/reconcile.py

# render the results table used in the article
python3 bench/table.py

# the checkers themselves
python3 -m unittest discover -s bench -p 'test_*.py'
```

## Files

| File                            | What it is                                                                                     |
| ------------------------------- | ---------------------------------------------------------------------------------------------- |
| `bench/tasks.py`                | prompts, documents and answer keys for all 10 tasks                                            |
| `bench/prompts.json`            | the exact prompt strings sent to every platform                                                |
| `bench/checkers.py`             | the objective scorers                                                                          |
| `bench/score.py`                | loads `raw/*.jsonl`, scores each attempt, writes `results.json`                                |
| `bench/scorecard.py`            | Asset 2: completion, repair burden, defect rate, latency                                       |
| `bench/friction.py`             | Asset 3: the Access Friction Ledger                                                            |
| `bench/ledger.py`               | the per-attempt Attempt Ledger                                                                 |
| `bench/reconcile.py`            | the attempt reconciliation: planned task-runs, cells reached, capture rounds, prompts, counted |
| `bench/table.py`                | renders the article's results table from `scorecard.json` + `ledger.json`                      |
| `bench/textfix.py`              | charset repair for Claude's charset-less SSE stream                                            |
| `bench/driver5.js`              | the browser driver: sends prompts, captures raw model text, harvests entitlement telemetry     |
| `bench/raw/*.jsonl`             | one JSON record per attempt: prompt, raw answer, links, timing, telemetry                      |
| `bench/ASSET_SCORECARD.md`      | generated Useful Work Scorecard                                                                |
| `bench/ASSET_FRICTION.md`       | generated Access Friction Ledger                                                               |
| `bench/ASSET_LEDGER.md`         | generated Attempt Ledger                                                                       |
| `bench/ASSET_RECONCILIATION.md` | generated attempt reconciliation                                                               |

## How answers are captured

The rule is: score the model's own text, not the page.

- **ChatGPT** — the assistant container under the `ChatGPT said:` heading.
- **Claude** — the raw `content_block_delta` text from the completion SSE
  stream, because Claude's renderer rewrites straight quotes as curly ones.
  That stream is served without a charset, so `textfix.py` restores UTF-8.
- **Gemini** — `div[id^='model-response'] .markdown`.
- **Perplexity** — `div.prose`, plus the citation hrefs the page rendered.

Every capture path was verified against a probe before the full run.

## Honesty rules this benchmark follows

- A run that hits a free-tier wall is recorded as `interrupted` and never
  counted as a pass or a failure of the model.
- An attempt that comes back empty is retried up to three times; the attempt
  number is stored in the record.
- The rubric was frozen before the final runs. Changes made after a run were
  motivated by a harness bug, and each one is pinned by a test.
- The benchmark measures the free tiers as they were on the dates in
  `friction.json`. It does not measure the models behind paid tiers, and it
  says nothing about serving cost, cost per success, or profitability.
- Free-tier results are not comparable to paid-tier economics and are never
  used that way.
