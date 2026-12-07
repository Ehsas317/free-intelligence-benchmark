"""Asset 3: the Access Friction Ledger.

Each row is one dated entitlement fact read from the platform's own API
response during a benchmark run, plus the interruptions those limits
caused in the benchmark itself. Nothing here is estimated.

Sources harvested live by the driver:
  chatgpt    POST /backend-api/conversation/init -> blocked_features,
            model_limits, limits_progress
  claude     SSE message_limit event -> five_hour / seven_day windows
  perplexity GET /rest/rate-limit/status -> free_queries and mode quotas
  gemini     batchexecute response body -> quota wall message

Usage: python3 bench/friction.py
Writes: bench/friction.json, bench/ASSET_FRICTION.md
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from score import load  # noqa: E402

PLATFORM_ORDER = ["chatgpt", "claude", "gemini", "perplexity"]


def facts_for(platform: str, tel: dict) -> list[dict]:
    """One structured fact per entitlement the platform reported."""
    facts = []
    if platform == "chatgpt":
        for bf in tel.get("blockedFeatures", []) or []:
            facts.append(
                {
                    "kind": "blocked feature",
                    "name": bf.get("name"),
                    "detail": f"limit {bf.get('limit')}",
                    "resets": bf.get("resetsAfter"),
                    "note": bf.get("description"),
                }
            )
        for lp in tel.get("limitsProgress", []) or []:
            facts.append(
                {
                    "kind": "quota remaining",
                    "name": lp.get("feature_name"),
                    "detail": f"{lp.get('remaining')} left",
                    "resets": lp.get("reset_after"),
                }
            )
        for ml in tel.get("modelLimits", []) or []:
            facts.append(
                {
                    "kind": "model window",
                    "name": ml.get("model_slug"),
                    "detail": "default model"
                    if ml.get("using_default_model_slug") == ml.get("model_slug")
                    else f"default {ml.get('using_default_model_slug')}",
                    "resets": ml.get("resets_after"),
                }
            )
    elif platform == "claude":
        windows = tel.get("windows") or {}
        if isinstance(windows, dict):
            windows = [{"window": k, **(v or {})} for k, v in windows.items()]
        for w in windows:
            if not isinstance(w, dict):
                continue
            facts.append(
                {
                    "kind": "usage window",
                    "name": w.get("window"),
                    "detail": f"{w.get('status')}, {w.get('utilization')} used",
                    "resets": w.get("resets_at"),
                }
            )
        res = tel.get("resolved") or {}
        lim = res.get("limit") or {}
        if lim:
            facts.append(
                {
                    "kind": "resolved limit",
                    "name": lim.get("group") or lim.get("kind"),
                    "detail": f"{lim.get('percent')}% used, {lim.get('severity')}",
                    "resets": lim.get("resets_at"),
                    "note": res.get("disabled_reason"),
                }
            )
    elif platform == "perplexity":
        fq = tel.get("freeQueries") or {}
        rem = (fq.get("remaining_detail") or {}).get("remaining")
        if rem is not None:
            facts.append(
                {
                    "kind": "free queries remaining",
                    "name": "free_queries",
                    "detail": str(rem),
                }
            )
        for mode, v in (tel.get("modes") or {}).items():
            if isinstance(v, dict):
                facts.append(
                    {
                        "kind": "mode quota",
                        "name": mode,
                        "detail": f"{v.get('remaining')} left",
                    }
                )
    elif platform == "gemini":
        if tel.get("quotaMessage"):
            facts.append(
                {
                    "kind": "quota wall",
                    "name": "batchexecute",
                    "detail": tel.get("quotaMessage"),
                }
            )
    return facts


def pretty_reset(value) -> str:
    """Epoch seconds or ISO strings, both shown as UTC."""
    if value is None:
        return "-"
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M UTC"
        )
    text = str(value)
    try:
        return (
            datetime.fromisoformat(text.replace("Z", "+00:00"))
            .astimezone(timezone.utc)
            .strftime("%Y-%m-%d %H:%M UTC")
        )
    except ValueError:
        return text


def collect() -> list[dict]:
    ledger = []
    for platform in PLATFORM_ORDER:
        seen = {}
        for rec in load(platform):
            tel = (rec.get("telemetry") or {}).get(platform)
            if tel:
                for fact in facts_for(platform, tel):
                    key = (fact["kind"], fact["name"], fact["detail"])
                    if key not in seen:
                        fact = dict(fact)
                        fact["platform"] = platform
                        fact["observedAt"] = tel.get("capturedAt")
                        fact["resetsReadable"] = pretty_reset(fact.get("resets"))
                        seen[key] = fact
                        ledger.append(fact)
            if rec.get("interrupted"):
                ledger.append(
                    {
                        "platform": platform,
                        "observedAt": rec.get("completedAt"),
                        "kind": "benchmark interruption",
                        "name": rec.get("task"),
                        "detail": rec.get("interrupted"),
                        "resetsReadable": "-",
                    }
                )
    return ledger


def markdown(ledger: list[dict]) -> str:
    out = ["# Access Friction Ledger\n"]
    out.append(
        "Every row is read from the platform's own API response during a "
        "benchmark run, or is an interruption the run itself hit. Times are "
        "UTC. Nothing here is estimated.\n"
    )
    by_platform = {}
    for row in ledger:
        by_platform.setdefault(row["platform"], []).append(row)
    for platform, rows in by_platform.items():
        out.append(f"\n## {platform}\n")
        out.append("| Observed (UTC) | Kind | Entitlement | Detail | Resets |")
        out.append("|---|---|---|---|---|")
        for r in rows:
            out.append(
                f"| {r.get('observedAt')} | {r.get('kind')} | {r.get('name')} | "
                f"{r.get('detail')} | {r.get('resetsReadable')} |"
            )
    return "\n".join(out) + "\n"


def main() -> None:
    ledger = collect()
    (HERE / "friction.json").write_text(json.dumps(ledger, indent=2))
    (HERE / "ASSET_FRICTION.md").write_text(markdown(ledger))
    print(f"wrote bench/friction.json and bench/ASSET_FRICTION.md ({len(ledger)} rows)")


if __name__ == "__main__":
    main()
