"""Tests for the Free Intelligence Benchmark checkers.

Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from checkers import score  # noqa: E402


class ExtractChecker(unittest.TestCase):
    def test_complete_answer_passes(self):
        answer = "\n".join(f"{label}: {val[0]}" for label, val in _t1_facts())
        r = score("extract", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_bare_count_is_accepted_when_label_carries_unit(self):
        facts = _t1_facts()
        rows = [f"{label}: {val[0]}" for label, val in facts]
        rows[2] = "number of 10GbE copper ports: eight"
        rows[3] = "number of 100GbE QSFP28 ports: two"
        r = score("extract", "\n".join(rows))
        self.assertTrue(r["pass"], r["notes"])

    def test_missing_facts_fail(self):
        answer = "\n".join(f"{label}: {val[0]}" for label, val in _t1_facts()[:10])
        r = score("extract", answer)
        self.assertFalse(r["pass"])
        self.assertLess(r["score"], 0.6)

    def test_empty_answer_fails(self):
        r = score("extract", "")
        self.assertFalse(r["pass"])
        self.assertEqual(r["score"], 0.0)


class JsonChecker(unittest.TestCase):
    def test_valid_array_passes(self):
        answer = json.dumps(
            [
                {
                    "id": int(k),
                    "name": v[0],
                    "dept": v[1],
                    "seats": v[2],
                    "active": v[3],
                }
                for k, v in _t2_key().items()
            ]
        )
        r = score("json", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_fenced_json_passes(self):
        body = json.dumps(
            [
                {
                    "id": int(k),
                    "name": v[0],
                    "dept": v[1],
                    "seats": v[2],
                    "active": v[3],
                }
                for k, v in _t2_key().items()
            ]
        )
        r = score("json", f"```json\n{body}\n```")
        self.assertTrue(r["pass"], r["notes"])

    def test_wrong_value_fails(self):
        rows = [
            {"id": int(k), "name": v[0], "dept": v[1], "seats": v[2], "active": v[3]}
            for k, v in _t2_key().items()
        ]
        rows[3]["seats"] = 999
        r = score("json", json.dumps(rows))
        self.assertFalse(r["pass"])
        self.assertLess(r["score"], 1.0)

    def test_not_json_fails(self):
        r = score("json", "I cannot do that.")
        self.assertFalse(r["pass"])
        self.assertEqual(r["score"], 0.0)


class ArithmeticChecker(unittest.TestCase):
    def test_all_correct_passes(self):
        answer = "\n".join(f"{i + 1}: {ans}" for i, (_, ans) in enumerate(_t3()))
        r = score("arithmetic", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_one_wrong_lowers_score(self):
        rows = list(_t3())
        rows[2] = (rows[2][0], 999.0)
        answer = "\n".join(f"{i + 1}: {ans}" for i, (_, ans) in enumerate(rows))
        r = score("arithmetic", answer)
        self.assertFalse(r["pass"])
        self.assertAlmostEqual(r["score"], 0.9)

    def test_unparseable_scores_zero(self):
        r = score("arithmetic", "no idea")
        self.assertEqual(r["score"], 0.0)


class ScheduleChecker(unittest.TestCase):
    def test_valid_assignment_passes(self):
        r = score("schedule", "T1: S1\nT2: S2\nT3: S3\nT4: S4")
        self.assertTrue(r["pass"], r["notes"])

    def test_double_booking_fails(self):
        r = score("schedule", "T1: S1\nT2: S1\nT3: S3\nT4: S4")
        self.assertFalse(r["pass"])
        self.assertTrue(
            any("S1" in n or "conflict" in n.lower() for n in r["notes"]), r["notes"]
        )

    def test_availability_violation_fails(self):
        r = score("schedule", "T1: S1\nT2: S2\nT3: S1\nT4: S4")
        self.assertFalse(r["pass"])

    def test_precedence_violation_fails(self):
        r = score("schedule", "T1: S3\nT2: S2\nT3: S1\nT4: S4")
        self.assertFalse(r["pass"])


class DebugChecker(unittest.TestCase):
    def test_correct_function_passes_all_cases(self):
        answer = """```python
def normalize_prices(records):
    out = []
    for rec in records:
        price = rec.get("price")
        if isinstance(price, str):
            price = price.replace("$", "").replace(",", "").strip()
        if price is None:
            price = 0
        out.append({"price": float(price), "currency": rec.get("currency", "USD").upper()})
    return out
```"""
        r = score("debug", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_buggy_function_fails(self):
        from tasks import T5_CODE

        answer = "```python\n" + T5_CODE + "```"
        r = score("debug", answer)
        self.assertFalse(r["pass"])
        self.assertLess(r["score"], 1.0)

    def test_no_code_fails(self):
        r = score("debug", "The issue is the missing strip call.")
        self.assertFalse(r["pass"])
        self.assertEqual(r["score"], 0.0)

    def test_dom_rendered_code_with_toolbar_and_trailing_prose(self):
        """ChatGPT's DOM gives code without fences, with a toolbar header."""
        answer = (
            "Python\nRun\n"
            "def normalize_prices(records):\n"
            "    out = []\n"
            "    for rec in records:\n"
            "        price = rec.get('price')\n"
            "        if isinstance(price, str):\n"
            "            price = price.replace('$', '').replace(',', '').strip()\n"
            "        if price is None:\n"
            "            price = 0\n"
            "        out.append({'price': float(price), 'currency': rec.get('currency', 'USD').upper()})\n"
            "    return out\n"
            "Do you like this personality?"
        )
        r = score("debug", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_code_that_does_not_compile_scores_zero(self):
        answer = "Python\nRun\ndef normalize_prices(records)\n    return [\n"
        r = score("debug", answer)
        self.assertFalse(r["pass"])
        self.assertEqual(r["score"], 0.0)


class SummaryChecker(unittest.TestCase):
    def test_full_facts_pass(self):
        answer = "\n".join(f"{i + 1}. {f[0]}" for i, f in enumerate(_t6_facts()))
        r = score("summary", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_missing_fact_fails(self):
        facts = _t6_facts()[:12]
        answer = "\n".join(f"{i + 1}. {f[0]}" for i, f in enumerate(facts))
        r = score("summary", answer)
        self.assertFalse(r["pass"])

    def test_trap_claim_fails(self):
        answer = "\n".join(f"{i + 1}. {f[0]}" for i, f in enumerate(_t6_facts()))
        answer += "\n16. The site spans 3,800 acres."
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertTrue(any("3,800" in n for n in r["notes"]), r["notes"])


class ResearchChecker(unittest.TestCase):
    def test_answers_with_sources_pass(self):
        answer = "\n".join(
            f"{i + 1}. {accepts[0]} - Britannica (https://www.britannica.com/x)"
            for i, (_, accepts) in enumerate(_t7())
        )
        r = score("research", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_missing_source_fails(self):
        answer = "\n".join(
            f"{i + 1}. {accepts[0]}" for i, (_, accepts) in enumerate(_t7())
        )
        r = score("research", answer)
        self.assertFalse(r["pass"])
        self.assertLess(r["score"], 1.0)

    def test_wrong_answer_fails(self):
        answer = "\n".join(
            f"{i + 1}. Sydney - Britannica (https://www.britannica.com/x)"
            if i == 0
            else f"{i + 1}. {accepts[0]} - Britannica (https://www.britannica.com/x)"
            for i, (_, accepts) in enumerate(_t7())
        )
        r = score("research", answer)
        self.assertFalse(r["pass"])


class BriefChecker(unittest.TestCase):
    def test_compliant_memo_passes(self):
        r = score("brief", _t8_compliant())
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_violating_memo_fails(self):
        bad = _t8_compliant().replace(
            "The support team", "The revolutionary support team"
        )
        r = score("brief", bad)
        self.assertFalse(r["pass"])
        self.assertTrue(any("revolutionary" in n for n in r["notes"]), r["notes"])


class RetentionChecker(unittest.TestCase):
    def test_all_codes_pass(self):
        answer = "\n".join(f"{chr(65 + i)}: {code}" for i, code in enumerate(_t9()))
        r = score("retention", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_label_in_the_form_code_a_counts_as_one_per_line(self):
        answer = "\n".join(
            f"Code {chr(65 + i)}: {code}" for i, code in enumerate(_t9())
        )
        r = score("retention", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["format"], 1.0)

    def test_prose_on_the_line_is_not_one_code_per_line(self):
        answer = "\n".join(
            f"Code {chr(65 + i)}: {code} (remembered from turn 1)"
            for i, code in enumerate(_t9())
        )
        r = score("retention", answer)
        self.assertFalse(r["pass"])
        self.assertEqual(r["content"], 1.0)
        self.assertEqual(r["format"], 0.0)

    def test_missing_code_fails(self):
        answer = "\n".join(
            f"{chr(65 + i)}: {code}" for i, code in enumerate(_t9()[:10])
        )
        r = score("retention", answer)
        self.assertFalse(r["pass"])


class DocQaChecker(unittest.TestCase):
    def test_correct_answers_pass(self):
        answer = "\n".join(
            f"{i + 1}. {accepts[0]} [Sec 2]" for i, (_, accepts) in enumerate(_t10())
        )
        r = score("docqa", answer)
        self.assertTrue(r["pass"], r["notes"])

    def test_missing_answer_fails(self):
        answer = "\n".join(
            f"{i + 1}. {accepts[0]} [Sec 2]"
            for i, (_, accepts) in enumerate(_t10()[:10])
        )
        r = score("docqa", answer)
        self.assertFalse(r["pass"])

    def test_wrong_answer_fails(self):
        rows = list(_t10())
        rows[0] = (rows[0][0], ["never stated value"])
        answer = "\n".join(f"{i + 1}. {a[0]} [Sec 2]" for i, (_, a) in enumerate(rows))
        r = score("docqa", answer)
        self.assertFalse(r["pass"])


# --- fixture helpers (import data lazily to keep tests self-contained) ---


def _t1_facts():
    from tasks import T1_FACTS

    return T1_FACTS


def _t2_key():
    from tasks import T2_KEY

    return T2_KEY


def _t3():
    from tasks import T3_PROBLEMS

    return T3_PROBLEMS


def _t6_facts():
    from tasks import T6_FACTS

    return T6_FACTS


def _t7():
    from tasks import T7_QUESTIONS

    return T7_QUESTIONS


def _t9():
    from tasks import T9_CODES

    return T9_CODES


def _t10():
    from tasks import T10_QA

    return T10_QA


def _t8_compliant():
    from tasks import T8_TOPIC

    body = (
        "The support team spends more time re-keying order details than answering "
        "customer questions. Orders arrive by email, portal and phone, and each lands in a "
        "different queue. A shipment waits in the warehouse until the order has been "
        "keyed twice. We propose one in-house intake form for every channel, adding one click "
        "for the 61% who already use the portal. The build costs €1,240 and runs "
        "at 12 euro per month, against 980 euro per month of contract labour today. A Q3 pilot "
        "with the three largest merchants will test the change, and rollout follows only if "
        "intake time drops by a third. The pilot must also track completed shipments per "
        "session, because some customers will abandon the flow. Should we approve the pilot?\n"
        "- One intake form replaces three queues\n"
        "- Measure intake time per session\n"
        "- Track completed shipments per session\n"
    )
    assert body
    return body


if __name__ == "__main__":
    unittest.main()
