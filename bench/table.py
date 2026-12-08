"""Asset 4: the results table spliced into the article.

Reads bench/scorecard.json and bench/ledger.json, renders the results
table, and replaces the {{RESULTS_TABLE}} placeholder in the article.

Usage: python3 bench/table.py [article.md]
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
ARTICLE = ROOT / "MEDIUM_ARTICLE_V14.md"

LABEL = {
    "chatgpt": "ChatGPT",
    "claude": "Claude",
    "gemini": "Gemini",
    "perplexity": "Perplexity",
}


def render(cards: list[dict], rows: list[dict]) -> str:
    out = []
    out.append(
        "| Platform | Cells reached | Counted | Countable | Completion | Repair burden "
        "| Defect rate | Accuracy | Median latency |"
    )
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in cards:
        if not c.get("attempts"):
            continue
        p = c["platform"]
        attempted = sum(1 for r in rows if r["platform"] == p)
        out.append(
            f"| {LABEL.get(p, p)} | {attempted} | {c['attempts']} | "
            f"{c['attempts'] / attempted:.1%} | "
            f"{c['completion']:.1%} | {c['repairBurden']:.1%} | "
            f"{c['defectRate']:.1%} | {c['accuracy']:.1%} | "
            f"{c['medianSeconds']}s |"
        )
    out.append("")
    out.append(
        "*Cells reached* is one ledger event per task per run - not one per "
        "prompt sent: when a capture failed, the event records the final "
        "attempt and its attempt number. *Counted* is the denominator after "
        "harness artifacts are removed; *Countable* is Counted / Cells "
        "reached. *Completion* is the share of counted attempts that passed "
        "as-is (content = 1.00 and format = 1.00). *Accuracy* is the mean "
        "per-attempt content score over counted attempts, shown to one decimal "
        "so that 99.6% is not rounded into 100%."
    )
    return "\n".join(out)


def main(argv: list[str]) -> None:
    article = Path(argv[0]) if argv else ARTICLE
    if not article.exists():
        print(f"article not found: {article} (pass the path to splice into)")
        return
    cards = json.loads((HERE / "scorecard.json").read_text())
    rows = json.loads((HERE / "ledger.json").read_text())
    table = render(cards, rows)
    text = article.read_text()
    if "{{RESULTS_TABLE}}" not in text:
        print("no {{RESULTS_TABLE}} placeholder found; nothing written")
        return
    article.write_text(text.replace("{{RESULTS_TABLE}}", table))
    print(f"spliced results table into {article}")


if __name__ == "__main__":
    main(sys.argv[1:])
