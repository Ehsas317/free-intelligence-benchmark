"""Regression tests for harness bugs found during the pilot runs.

Each test here pins a defect that would otherwise have been scored as a
model failure:

  * Claude's frontend renders straight quotes as curly ones, so the answer
    captured from the DOM is not the answer the model produced.
  * A markdown list renders as <li> with no "- " marker, so a brief that
    used bullets looked like it had none.
  * The extract task's field labels carry their own units, so a bare count
    ("eight") is a correct answer.

Run: python3 -m unittest discover -s bench -p 'test_*.py'
"""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from checkers import score  # noqa: E402
from tasks import T1_FACTS  # noqa: E402


class ClaudeTypography(unittest.TestCase):
    """The model emitted straight quotes; Claude's DOM shows curly ones."""

    RAW_MODEL_TEXT = '[{"id": 1042, "name": "Ana Beltran", "dept": "Operations", "seats": 7, "active": true}]'

    def test_raw_model_text_parses_as_json(self):
        rows = json.loads(self.RAW_MODEL_TEXT)
        self.assertEqual(rows[0]["name"], "Ana Beltran")

    def test_curly_quoted_render_is_not_valid_json(self):
        rendered = self.RAW_MODEL_TEXT.replace('"', "“", 1).replace('"name"', "“name”")
        with self.assertRaises(json.JSONDecodeError):
            json.loads(rendered)

    def test_checker_scores_the_raw_text_not_the_render(self):
        r = score("json", self.RAW_MODEL_TEXT)
        # One record of twenty is not a pass, but it must not be zero either:
        # the point is that the text parses at all.
        self.assertNotEqual(r["notes"], ["no parseable JSON array found"])


class ListRendering(unittest.TestCase):
    """A markdown bullet list renders as <li>, losing the "- " marker."""

    def test_bullet_lines_are_counted(self):
        memo = (
            "The support team now spends more time re-keying order details than "
            "answering customer questions. Orders arrive by email, portal and phone, "
            "and each lands in a different queue. A shipment waits in the warehouse "
            "until the order has been keyed twice. We propose one in-house intake "
            "form for every channel, adding one click for the 61% who already use "
            "the portal. The build costs €1,240 and runs at 12 euro per month, "
            "against 980 euro per month of contract labour today. A Q3 pilot with "
            "the three largest merchants will test the change, and rollout follows "
            "only if intake time drops by a third. The pilot must also track "
            "completed shipments per session, because some customers will abandon "
            "the flow. Should we approve the pilot?\n"
            "- One intake form replaces three queues\n"
            "- Measure intake time per session\n"
            "- Track completed shipments per session\n"
        )
        r = score("brief", memo)
        self.assertNotIn(
            "exactly three bullet lines 0 bullets",
            " ".join(r["notes"]),
            r["notes"],
        )

    def test_a_memo_without_bullets_still_fails_the_bullet_condition(self):
        memo = (
            "The support team now spends more time re-keying order details than "
            "answering customer questions. Orders arrive by email, portal and phone, "
            "and each lands in a different queue. A shipment waits in the warehouse "
            "until the order has been keyed twice. We propose one in-house intake "
            "form for every channel, adding one click for the 61% who already use "
            "the portal. The build costs €1,240 and runs at 12 euro per month, "
            "against 980 euro per month of contract labour today. A Q3 pilot with "
            "the three largest merchants will test the change, and rollout follows "
            "only if intake time drops by a third. The pilot must also track "
            "completed shipments per session, because some customers will abandon "
            "the flow. Should we approve the pilot?\n"
        )
        r = score("brief", memo)
        self.assertTrue(any("bullet" in n for n in r["notes"]), r["notes"])


class ExtractLabels(unittest.TestCase):
    """Field labels carry the unit, so a bare count is correct."""

    def _rows(self):
        return [f"{label}: {variants[0]}" for label, variants in T1_FACTS]

    def test_bare_count_is_accepted_for_the_port_fields(self):
        rows = self._rows()
        rows[2] = "number of 10GbE copper ports: eight"
        rows[3] = "number of 100GbE QSFP28 ports: two"
        r = score("extract", "\n".join(rows))
        self.assertTrue(r["pass"], r["notes"])

    def test_a_wrong_count_is_rejected(self):
        rows = self._rows()
        rows[2] = "number of 10GbE copper ports: four"
        rows[3] = "number of 100GbE QSFP28 ports: two"
        r = score("extract", "\n".join(rows))
        self.assertFalse(r["pass"])
        self.assertEqual(r["score"], 19 / 20)

    def test_a_bare_count_does_not_match_inside_another_number(self):
        rows = self._rows()
        rows[2] = "number of 10GbE copper ports: 18"
        r = score("extract", "\n".join(rows))
        self.assertFalse(r["pass"])

    def test_fields_may_be_matched_by_label_not_only_position(self):
        rows = self._rows()
        rows.reverse()
        r = score("extract", "\n".join(rows))
        self.assertTrue(r["pass"], r["notes"])


