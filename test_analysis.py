"""Validate offline study summaries against deliberately synthetic data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analysis.summarize import rows

DEMO = Path(__file__).parent / "examples/synthetic-cross.csv"


class Summary(unittest.TestCase):
    def test_summary_counts(self):
        header, result = list(rows([DEMO]))
        entry = dict(zip(header, result, strict=True))
        self.assertEqual(entry["model"], "SYNTHETIC")
        self.assertEqual(entry["repeats"], 2)
        self.assertEqual(entry["to_5090"], 1)
        self.assertEqual(entry["cache_ties"], 1)
        self.assertEqual(entry["low_usd_h"], .7)
        self.assertEqual(entry["high_usd_h"], .8)

    def test_duplicate_arm(self):
        with self.assertRaisesRegex(ValueError, "UNIQUE"):
            list(rows([DEMO, DEMO]))

    def test_missing_pair_or_bad_numbers(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.csv"
            csv = DEMO.read_text()
            for payload in ["", "\n".join(csv.splitlines()[:-1]), csv.replace("0.62,", "inf,")]:
                with self.subTest(payload=payload[:10]):
                    p.write_text(payload)
                    with self.assertRaises(ValueError):
                        list(rows([p]))
