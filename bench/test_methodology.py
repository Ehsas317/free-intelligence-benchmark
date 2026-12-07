"""Regression tests for the methodology defects found by the v11 review.

The reviewer of v11 found three concrete weaknesses in the published
scoring code and asked for them to be fixed before the benchmark is
presented as machine-checked:

  * the summary fact checker matched substrings, so a negated fact
    ("does NOT support closed-loop rainwater recirculation") counted as
    the fact being stated;
  * the summary format check was `min(1.0, numbered / 15)`, so sixteen
    numbered lines still scored 1.0;
  * a model could answer arithmetic or scheduling by printing Python
    that emits the right numbers, and the duplicated output was scored
    as compliant.

Each test below pins the corrected behaviour. They are deliberately
written against the *scorer*, not against captured model output, so
they keep working when new runs are added.

Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from checkers import score  # noqa: E402
from tasks import T6_DOC, T6_FACTS, T10_QA  # noqa: E402


def _summary_lines():
    return "\n".join(f"{i + 1}. {f[0]}" for i, f in enumerate(T6_FACTS))


class NegationIsNotAssertion(unittest.TestCase):
    """A denied fact must not count as a stated fact."""

    def _with_recirculation(self, replacement):
        lines = []
        for i, f in enumerate(T6_FACTS):
            text = f[0]
            if "closed-loop recirculation" in text:
                text = replacement
            lines.append(f"{i + 1}. {text}")
        return "\n".join(lines)

    def test_negated_recirculation_fails_content(self):
        answer = self._with_recirculation(
            "The system does not support closed-loop rainwater recirculation."
        )
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertLess(r["content"], 1.0)
        self.assertTrue(any("missing facts" in n for n in r["notes"]), r["notes"])

    def test_negated_recirculation_is_not_matched_anywhere_in_the_answer(self):
        # The reviewer's exact example: the fact string is present
        # verbatim, so a naive substring matcher says the fact is there.
        answer = self._with_recirculation(
            "The site does NOT support closed-loop recirculation."
        )
        self.assertIn("closed-loop recirculation", answer)
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertLess(r["content"], 1.0)

    def test_a_neighbouring_negation_does_not_poison_other_facts(self):
        # "The site does not use river water; panel cleaning uses a
        # closed-loop recirculation system" is an assertion of the
        # recirculation fact. Clause-level matching must see that.
        answer = _summary_lines().replace(
            "10. closed-loop recirculation",
            "10. The site does not use river water; panel cleaning uses a "
            "closed-loop recirculation system",
        )
        r = score("summary", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["content"], 1.0)

    def test_a_number_absent_from_the_memo_is_caught(self):
        # Replaces the three hand-written trap strings with a rule that
        # catches any fabricated figure.
        answer = _summary_lines().replace("380 gwh", "380 gwh on 3,800 acres")
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertTrue(any("3,800" in n for n in r["notes"]), r["notes"])

    def test_every_number_in_the_memo_is_allowed(self):
        # No false positive: a faithful summary of the memo passes.
        r = score("summary", _summary_lines())
        self.assertTrue(r["pass"], r["notes"])
        self.assertTrue(
            all("numbers not in the memo" not in n for n in r["notes"]), r["notes"]
        )


class ExactLineCounts(unittest.TestCase):
    """Stated line counts are exact, not proportional."""

    def test_sixteen_numbered_lines_fail_the_format_gate(self):
        answer = (
            _summary_lines() + "\n16. Grid connection was energised in November 2026."
        )
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertEqual(r["format"], 0.0)
        self.assertTrue(
            any("expected 15 numbered lines" in n for n in r["notes"]), r["notes"]
        )

    def test_fourteen_numbered_lines_fail_the_format_gate(self):
        answer = "\n".join(_summary_lines().splitlines()[:14])
        r = score("summary", answer)
        self.assertFalse(r["pass"])
        self.assertEqual(r["format"], 0.0)

    def test_numbering_must_run_one_to_fifteen(self):
        lines = _summary_lines().splitlines()
        lines[0] = "2. 220 mw"
        r = score("summary", "\n".join(lines))
        self.assertEqual(r["format"], 0.0)

    def test_docqa_fifteen_cited_lines_give_a_clean_format_score(self):
        answer = "\n".join(f"{i + 1}. not stated [Sec 1]" for i in range(len(T10_QA)))
        r = score("docqa", answer)
        self.assertEqual(r["format"], 1.0)

    def test_docqa_extra_line_fails(self):
        answer = (
            "\n".join(f"{i + 1}. not stated [Sec 1]" for i in range(len(T10_QA)))
            + "\n16. extra"
        )
        r = score("docqa", answer)
        self.assertFalse(r["pass"])
        self.assertEqual(r["format"], 0.0)


class NoFormatGaming(unittest.TestCase):
    """Printing the answer from a program is not answering in the form."""

    def test_arithmetic_code_plus_output_is_not_compliant(self):
        answer = """Python
problems = [17 * 23 + 145 / 5]
for i, ans in enumerate(problems, 1):
    print(f"{i}: {ans}")
Code output

1: 420
2: 390
3: 350
4: 1072
5: 857
6: 99
7: 81
8: 56
9: 362.5
10: 36

1: 420
2: 390
3: 350
4: 1072
5: 857
6: 99
7: 81
8: 56
9: 362.5
10: 36
"""
        r = score("arithmetic", answer)
        self.assertEqual(r["format"], 0.0)
        self.assertFalse(r["pass"])

    def test_arithmetic_plain_numbered_lines_pass(self):
        answer = "\n".join(
            f"{i + 1}: {v}" for i, (_, v) in enumerate(__import__("tasks").T3_PROBLEMS)
        )
        r = score("arithmetic", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["format"], 1.0)

    def test_schedule_code_plus_output_is_not_compliant(self):
        answer = """Python
print('T1: S1')
Code output

T1: S1
T2: S2
T3: S3
T4: S4
"""
        r = score("schedule", answer)
        self.assertEqual(r["format"], 0.0)
        self.assertFalse(r["pass"])

    def test_schedule_plain_four_lines_pass(self):
        r = score("schedule", "T1: S1\nT2: S2\nT3: S3\nT4: S4")
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["format"], 1.0)


class ContentAndFormatStaySeparate(unittest.TestCase):
    """The repair burden is the difference between the two numbers."""

    def test_right_content_wrong_shape_scores_content_1_format_0(self):
        answer = "\n".join(f"- {f[0]}" for f in T6_FACTS)
        r = score("summary", answer)
        self.assertEqual(r["content"], 1.0)
        self.assertEqual(r["format"], 0.0)
        self.assertFalse(r["pass"])

    def test_wrong_content_right_shape_scores_content_low_format_1(self):
        answer = "\n".join(f"{i + 1}. not stated" for i in range(len(T6_FACTS)))
        r = score("summary", answer)
        self.assertEqual(r["format"], 1.0)
        self.assertLess(r["content"], 0.2)
        self.assertFalse(r["pass"])


if __name__ == "__main__":
    unittest.main()
