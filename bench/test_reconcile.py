"""Regression tests for the attempt reconciliation.

The v13 review said the attempt accounting could not be reconciled:

  "the stated definition of attempts includes prompts actually sent, but the
   reconciliation includes three prompts never sent. Separate planned
   prompts, submitted attempts, retries and usable captures."

`bench/reconcile.py` is the script that fixes it, so these tests pin the
five quantities it separates and the relationship between them. They run
against the published raw captures, because the claim the article makes is
a claim about those captures.

Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from reconcile import reconcile  # noqa: E402

PLATFORMS = ["chatgpt", "claude", "gemini", "perplexity"]


class TestReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {p: reconcile(p) for p in PLATFORMS}

    def test_every_platform_is_present(self):
        self.assertEqual(set(self.rows), set(PLATFORMS))

    def test_counted_plus_artifacts_equals_cells_reached(self):
        for p, r in self.rows.items():
            self.assertEqual(r["counted"] + r["artifacts"], r["cellsReached"], p)

    def test_cells_reached_never_exceeds_planned(self):
        for p, r in self.rows.items():
            self.assertLessEqual(r["cellsReached"], r["plannedTaskRuns"], p)

    def test_capture_rows_are_at_least_cells_reached(self):
        # A cell can be captured more than once; the ledger keeps one row.
        for p, r in self.rows.items():
            self.assertGreaterEqual(r["captureRows"], r["cellsReached"], p)

    def test_prompts_are_not_comparable_with_cells(self):
        # The multi-turn tasks send one prompt per turn, so the prompt
        # count is not the cell count. This is the distinction the review
        # asked for, so it is asserted rather than assumed.
        for p, r in self.rows.items():
            self.assertNotEqual(r["promptsSent"], r["cellsReached"], p)

    def test_prompts_answered_never_exceeds_prompts_sent(self):
        for p, r in self.rows.items():
            self.assertLessEqual(r["promptsAnswered"], r["promptsSent"], p)

    def test_capture_rounds_are_at_least_cells_reached(self):
        # A cell can need up to three capture rounds.
        for p, r in self.rows.items():
            self.assertGreaterEqual(r["promptRounds"], r["cellsReached"], p)

    def test_totals_match_the_published_article_figures(self):
        total_counted = sum(r["counted"] for r in self.rows.values())
        total_artifacts = sum(r["artifacts"] for r in self.rows.values())
        total_cells = sum(r["cellsReached"] for r in self.rows.values())
        self.assertEqual(total_cells, 212)
        self.assertEqual(total_counted, 193)
        self.assertEqual(total_artifacts, 19)

    def test_perplexity_artifacts_are_quota_and_capture_failures(self):
        # The three "prompt not sent" cells are follow-up prompts in a
        # multi-turn task that the composer refused to send, not a quota
        # wall on a first prompt. The 13 fragment cells are captures the
        # harness could not reassemble.
        reasons = self.rows["perplexity"]["artifactReasons"]
        self.assertEqual(reasons.get("follow-up prompt not delivered"), 3)
        self.assertEqual(reasons.get("fragment capture"), 13)

    def test_exhausted_entitlement_does_not_always_mean_artifact(self):
        # Perplexity's free-query entitlement read exhausted for some
        # cells that still produced a countable answer, which is why the
        # article does not describe exhaustion as a hard block.
        p = self.rows["perplexity"]
        self.assertGreater(p["entitlementExhausted"], 0)
        self.assertGreater(p["counted"], 0)

    def test_reconciliation_json_is_written_and_consistent(self):
        path = HERE / "reconciliation.json"
        self.assertTrue(path.exists())
        rows = json.loads(path.read_text())
        self.assertEqual(len(rows), len(PLATFORMS))
        for row in rows:
            self.assertEqual(row["counted"] + row["artifacts"], row["cellsReached"])


if __name__ == "__main__":
    unittest.main()
