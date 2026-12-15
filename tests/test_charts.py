"""Tests for scripts/make_charts.py: snapshot parsing, derived figures, valid SVG output.

Run: python3 -m unittest discover -s tests -v
"""

import importlib.util
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CHARTS = os.path.join(ROOT, "scripts", "make_charts.py")
SNAPSHOT = os.path.join(ROOT, "docs", "snapshot-2026-12-16-v2.txt")


def load_charts():
    spec = importlib.util.spec_from_file_location("make_charts", CHARTS)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {CHARTS}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ChartsTest(unittest.TestCase):
    def setUp(self):
        self.charts = load_charts()
        with open(SNAPSHOT, encoding="utf-8") as handle:
            self.values = self.charts.parse_snapshot(handle.read())

    def test_missing_key_is_reported(self):
        with self.assertRaises(KeyError):
            self.charts.parse_snapshot("Read: 1\n")

    def test_savings_match_the_documented_formula(self):
        # docs/COMPARISON.md: saved = f x T x r, with r = 0.90 and T = Read tokens.
        derived = self.charts.derive(self.values)
        self.assertEqual(derived["read_tokens"], 458712)
        self.assertEqual(derived["saved_25"], 103210)
        self.assertEqual(derived["saved_50"], 206420)
        self.assertEqual(derived["saved_100"], 412841)

    def test_raw_bash_share_uses_v2_classifier(self):
        # Measured with measure.py v2: grep/rg, cat/head/tail and find/ls segments, not sed/awk.
        derived = self.charts.derive(self.values)
        self.assertEqual(derived["raw_bash"], 13521)

    def test_every_svg_is_well_formed_xml(self):
        with tempfile.TemporaryDirectory() as out_dir:
            written = self.charts.build(SNAPSHOT, out_dir)
            self.assertEqual(len(written), 4)
            for path in written:
                with self.subTest(path=os.path.basename(path)):
                    root = ET.parse(path).getroot()
                    self.assertTrue(root.tag.endswith("svg"))
                    with open(path, encoding="utf-8") as handle:
                        text = handle.read()
                    self.assertNotIn("nan", text.lower().split("aria-label")[0])


if __name__ == "__main__":
    unittest.main()
