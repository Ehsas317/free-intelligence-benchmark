"""Score stored benchmark attempts and emit the results table.

Input:  bench/raw/*.jsonl  (one record per attempt, written by driver.js)
Output: bench/results.json, bench/RESULTS.md

Usage: python3 bench/score.py [platform ...]
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from checkers import score  # noqa: E402
from textfix import repair_sse_text  # noqa: E402

RAW = HERE / "raw"

# UI text that follows the answer on each platform. Stripped before scoring.
TRAILERS = {
    "chatgpt": [
        "You're using the free version of ChatGPT",
        "ChatGPT can make mistakes",
        "Latest response",
        "Claim offer",
    ],
    "claude": [
        "Claude is AI and can make mistakes",
        "Claude responded:",
        "Use the up and down arrow keys",
        "Create a doc",
    ],
    "gemini": [
        "Gemini is AI and can make mistakes",
        "Conversation with Gemini",
    ],
    "perplexity": [
        "Check system status",
        "Run another probe",
        "Verify connection",
        "View diagnostics",
        "Ask a follow-up",
    ],
}

LEADERS = {
    "chatgpt": ["ChatGPT said:"],
    "claude": ["Claude responded:"],
    "gemini": ["Gemini said"],
    "perplexity": [],
}

NOISE = {
    "chatgpt": ["You said:"],
    "claude": ["You said:"],
    "gemini": ["You said"],
    "perplexity": [],
}


def extract_answer(platform: str, raw: str) -> str:
    """Take the assistant's answer out of the page text."""
    if not raw:
        return ""
    text = raw
    # Cut everything before the last assistant marker.
    for marker in LEADERS[platform]:
        idx = text.rfind(marker)
        if idx >= 0:
            text = text[idx + len(marker) :]
    # Cut trailing UI.
    cut = len(text)
    for marker in TRAILERS[platform]:
        idx = text.find(marker)
        if idx >= 0:
            cut = min(cut, idx)
    text = text[:cut]
    # Drop the echoed prompt when it survived the split.
    for marker in NOISE[platform]:
        idx = text.find(marker)
        if idx >= 0:
            after = text[idx + len(marker) :]
            if len(after.strip()) < len(text.strip()):
                text = after
    return text.strip()


def load(platform: str) -> list[dict]:
    path = RAW / f"{platform}.jsonl"
    if not path.exists():
        return []
    recs = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            recs.append(json.loads(line))
    return recs


def dedupe(recs: list[dict]) -> list[dict]:
    """One row per (task, run): the last capture that is not an artifact.

    A retry after a failed capture supersedes the failed one. Where both
    captures are good, the later one wins, so the ledger never shows two
    results for the same run of the same task.
    """
    best: dict[tuple, dict] = {}
    order: list[tuple] = []
    for rec in recs:
        key = (rec["task"], rec["run"])
        if key not in best:
            order.append(key)
            best[key] = rec
            continue
        prev = best[key]
        prev_bad = _fragment_capture(prev) or bool(prev.get("interrupted"))
        cur_bad = _fragment_capture(rec) or bool(rec.get("interrupted"))
        if prev_bad and not cur_bad:
            best[key] = rec
        elif prev_bad == cur_bad:
            best[key] = rec
    return [best[k] for k in order]


HARNESS_ARTIFACTS = ("fragment capture",)


def _fragment_capture(rec: dict) -> bool:
    """Did the capture grab a fragment instead of the answer?

    A multi-turn task where the final turn came back far shorter than
    the model's own earlier turns is a DOM read that caught part of the
    answer, not a short answer. The check is on the turn log, so it
    applies to records captured before the driver learned to detect it.
    """
    turns = rec.get("turnLog") or []
    if len(turns) < 2:
        return False
    earlier = [t.get("answerLength") or 0 for t in turns[:-1]]
    last = turns[-1].get("answerLength") or 0
    prev_max = max(earlier) if earlier else 0
    return prev_max > 40 and last < prev_max * 0.2


def score_record(rec: dict) -> dict:
    """Score one stored attempt.

    Uses the answer the driver captured. For platforms whose frontend
    rewrites the model's text (Claude renders smart quotes), the driver
    stores the raw model text, so the checker sees what the model wrote.

    Every attempt is classified, because the reader has to be able to
    reconcile the ledger:

      complete         -- the model answered; the attempt is scored
      interrupted      -- the platform stopped the run (quota, streaming
                          timeout, a prompt that never landed); the
                          attempt happened but produced no usable answer
      harness artifact -- the capture failed (a DOM fragment, a broken
                          decode); the attempt is excluded from the
                          denominator and reported separately
    """
    platform = rec["platform"]
    answer = rec.get("answer")
    if answer is None:
        answer = extract_answer(platform, rec.get("rawTail", ""))
    # Claude's answers come from the raw SSE stream, which arrives without a
    # charset and is decoded as windows-1252. Restore UTF-8 before scoring.
    if platform == "claude":
        answer = repair_sse_text(answer)
    scored = score(rec["task"], answer, links=rec.get("links"))
    total_ms = sum(t.get("ms", 0) for t in rec.get("turnLog", []))
    notes = list(scored["notes"])
    interrupted = rec.get("interrupted")
    artifact = bool(interrupted) and any(
        a in str(interrupted) for a in HARNESS_ARTIFACTS
    )
    if _fragment_capture(rec):
        artifact = True
        notes.append("capture returned a fragment of the answer")
    if interrupted:
        notes.append("interrupted: " + str(interrupted))
    if artifact:
        status = "harness artifact"
    elif interrupted:
        status = "interrupted"
    else:
        status = "complete"
    return {
        "task": rec["task"],
        "run": rec["run"],
        "attempt": rec.get("attempt", 1),
        "status": status,
        "pass": bool(scored["pass"]) and not interrupted and not artifact,
        "score": scored["score"],
        "content": scored.get("content", scored["score"]),
        "format": scored.get("format", 1.0),
        "notes": notes,
        "ms": total_ms,
        "interrupted": interrupted,
        "answer": answer,
        "answerLength": len(answer),
        "links": rec.get("links", []),
    }


def main(platforms: list[str]) -> None:
    results = {}
    for platform in platforms:
        recs = dedupe(load(platform))
        rows = [score_record(rec) for rec in recs]
        results[platform] = rows
        passed = sum(1 for r in rows if r["pass"])
        artifacts = sum(1 for r in rows if r["status"] == "harness artifact")
        print(
            f"{platform}: {passed}/{len(rows)} passed"
            + (f" ({artifacts} harness artifact)" if artifacts else "")
        )

    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    print("wrote bench/results.json")


if __name__ == "__main__":
    plats = sys.argv[1:] or ["chatgpt", "claude", "gemini", "perplexity"]
    main(plats)
