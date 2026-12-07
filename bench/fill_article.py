"""Fill the article's result placeholders from the scored runs.

Writes the platform table and the sample size into the article so the
numbers in the prose can never drift from the data.

Usage: python3 bench/fill_article.py [article path]
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
RESULTS = HERE / "results.json"
ARTICLE = ROOT / "MEDIUM_ARTICLE_V11.md"

ORDER = ["chatgpt", "claude", "gemini", "perplexity"]
NAMES = {
    "chatgpt": "ChatGPT Free",
    "claude": "Claude Free",
    "gemini": "Gemini Free",
    "perplexity": "Perplexity Free",
}
TASKS = [
    "extract",
    "json",
    "arithmetic",
    "schedule",
    "debug",
    "summary",
    "research",
    "brief",
    "retention",
    "docqa",
]


def main() -> None:
    article = Path(sys.argv[1]) if len(sys.argv) > 1 else ARTICLE
    data = json.loads(RESULTS.read_text())

    lines = [
        "| Platform | Attempts | Tasks passed | Completion | Repair burden "
        "| Defect rate | Accuracy | Median latency |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    runs = []
    for platform in ORDER:
        rows = data.get(platform) or []
        if not rows:
            continue
        n = len(rows)
        passed = sum(1 for r in rows if r["pass"])
        repair = sum(
            1
            for r in rows
            if r["content"] >= 1.0 and not r["pass"] and not r["interrupted"]
        )
        defect = sum(1 for r in rows if r["content"] < 1.0 and not r["interrupted"])
        accuracy = sum(r["content"] for r in rows) / n
        secs = sorted(r["ms"] / 1000 for r in rows if r["ms"])
        median = secs[len(secs) // 2] if secs else 0
        lines.append(
            f"| {NAMES[platform]} | {n} | {passed} | {passed / n:.0%} | "
            f"{repair / n:.0%} | {defect / n:.0%} | {accuracy:.0%} | "
            f"{median:.1f}s |"
        )
        runs.append(len({r["run"] for r in rows}))

    table = "\n".join(lines)
    # The smallest run count across platforms is the honest sample size.
    n_runs = min(runs) if runs else 1

    text = article.read_text()
    text = text.replace("{{RESULTS_TABLE}}", table)
    text = text.replace("{{RUNS}}", str(n_runs))
    article.write_text(text)
    print(table)
    print("\nrun count per platform:", dict(zip(ORDER, runs)))
    print("wrote", article)


if __name__ == "__main__":
    main()
