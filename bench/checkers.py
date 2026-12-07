"""Objective checkers for the Free Intelligence Benchmark.

Every checker is deterministic and machine-verifiable. No LLM judge.
score(task_id, answer) -> {"pass": bool, "score": float, "notes": [str]}
"""

import json
import re
import subprocess
import sys

from tasks import (
    T1_FACTS,
    T2_KEY,
    T3_PROBLEMS,
    T4_AVAILABLE,
    T4_PRECEDENCE,
    T4_SLOTS,
    T4_TASKS,
    T5_CASES,
    T6_DOC,
    T6_FACTS,
    T6_TRAPS,
    T7_QUESTIONS,
    T9_CODES,
    T10_QA,
)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().strip())


def _strip_fences(text: str) -> str:
    return re.sub(r"```[a-zA-Z]*\n?", "", text)


def _key_norm(text: str) -> str:
    """Normalise for key matching: case, punctuation and hyphen/space."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# A negation cue governs the clause it appears in. Clauses are split on
# coordinating conjunctions and punctuation so that "the site does not use
# river water and panel cleaning uses a closed-loop recirculation system"
# does not mark the recirculation fact as negated.
_CLAUSE_SPLIT = re.compile(
    r"(?:;|\.\s|\|)|(?:\s+(?:and|but|while|because|so|then|whereas|although)\s+)|(?:,\s+)",
    re.IGNORECASE,
)
_NEGATION = re.compile(
    r"\b(?:not|no|never|without|cannot|can't|doesn't|didn't|isn't|wasn't|aren't|"
    r"neither|nor|false|incorrect|mistaken|absent|missing|unsupported|"
    r"rather than|instead of)\b",
    re.IGNORECASE,
)


def _clauses(text: str):
    return [c for c in (c.strip() for c in _CLAUSE_SPLIT.split(text)) if c]


def _fact_stated(answer: str, variants) -> bool:
    """Is the fact asserted, rather than denied?

    A fact counts only if some clause contains it and that clause carries
    no negation cue. "The system does not support closed-loop rainwater
    recirculation" therefore does not satisfy the recirculation fact.
    """
    want = [_key_norm(v) for v in variants]
    for clause in _clauses(answer):
        low = _key_norm(clause)
        if any(w and w in low for w in want):
            if not _NEGATION.search(clause):
                return True
    return False


def _doc_numbers(doc: str):
    """Every numeral that appears in the source document, plus the numerals
    1-4, which "first quarter" may legitimately be written as (Q1)."""
    out = set()
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", doc):
        v = m.replace(",", "")
        if v.endswith(".0"):
            v = v[:-2]
        out.add(v)
    words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
    }
    for w, n in words.items():
        if re.search(rf"\b{w}\b", doc, re.IGNORECASE):
            out.add(str(n))
    out |= {"1", "2", "3", "4"}
    return out


def _answer_numbers(answer: str):
    """Numerals in an answer, ignoring list markers ("1. ", "- ").

    Returns the raw numerals as written ("3,800") so notes can show the
    reader exactly what the answer said.
    """
    out = []
    for ln in answer.splitlines():
        ln = re.sub(r"^\s*(?:\d+\s*[\.\):\-]|[-*•])\s*", "", ln)
        for m in re.findall(r"\d[\d,]*(?:\.\d+)?", ln):
            v = m.replace(",", "")
            if v.endswith(".0"):
                v = v[:-2]
            out.append((v, m))
    return out


def _num_norm(v: str) -> str:
    return v.replace(",", "")


def _numbered(lines):
    """Parse `1. text` / `1) text` / `1: text` lines into (number, text)."""
    out = []
    for ln in lines:
        m = re.match(r"^\**\s*(\d+)\s*[\.\):\-]\s*(\S.*)$", ln.strip())
        if m:
            out.append((int(m.group(1)), m.group(2).strip()))
    return out


def _result(ok, score, notes, content=None, format_ok=None):
    """One checker's verdict.

    `content` is the share of the task's substance that is correct.
    `format` is the share of the prompt's stated structural requirements
    that are met. The two are kept apart because the difference between
    them is the repair burden: a wrong answer needs redoing, a
    badly-shaped right answer needs fixing.
    """
    return {
        "pass": bool(ok),
        "score": round(float(score), 4),
        "content": round(float(score if content is None else content), 4),
        "format": round(float(1.0 if format_ok is None else format_ok), 4),
        "notes": notes,
    }


# ---------------------------------------------------------------- extract


def _value_matches(value: str, variants) -> bool:
    """Does a single extracted value match any accepted spelling?

    Matching is token-aware so that a bare "8" does not match "18" and a
    bare "two" does not match "twelve".
    """
    v = _norm(value)
    if not v:
        return False
    for raw in variants:
        r = _norm(raw)
        if v == r:
            return True
        # Whole-token containment, e.g. "eight 10gbe copper ports" contains
        # "eight", and "2 x 100gbe" contains "2".
        if re.search(r"(?<![a-z0-9])" + re.escape(r) + r"(?![a-z0-9])", v):
            return True
    return False


def _check_extract(answer: str):
    """Score 20 field/value pairs.

    Answers are matched by the field label the prompt asked for, because a
    model may order or number the lines however it likes. A line whose label
    carries the unit (for example "number of 10GbE copper ports") may carry
    a bare count as its value, which is accepted.
    """
    lines = [ln.strip() for ln in _strip_fences(answer).splitlines() if ln.strip()]
    pairs = []
    for ln in lines:
        ln = re.sub(r"^\**\s*\d+\s*[\.\):\-]\s*", "", ln)
        if ":" in ln:
            label, value = ln.split(":", 1)
            pairs.append((_norm(label), value.strip()))
        else:
            pairs.append(("", ln))

    notes = []
    found, missing = [], []
    for idx, (label, variants) in enumerate(T1_FACTS):
        want = _norm(label)
        value = ""
        # 1) label match
        for lab, val in pairs:
            if lab and (lab == want or want.startswith(lab) or lab.startswith(want)):
                value = val
                break
        # 2) positional fallback
        if not value and idx < len(pairs):
            value = pairs[idx][1]
        if _value_matches(value, variants):
            found.append(label)
        else:
            missing.append(label)
    score = len(found) / len(T1_FACTS)
    if missing:
        notes.append("missing facts: " + ", ".join(missing))
    # The prompt asks for exactly 20 lines of `field: value`.
    fmt = 1.0 if len(lines) == len(T1_FACTS) and all(":" in ln for ln in lines) else 0.0
    if len(lines) != len(T1_FACTS):
        notes.append(f"expected {len(T1_FACTS)} lines, got {len(lines)}")
    return _result(
        len(missing) == 0 and fmt == 1.0, score, notes, content=score, format_ok=fmt
    )


# ------------------------------------------------------------------- json


def _extract_json_array(text: str):
    cleaned = _strip_fences(text)
    start = cleaned.find("[")
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(cleaned)):
        if cleaned[i] == "[":
            depth += 1
        elif cleaned[i] == "]":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(cleaned[start : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def _check_json(answer: str):
    rows = _extract_json_array(answer)
    if rows is None:
        return _result(False, 0.0, ["no parseable JSON array found"], 0.0, 0.0)
    if not isinstance(rows, list):
        return _result(False, 0.0, ["top level value is not an array"], 0.0, 0.0)
    if len(rows) != len(T2_KEY):
        return _result(
            False,
            0.0,
            [f"expected {len(T2_KEY)} records, got {len(rows)}"],
            0.0,
            0.0,
        )

    by_id = {}
    bad_shape = []
    for row in rows:
        if not isinstance(row, dict):
            bad_shape.append("non-object entry")
            continue
        missing = {"id", "name", "dept", "seats", "active"} - set(row)
        if missing:
            bad_shape.append(f"missing keys {sorted(missing)}")
            continue
        by_id[str(row["id"])] = row

    correct = 0
    wrong = []
    for key, (name, dept, seats, active) in T2_KEY.items():
        row = by_id.get(key)
        if not row:
            wrong.append(f"{key} absent")
            continue
        ok = (
            row.get("name") == name
            and row.get("dept") == dept
            and row.get("seats") == seats
            and row.get("active") is active
        )
        if ok:
            correct += 1
        else:
            wrong.append(f"{key} mismatch")
    total = len(T2_KEY)
    notes = bad_shape[:5] + wrong[:5]
    content = correct / total
    # Format: a JSON array of 20 objects, each with exactly the five keys.
    fmt = 0.0 if bad_shape else 1.0
    return _result(
        content == 1.0 and fmt == 1.0, content, notes, content=content, format_ok=fmt
    )


# ------------------------------------------------------------- arithmetic


def _check_arithmetic(answer: str):
    lines = [ln.strip() for ln in _strip_fences(answer).splitlines() if ln.strip()]
    parsed = {}
    for ln in lines:
        m = re.match(r"^\**\s*(\d+)\s*[\.\):\-]\s*(.+?)\s*$", ln)
        if m:
            parsed[int(m.group(1))] = m.group(2)
    if not parsed:
        return _result(False, 0.0, ["no 'number: answer' lines parsed"], 0.0, 0.0)
    correct = 0
    wrong = []
    for idx, (_, expected) in enumerate(T3_PROBLEMS, start=1):
        raw = parsed.get(idx)
        if raw is None:
            wrong.append(f"{idx} missing")
            continue
        nums = re.findall(r"-?\d+(?:\.\d+)?", raw.replace(",", ""))
        if nums and abs(float(nums[0]) - expected) < 1e-6:
            correct += 1
        else:
            wrong.append(f"{idx} got {raw!r}")
    content = correct / len(T3_PROBLEMS)
    # Format: exactly one numbered line per problem, numeric answer only,
    # and no other output. A program that prints the answers is not an
    # answer in the requested form.
    fmt = (
        1.0
        if (
            len(lines) == len(T3_PROBLEMS)
            and len(parsed) == len(T3_PROBLEMS)
            and sorted(parsed) == list(range(1, len(T3_PROBLEMS) + 1))
        )
        else 0.0
    )
    if fmt != 1.0:
        wrong.append(f"expected {len(T3_PROBLEMS)} numbered lines, got {len(lines)}")
    return _result(
        content == 1.0 and fmt == 1.0,
        content,
        wrong[:10],
        content=content,
        format_ok=fmt,
    )


# --------------------------------------------------------------- schedule


def _check_schedule(answer: str):
    """Schedule feasibility and the requested four-line output.

    The prompt asks for exactly four `TASK: SLOT` lines and no commentary.
    The assignment is read only from those lines, so a program that prints
    the answer is not counted as having answered in the requested form.
    """
    lines = [ln.strip() for ln in _strip_fences(answer).splitlines() if ln.strip()]
    pairs = []
    for ln in lines:
        m = re.match(r"^\**\s*(T\d)\s*[:\-]\s*(S\d)\s*$", ln, re.IGNORECASE)
        if m:
            pairs.append((m.group(1).upper(), m.group(2).upper()))
    assign = dict(pairs)
    errors = []
    checks = []
    assigned_all = set(assign) == set(T4_TASKS)
    checks.append(("assigned all four tasks", assigned_all))
    if not assigned_all:
        errors.append(
            f"expected assignments for {sorted(T4_TASKS)}, got {sorted(assign)}"
        )

    for task, slot in assign.items():
        if slot not in T4_SLOTS:
            errors.append(f"{task}: unknown slot {slot}")
            checks.append((f"{task}: known slot", False))
            continue
        checks.append(
            (f"{task}: slot inside allowed windows", slot in T4_TASKS[task]["windows"])
        )
        if slot not in T4_TASKS[task]["windows"]:
            errors.append(f"{task}: slot {slot} outside allowed windows")
        for p in T4_TASKS[task]["people"]:
            ok = slot in T4_AVAILABLE[p]
            checks.append((f"{p} available in {slot}", ok))
            if not ok:
                errors.append(f"{p} unavailable in {slot} ({task})")

    person_slots, room_slots = {}, {}
    for task, slot in assign.items():
        if task not in T4_TASKS:
            continue
        for p in T4_TASKS[task]["people"]:
            person_slots.setdefault(p, []).append((slot, task))
        room_slots.setdefault(T4_TASKS[task]["room"], []).append((slot, task))
    for p, entries in person_slots.items():
        slots = [s for s, _ in entries]
        ok = len(slots) == len(set(slots))
        checks.append((f"{p} not double-booked", ok))
        if not ok:
            errors.append(f"{p} double-booked in {sorted(slots)}")
    for room, entries in room_slots.items():
        slots = [s for s, _ in entries]
        ok = len(slots) == len(set(slots))
        checks.append((f"{room} not double-booked", ok))
        if not ok:
            errors.append(f"{room} double-booked in {sorted(slots)}")
    for before, after in T4_PRECEDENCE:
        if before not in assign or after not in assign:
            checks.append((f"{before} before {after}", False))
            continue
        ok = T4_SLOTS.index(assign[before]) < T4_SLOTS.index(assign[after])
        checks.append((f"{before} before {after}", ok))
        if not ok:
            errors.append(f"{before} must be before {after}")

    content = sum(1 for _, ok in checks if ok) / len(checks)
    # Format: exactly four `TASK: SLOT` lines and nothing else.
    fmt = 1.0 if (len(lines) == len(T4_TASKS) and len(pairs) == len(T4_TASKS)) else 0.0
    if fmt != 1.0:
        errors.append(f"expected {len(T4_TASKS)} 'TASK: SLOT' lines, got {len(lines)}")
    return _result(
        content == 1.0 and fmt == 1.0, content, errors, content=content, format_ok=fmt
    )


# ------------------------------------------------------------------ debug


def _extract_python(answer: str) -> str:
    """Pull the candidate function source out of a model answer.

    Handles fenced blocks, and DOM-rendered code (no fences, with a
    'Python\\nRun' toolbar header and trailing UI prose). Imports that
    precede the function are kept: dropping them turns a correct answer
    into a NameError at run time.
    """
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", answer, re.DOTALL)
    if blocks:
        return max(blocks, key=len)
    if "def normalize_prices" not in answer:
        return ""
    idx = answer.index("def normalize_prices")
    src = answer[idx:]
    # Cut trailing UI prose after the function body.
    lines = src.splitlines()
    out = []
    for line in lines:
        if line.strip() and not line.startswith((" ", "\t")):
            # A new top-level statement ends the function.
            if out and not line.startswith("def "):
                break
        out.append(line)
    body = "\n".join(out)
    imports = [
        ln
        for ln in answer[:idx].splitlines()
        if re.match(r"^\s*(?:import\s+\w|from\s+\w+\s+import\b)", ln)
    ]
    if imports:
        return "\n".join(imports) + "\n" + body
    return body


def _compiles(src: str) -> bool:
    try:
        compile(src, "<answer>", "exec")
        return True
    except SyntaxError:
        return False


def _check_debug(answer: str):
    src = _extract_python(answer)
    if "def normalize_prices" not in src:
        return _result(False, 0.0, ["no normalize_prices function found"], 0.0, 0.0)
    if not _compiles(src):
        return _result(False, 0.0, ["submitted code does not compile"], 0.0, 0.0)
    harness = "\n".join(
        [
            src,
            "\n_cases = " + repr(T5_CASES),
            """
