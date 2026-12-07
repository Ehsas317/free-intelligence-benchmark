"""Tests for the v2 driver: per-platform answer isolation and scoring glue.

The driver stores the assistant answer directly (DOM-extracted), so the scorer
must handle answers that arrive already clean, plus the legacy text-tail format.

Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from checkers import score  # noqa: E402
from score import extract_answer  # noqa: E402


class StoredAnswerScoring(unittest.TestCase):
    """The driver stores `answer`; the scorer must use it verbatim."""

    def test_uses_stored_answer_when_present(self):
        rec = {
            "platform": "chatgpt",
            "task": "arithmetic",
            "run": 1,
            "answer": "1: 420\n2: 390\n3: 350\n4: 1072\n5: 857\n6: 99\n7: 81\n8: 56\n9: 362.5\n10: 36",
            "turnLog": [{"ms": 1000}],
        }
        from score import score_record

        r = score_record(rec)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_falls_back_to_raw_tail(self):
        rec = {
            "platform": "chatgpt",
            "task": "arithmetic",
            "run": 1,
            "rawTail": "ChatGPT said:\n\n1: 420\n\nYou're using the free version of ChatGPT.",
            "turnLog": [{"ms": 1000}],
        }
        from score import score_record

        r = score_record(rec)
        self.assertGreater(r["score"], 0.0)
        self.assertIn("420", r["answer"])


class DebugAnswerScoring(unittest.TestCase):
    def test_code_block_with_ui_chrome_still_executes(self):
        answer = (
            "Python\nRun\n```python\n"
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
            "```\nDo you like this personality?"
        )
        r = score("debug", answer)
        self.assertTrue(r["pass"], r["notes"])


class BriefAnswerScoring(unittest.TestCase):
    def test_leading_ui_title_does_not_break_start_condition(self):
        memo = (
            "Writing\n\nThe support team spends more time re-keying order details than "
            "answering customer questions. Orders arrive by email, portal and phone, and "
            "each lands in a different queue. A shipment waits in the warehouse until the "
            "order has been keyed twice. We propose one in-house intake form for every "
            "channel, adding one click for the 61% who already use the portal. The build "
            "costs €1,240 and runs at 12 euro per month, against 980 euro per month of "
            "contract labour today. A Q3 pilot with the three largest merchants will test "
            "the change, and rollout follows only if intake time drops by a third. The pilot "
            "must also track completed shipments per session, because some customers will "
            "abandon the flow. Should we approve the pilot?\n"
            "- One intake form replaces three queues\n"
            "- Measure intake time per session\n"
            "- Track completed shipments per session\n"
        )
        # A leading word breaks "starts with The" - that is a genuine model
        # failure to follow the brief, so the checker must report it.
        r = score("brief", memo)
        self.assertFalse(r["pass"])
        self.assertTrue(any("starts with" in n for n in r["notes"]), r["notes"])


if __name__ == "__main__":
    unittest.main()