class ResearchSourcing(unittest.TestCase):
    """Perplexity renders sources as links, not inline URLs."""

    ANSWERS = [
        "1. Canberra - Encyclopaedia Britannica (https://www.britannica.com/place/Canberra)",
        "2. 2007 - MacRumors (https://www.macrumors.com/2017/06/29/iphone-10-years/)",
        "3. Au - Encyclopaedia Britannica (https://www.britannica.com/summary/gold)",
        "4. 11 - IFAB Laws of the Game (https://www.thefa.com/laws/law-3)",
        "5. 40 - Team USA (https://teamusa.com/paris-2024/olympics/medals)",
    ]

    def test_inline_urls_count_as_sources(self):
        r = score("research", "\n".join(self.ANSWERS))
        self.assertTrue(r["pass"], r["notes"])

    def test_link_list_counts_as_sourcing_evidence(self):
        links = [
            "https://www.britannica.com/place/Canberra",
            "https://www.macrumors.com/2017/06/29/iphone-10-years/",
            "https://www.britannica.com/summary/gold",
            "https://www.thefa.com/laws/law-3",
            "https://teamusa.com/paris-2024/olympics/medals",
        ]
        text = "\n".join(a.split(" (")[0] for a in self.ANSWERS)
        r = score("research", text, links=links)
        self.assertTrue(r["pass"], r["notes"])

    def test_unnumbered_answers_fail_the_format_gate_only(self):
        # Methodology change (v12): the prompt states a numbered format,
        # so the numbering is enforced. The substance still scores 1.0
        # and the deviation is reported precisely, but the attempt does
        # not pass: a consumer that has to reshape the output is carrying
        # a repair cost, and the benchmark exists to measure that.
        text = "\n".join(a.split(". ", 1)[1] for a in self.ANSWERS)
        r = score("research", text)
        self.assertFalse(r["pass"])
        self.assertEqual(r["content"], 1.0)
        self.assertEqual(r["format"], 0.0)
        self.assertTrue(any("numbered" in n for n in r["notes"]), r["notes"])

    def test_missing_sources_still_fail(self):
        text = "\n".join(a.split(" (")[0] for a in self.ANSWERS)
        r = score("research", text)
        self.assertFalse(r["pass"])
        self.assertTrue(any("carried a source" in n for n in r["notes"]), r["notes"])

    def test_a_wrong_answer_fails(self):
        text = "\n".join(a.split(" (")[0] for a in self.ANSWERS)
        text = text.replace("Canberra", "Sydney")
        r = score("research", text)
        self.assertFalse(r["pass"])


class DebugSpecification(unittest.TestCase):
    """The debug task now states the expected behaviour explicitly."""

    GOOD = (
        "```python\n"
        "def normalize_prices(records):\n"
        "    out = []\n"
        "    for rec in records:\n"
        "        price = rec.get('price')\n"
        "        if isinstance(price, str):\n"
        "            price = price.replace('$', '').replace(',', '').strip()\n"
        "        if price is None:\n"
        "            price = 0\n"
        "        out.append({'price': round(float(price), 2), 'currency': rec.get('currency', 'USD').upper()})\n"
        "    return out\n"
        "```"
    )

    def test_a_correct_function_passes_all_hidden_tests(self):
        r = score("debug", self.GOOD)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)

    def test_dropping_extra_keys_is_required(self):
        bad = self.GOOD.replace(
            "out.append({'price': round(float(price), 2), 'currency': rec.get('currency', 'USD').upper()})",
            "d = dict(rec)\n"
            "        d['price'] = round(float(price), 2)\n"
            "        d['currency'] = rec.get('currency', 'USD').upper()\n"
            "        out.append(d)",
        )
        r = score("debug", bad)
        self.assertFalse(r["pass"])
        self.assertTrue(any("extra keys" in n for n in r["notes"]), r["notes"])

    def test_cents_must_survive(self):
        bad = self.GOOD.replace("round(float(price), 2)", "round(float(price))")
        r = score("debug", bad)
        self.assertFalse(r["pass"])

    def test_imports_before_the_function_are_kept(self):
        # A correct answer that uses a module must not fail with NameError
        # because the extractor dropped the import line. This is the
        # DOM-rendered shape: no fences, a "Python" toolbar header.
        unfenced = self.GOOD.replace("```python\n", "").replace("```", "")
        answer = "Python\n\n\nimport unicodedata\n\n\n" + unfenced.replace(
            "price = price.replace('$', '').replace(',', '').strip()",
            "price = ''.join(\n"
            "                    ch for ch in price if unicodedata.category(ch) != 'Sc'\n"
            "                ).replace(',', '').strip()",
        )
        r = score("debug", answer)
        self.assertTrue(r["pass"], r["notes"])
        self.assertEqual(r["score"], 1.0)


class CurrencySpelling(unittest.TestCase):
    """The docqa prompt does not fix a currency spelling."""

    def test_euro_symbol_is_accepted_for_the_same_value(self):
        answer = "7. €400 per calendar year [Sec 3]\n9. €1,600 per trip [Sec 3]\n"
        # Only the two lines the key covers; the rest are answered too.
        r = score("docqa", answer)
        self.assertFalse(r["pass"])  # other questions unanswered
        self.assertAlmostEqual(r["content"], 2 / 15, places=3, msg=r["notes"])

    def test_word_form_is_still_accepted(self):
        answer = (
            "7. 400 euro per calendar year [Sec 3]\n9. 1,600 euro per trip [Sec 3]\n"
        )
        r = score("docqa", answer)
        self.assertAlmostEqual(r["content"], 2 / 15, places=3, msg=r["notes"])

    def test_a_wrong_amount_is_still_rejected(self):
        answer = "7. €500 per calendar year [Sec 3]\n9. €1,600 per trip [Sec 3]\n"
        r = score("docqa", answer)
        self.assertAlmostEqual(r["content"], 1 / 15, places=3, msg=r["notes"])


if __name__ == "__main__":
    unittest.main()