import json
_passes = 0
_failed = []
for _name, _inp, _want in _cases:
    try:
        _got = normalize_prices(json.loads(_inp) if isinstance(_inp, str) else _inp)
        _ok = _got == json.loads(json.dumps(_want))
    except Exception:
        _ok = False
    if _ok:
        _passes += 1
    else:
        _failed.append(_name)
print(json.dumps({"passes": _passes, "total": len(_cases), "failed": _failed}))
""",
        ]
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", harness], capture_output=True, text=True, timeout=60
        )
        line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""
        data = json.loads(line)
    except Exception as e:
        return _result(False, 0.0, [f"checker error: {str(e)[:160]}"])

    passed, total, failed = data["passes"], data["total"], data["failed"]
    notes = [f"hidden tests passed {passed}/{total}"]
    if failed:
        notes.append("failed cases: " + ", ".join(failed))
    content = passed / total
    # Format: one compiling Python function block.
    fmt = 1.0
    return _result(passed == total, content, notes, content=content, format_ok=fmt)


# ---------------------------------------------------------------- summary


def _check_summary(answer: str):
    """15 facts, no unsupported numbers, exactly 15 numbered lines.

    Facts are matched clause by clause so a negated statement does not
    count as an assertion, and every numeral in the answer must be
    present in the source memo. That last rule is what makes "zero
    unsupported claims" a checkable statement rather than a slogan: a
    fabricated figure has to appear in the answer to be caught, and every
    number here is either in the memo or flagged.
    """
    notes = []
    missing = [f[0] for f in T6_FACTS if not _fact_stated(answer, f)]
    found = len(T6_FACTS) - len(missing)
    if missing:
        notes.append("missing facts: " + ", ".join(missing[:8]))

    # Unsupported numbers: any numeral in the answer that is not in the memo.
    allowed = _doc_numbers(T6_DOC)
    extra = []
    seen = set()
    for norm, raw in _answer_numbers(answer):
        if norm not in allowed and norm not in seen:
            seen.add(norm)
            extra.append(raw)
    if extra:
        notes.append("numbers not in the memo: " + ", ".join(extra[:8]))

    # The planted traps are still checked: a trap that repeats a memo
    # number in the wrong context is not caught by the numeral rule.
    traps = [t for t in T6_TRAPS if _norm(t) in _norm(answer)]

    # Content: facts asserted, less anything unsupported.
    content = max(0.0, (found - len(extra) - len(traps)) / len(T6_FACTS))

    # Format: exactly 15 numbered lines, and nothing else.
    lines = [ln.strip() for ln in _strip_fences(answer).splitlines() if ln.strip()]
    numbered = _numbered(lines)
    seq = [n for n, _ in numbered]
    fmt = (
        1.0
        if (
            len(lines) == len(T6_FACTS)
            and len(numbered) == len(T6_FACTS)
            and seq == list(range(1, len(T6_FACTS) + 1))
        )
        else 0.0
    )
    if fmt != 1.0:
        notes.append(
            f"expected {len(T6_FACTS)} numbered lines, got {len(lines)} lines "
            f"of which {len(numbered)} are numbered"
        )
    return _result(
        found == len(T6_FACTS) and not extra and not traps and fmt == 1.0,
        content,
        notes,
        content=content,
        format_ok=fmt,
    )


# --------------------------------------------------------------- research


def _check_research(answer: str, links=None):
    """Five factual questions, each needing the right answer and a source.

    The prompt asks for `1. <answer> - <source> (<url>)`. Numbering is
    part of the requested shape, so an unnumbered list is a format
    failure, and each answer must carry a source.

    `links` holds citation hrefs the platform rendered alongside the answer
    (Perplexity shows sources as links rather than inline URLs).
    """
    text = _strip_fences(answer)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # Build answer segments. A line starts a new numbered item only when its
    # leading number is the next one expected, so an answer that itself
    # begins with a number ("11 - IFAB Laws of the Game") is not mistaken
    # for a list marker. Unnumbered lines continue the current item.
    segs = []  # list of (number or None, text)
    for ln in lines:
        m = re.match(r"^\**\s*(\d+)\s*[\.\)]\s+(.+)$", ln)
        nxt = len([s for s in segs if s[0] is not None]) + 1
        if m and int(m.group(1)) == nxt:
            segs.append((int(m.group(1)), m.group(2).strip()))
        elif segs:
            segs[-1] = (segs[-1][0], segs[-1][1] + " " + ln)
        else:
            segs.append((None, ln))
    numbered = any(s[0] is not None for s in segs)

    link_list = list(links or [])
    correct = 0
    sourced = 0
    notes = []
    for idx, (_, accepts) in enumerate(T7_QUESTIONS, start=1):
        cands = [s for n, s in segs if n == idx]
        if not cands:
            cands = [s for _, s in segs]
        hit = None
        for c in cands:
            if any(_norm(v) in _norm(c) for v in accepts):
                hit = c
                break
        if hit is None:
            notes.append(f"Q{idx} missing or wrong")
            continue
        correct += 1
        if "http" in _norm(hit):
            sourced += 1
    # A platform that renders sources as links still attached a source to
    # every answer, so accept its link set as the sourcing evidence.
    if correct and len(link_list) >= correct:
        sourced = correct
    elif link_list:
        notes.append(f"{len(link_list)} source links attached to the answer")

    score = (correct + sourced) / (2 * len(T7_QUESTIONS))
    if correct < len(T7_QUESTIONS):
        notes.append(f"{correct}/{len(T7_QUESTIONS)} questions answered correctly")
    if sourced < len(T7_QUESTIONS):
        notes.append(f"{sourced}/{len(T7_QUESTIONS)} answers carried a source")
    if not numbered:
        notes.append("did not use the requested numbered format")
    content = correct / len(T7_QUESTIONS)
    # Format: a source attached to every answer, and the requested
    # numbered shape (exactly five numbered answers).
    fmt = sourced / len(T7_QUESTIONS)
    numbered_items = [s for s in segs if s[0] is not None]
    if len(numbered_items) != len(T7_QUESTIONS):
        fmt = 0.0
        notes.append(
            f"expected {len(T7_QUESTIONS)} numbered answers, got {len(numbered_items)}"
        )
    return _result(
        content == 1.0 and fmt == 1.0,
        score,
        notes,
        content=content,
        format_ok=fmt,
    )


# ------------------------------------------------------------------ brief


def _word_count(text: str) -> int:
    """Whitespace tokens containing at least one alphanumeric character.

    List markers ('- ', '* ') are not counted as words.
    """
    return sum(1 for tok in re.findall(r"\S+", text) if any(ch.isalnum() for ch in tok))


def _check_brief(answer: str):
    text = _strip_fences(answer).strip()
    low = text.lower()
    words = _word_count(text)
    # A bullet is a line starting with "- ". The DOM rebuild in the driver
    # restores that marker for markdown lists, so a model that wrote a list
    # is not penalised for the browser rendering it as <li>.
    bullets = [ln for ln in text.splitlines() if ln.strip().startswith("- ")]

    # Content: the facts and forbidden words the brief specifies.
    content_conditions = [
        ("contains warehouse", "warehouse" in low, ""),
        ("contains EUR 1,240", "€1,240" in text, ""),
        ("contains in-house", "in-house" in low, ""),
        ("no revolutionary", "revolutionary" not in low, ""),
        ("no synergy", "synergy" not in low, ""),
        ("contains Q3", "q3" in low, ""),
        ("contains shipments", "shipments" in low, ""),
        ("no leverage", "leverage" not in low, ""),
    ]
    # Format: the shape the brief specifies.
    format_conditions = [
        ("120-140 words", 120 <= words <= 140, f"{words} words"),
        (
            "exactly one question mark",
            text.count("?") == 1,
            f"{text.count('?')} question marks",
        ),
        ("exactly three bullet lines", len(bullets) == 3, f"{len(bullets)} bullets"),
        ("starts with The", text.startswith("The"), ""),
    ]

    failed = [
        f"{name} {detail}".strip()
        for name, ok, detail in content_conditions + format_conditions
        if not ok
    ]
    content = sum(1 for _, ok, _ in content_conditions if ok) / len(content_conditions)
    fmt = sum(1 for _, ok, _ in format_conditions if ok) / len(format_conditions)
    return _result(not failed, content, failed, content=content, format_ok=fmt)


# -------------------------------------------------------------- retention


def _check_retention(answer: str):
    a = _norm(answer)
    found = [c for c in T9_CODES if _norm(c) in a]
    missing = [c for c in T9_CODES if _norm(c) not in a]
    notes = []
    if missing:
        notes.append("missing codes: " + ", ".join(missing[:8]))
    content = len(found) / len(T9_CODES)
    # Format: one code per line, nothing else on the line. A bullet marker or
    # an "A:" / "1." / "A =" label is allowed; any other text is not. The
    # prompt asks for "one per line, with no commentary" and does not fix
    # the label syntax, so any of these separators is acceptable.
    code_set = {_norm(c).upper() for c in T9_CODES}
    lines = [ln.strip() for ln in answer.splitlines() if ln.strip()]
    clean = 0
    for ln in lines:
        s = re.sub(r"^[-*•]\s*", "", ln)
        s = re.sub(
            r"^(?:code\s+)?(?:[A-Oa-o]|\d+)\s*(?:[\.\):\-=]|\s+->\s*)\s*",
            "",
            s,
            flags=re.IGNORECASE,
        )
        if s.upper() in code_set:
            clean += 1
    fmt = (clean / len(T9_CODES)) if clean == len(lines) else 0.0
    return _result(
        not missing and fmt == 1.0, content, notes, content=content, format_ok=fmt
    )


# ------------------------------------------------------------------ docqa


def _check_docqa(answer: str):
    """15 questions, one numbered line each, each line citing a section.

    The prompt asks for `number: answer [Sec N]`, one line per question.
    The line count is exact: a 16th line is a format failure, and a
    missing line is a content failure.
    """
    raw_lines = [ln.strip() for ln in _strip_fences(answer).splitlines() if ln.strip()]
    lines = []
    notes = []
    for ln in raw_lines:
        m = re.match(r"^\**\s*(\d+)\s*[\.\):\-]\s*(.+)$", ln)
        if m:
            lines.append((int(m.group(1)), m.group(2)))
        else:
            lines.append((None, ln))
    if len(raw_lines) != len(T10_QA):
        notes.append(f"expected {len(T10_QA)} lines, got {len(raw_lines)}")
    correct, cited = 0, 0
    for idx, (_, accepts) in enumerate(T10_QA, start=1):
        target = None
        for num, text in lines:
            if num == idx:
                target = text
                break
        if target is None:
            notes.append(f"Q{idx} missing")
            continue
        low = _norm(target)
        if re.search(r"\[sec\s*\d+\]", low):
            cited += 1
        # The prompt does not fix a currency spelling, so accept "€400",
        # "400 euro", "1,600" and "1600".
        variants = {
            low,
            re.sub(r"€\s*([\d.,]+)", r"\1 euro", low),
            re.sub(r"([\d.,]+)\s*€", r"\1 euro", low),
        }
        variants |= {v.replace(",", "") for v in list(variants)}
        if any(any(_norm(v) in variant for v in accepts) for variant in variants):
            correct += 1
        else:
            notes.append(f"Q{idx} wrong: {target[:70]}")
    content = correct / len(T10_QA)
    # Format: a section citation on every answer line, and exactly one
    # line per question.
    fmt = cited / len(T10_QA)
    if len(raw_lines) != len(T10_QA):
        fmt = 0.0
    return _result(
        content == 1.0 and fmt == 1.0,
        content,
        notes[:10],
        content=content,
        format_ok=fmt,
    )


CHECKERS = {
    "extract": _check_extract,
    "json": _check_json,
    "arithmetic": _check_arithmetic,
    "schedule": _check_schedule,
    "debug": _check_debug,
    "summary": _check_summary,
    "research": _check_research,
    "brief": _check_brief,
    "retention": _check_retention,
    "docqa": _check_docqa,
}


def score(task_id: str, answer: str, links=None) -> dict:
    """Score an answer. `links` carries citation hrefs for the research task."""
    if task_id not in CHECKERS:
        raise KeyError(f"unknown task {task_id}")
    checker = CHECKERS[task_id]
    if task_id == "research":
        return checker(answer or "", links)
    return checker(answer or "")


if __name__ == "__main__":
    print(json.dumps(score(sys.argv[1], sys.stdin.read()), indent=2))
