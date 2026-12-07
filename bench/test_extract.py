"""Tests for answer extraction from raw page text.

These are the rules that decide what gets scored, so they are pinned by tests.
Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from score import extract_answer  # noqa: E402


class ChatGptExtraction(unittest.TestCase):
    def test_strips_prompt_and_trailer(self):
        raw = (
            "ChatGPT\nYou said:\nReply with exactly: PROBE_OK\n\n"
            "ChatGPT said:\n\nPROBE_OK\n\n"
            "You're using the free version of ChatGPT. Upgrade for advanced models.\n"
            "ChatGPT can make mistakes. Check important info.\nLatest response"
        )
        self.assertEqual(extract_answer("chatgpt", raw), "PROBE_OK")

    def test_keeps_multiline_answer(self):
        raw = (
            "ChatGPT said:\n\n1. 420\n2. 390\n\n"
            "You're using the free version of ChatGPT.\nLatest response"
        )
        out = extract_answer("chatgpt", raw)
        self.assertIn("1. 420", out)
        self.assertNotIn("free version", out)

    def test_empty_raw(self):
        self.assertEqual(extract_answer("chatgpt", ""), "")


class ClaudeExtraction(unittest.TestCase):
    def test_strips_trailer(self):
        raw = (
            "Claude\nPROBE_OK\n\nUpgrade\n\n"
            "You said: Reply with exactly: PROBE_OK\n\n"
            "Claude responded: PROBE_OK\n\n\n"
            "Claude is AI and can make mistakes.\nSonnet 5.5\n Medium"
        )
        out = extract_answer("claude", raw)
        self.assertIn("PROBE_OK", out)
        self.assertNotIn("can make mistakes", out)


class GeminiExtraction(unittest.TestCase):
    def test_strips_leader_and_trailer(self):
        raw = (
            "HydrogenHigh\nConversation with Gemini\n"
            "You said Reply with exactly: PROBE_OK\n\n"
            "Gemini said\n\nPROBE_OK\n\nNew\n\n\n\n\nGemini is AI and can make mistakes."
        )
        out = extract_answer("gemini", raw)
        self.assertIn("PROBE_OK", out)
        self.assertNotIn("can make mistakes", out)


class PerplexityExtraction(unittest.TestCase):
    def test_keeps_answer_only(self):
        raw = (
            "Answer\nLinks\nImages\nShare\n\nReply with exactly: PROBE_OK\n\n"
            "Finished\n\nPROBE_OK\n\n\nCheck system status\nRun another probe\n"
            "View diagnostics\n\nAsk a follow-up\nSearch\nComputer\nModel"
        )
        out = extract_answer("perplexity", raw)
        self.assertIn("PROBE_OK", out)
        self.assertNotIn("Check system status", out)


if __name__ == "__main__":
    unittest.main()
