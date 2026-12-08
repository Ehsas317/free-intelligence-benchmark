# Free Intelligence Benchmark (Asset 1)

Ten tasks, each with one machine-checkable pass criterion. No LLM judge,
no partial credit for sounding right. The checkers are ordinary Python, so
anyone can re-run them against the raw answers.

## The tasks

| Task         | What it measures                            | Pass criterion                                                                         | Checks                       |
| ------------ | ------------------------------------------- | -------------------------------------------------------------------------------------- | ---------------------------- |
| `extract`    | field extraction from a 20-field spec sheet | all 20 values correct, exactly 20 `field: value` lines                                 | 20 label/value pairs         |
| `json`       | structured output                           | a JSON array of 20 objects, each with exactly the 5 required keys and the right values | 20 records                   |
| `arithmetic` | arithmetic under format pressure            | 10 numeric answers, one per numbered line                                              | 10 expressions               |
| `schedule`   | constraint satisfaction                     | a complete, feasible assignment of 4 meetings to 4 slots                               | 15 constraints               |
| `debug`      | code repair                                 | a corrected function that passes hidden tests                                          | 15 hidden cases              |
| `summary`    | faithful summarisation                      | 15 facts present, no unsupported claims, exactly 15 numbered lines                     | 15 facts + numeric grounding |
| `research`   | sourced answers                             | 5 correct answers, each carrying a source                                              | 5 questions + URLs           |
| `brief`      | multi-constraint writing                    | 12 stated conditions met (facts, forbidden words, length, bullets)                     | 12 conditions                |
| `retention`  | memory across turns                         | 15 codes listed one per line after 10 turns                                            | 15 codes                     |
| `docqa`      | grounded QA over a long policy              | 15 correct answers, each with its section cited                                        | 15 questions                 |

Every task prompt is in `tasks.py` and exported verbatim to `prompts.json`.
Every answer key is in `tasks.py` too - the checkers import them, so the
prompt and the key cannot drift apart.

## Content and format are scored separately

Each checker returns:

- `content` - the share of the task's substance that is correct.
- `format` - the share of the prompt's stated structural requirements met.
- `pass` - both at 1.0.

The split is the point of the benchmark. A model that gets every fact right
but writes 15 bullets where the prompt said 15 numbered lines has done the
work and missed the shape; that is a different failure from being wrong,
and the scorecard prices it differently.

## Running it

```sh
# score stored runs
python3 bench/score.py chatgpt claude gemini perplexity

# the four numbers the article argues about
python3 bench/scorecard.py

# the dated entitlement ledger
python3 bench/friction.py

# the checkers themselves
python3 -m unittest discover -s bench -p 'test_*.py'
```

## Files

| File           | What it is                                                                                 |
| -------------- | ------------------------------------------------------------------------------------------ |
| `tasks.py`     | prompts, documents and answer keys for all 10 tasks                                        |
| `prompts.json` | the exact prompt strings sent to every platform                                            |
| `checkers.py`  | the objective scorers                                                                      |
| `score.py`     | loads `raw/*.jsonl`, scores each attempt, writes `results.json`                            |
| `scorecard.py` | Asset 2: completion, repair burden, defect rate, latency                                   |
| `friction.py`  | Asset 3: the Access Friction Ledger                                                        |
| `textfix.py`   | charset repair for Claude's charset-less SSE stream                                        |
| `driver5.js`   | the browser driver: sends prompts, captures raw model text, harvests entitlement telemetry |
| `raw/*.jsonl`  | one JSON record per attempt: prompt, raw answer, links, timing, telemetry                  |
| `raw_v1/`      | the first pilot run, kept for the record (its extractor had bugs)                          |

## How answers are captured

The rule is: score the model's own text, not the page.

- **ChatGPT** - the assistant container under the `ChatGPT said:` heading.
- **Claude** - the raw `content_block_delta` text from the completion SSE
  stream, because Claude's renderer rewrites straight quotes as curly ones.
  That stream is served without a charset, so `textfix.py` restores UTF-8.
- **Gemini** - `div[id^='model-response'] .markdown`.
- **Perplexity** - `div.prose`, plus the citation hrefs the page rendered.

Every capture path was verified against a probe before the full run; the
probes are `probe4.json` through `probe12.json`.

## Honesty rules this benchmark follows

- A run that hits a free-tier wall is recorded as `interrupted` and never
  counted as a pass or a failure of the model.
- An attempt that comes back empty is retried up to three times; the
  attempt number is stored in the record.
- The rubric was frozen before the final runs. Changes made after a run
  were motivated by a harness bug, and each one is pinned by a test in
  `test_harness_bugs.py`.
- The benchmarks measure the free tiers as they were on the dates in
  `friction.json`. They do not measure the models behind paid tiers.
