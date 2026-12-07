"""Tests for the charset repair applied to Claude's raw SSE answers."""

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from textfix import repair_sse_text  # noqa: E402


class CharsetRepair(unittest.TestCase):
    def test_mojibake_euro_sign_becomes_a_euro_sign(self):
        # What windows-1252 makes of the UTF-8 bytes for "€".
        self.assertEqual(repair_sse_text("cost is â‚¬1,240"), "cost is €1,240")

    def test_em_dash_and_curly_quotes_are_restored(self):
        broken = "a â€“ b â€œquotedâ€"
        self.assertEqual(repair_sse_text(broken), "a – b “quoted”")

    def test_plain_ascii_is_unchanged(self):
        self.assertEqual(repair_sse_text("price: 42 USD"), "price: 42 USD")

    def test_already_correct_text_is_unchanged(self):
        # A real euro sign cannot be re-encoded to valid UTF-8 bytes, so it
        # is left alone.
        self.assertEqual(repair_sse_text("price: €1,240"), "price: €1,240")

    def test_empty_string_is_safe(self):
        self.assertEqual(repair_sse_text(""), "")


if __name__ == "__main__":
    unittest.main()
