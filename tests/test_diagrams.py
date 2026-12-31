"""Tests for scripts/make_diagrams.py: deterministic output and well-formed SVG.

Run: python3 -m unittest discover -s tests -v
"""

import filecmp
import importlib.util
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DIAGRAMS = os.path.join(ROOT, "scripts", "make_diagrams.py")
ASSETS = os.path.join(ROOT, "assets")
SVG_NS = "{http://www.w3.org/2000/svg}"


def load_diagrams():
    spec = importlib.util.spec_from_file_location("make_diagrams", DIAGRAMS)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {DIAGRAMS}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DiagramTests(unittest.TestCase):
    def test_every_diagram_is_well_formed_svg(self):
        module = load_diagrams()
        for name in module.DIAGRAMS:
            with self.subTest(diagram=name):
                root = ET.fromstring(module.DIAGRAMS[name]())
                self.assertEqual(root.tag, f"{SVG_NS}svg")
                self.assertTrue(root.get("viewBox"))
                self.assertIsNotNone(root.find(f"{SVG_NS}title"))

    def test_boxes_stay_inside_the_canvas(self):
        module = load_diagrams()
        for name in module.DIAGRAMS:
            with self.subTest(diagram=name):
                root = ET.fromstring(module.DIAGRAMS[name]())
                _, _, width, height = (float(v) for v in root.get("viewBox").split())
                for rect in root.iter(f"{SVG_NS}rect"):
                    if rect.get("width") == "100%":
                        continue
                    x, y = float(rect.get("x")), float(rect.get("y"))
                    w, h = float(rect.get("width")), float(rect.get("height"))
                    self.assertGreaterEqual(x, 0)
                    self.assertGreaterEqual(y, 0)
                    self.assertLessEqual(x + w, width)
                    self.assertLessEqual(y + h, height)

    def test_committed_files_match_generator_output(self):
        module = load_diagrams()
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(module.main(["make_diagrams.py", tmp]), 0)
            for name in module.DIAGRAMS:
                with self.subTest(diagram=name):
                    self.assertTrue(
                        filecmp.cmp(
                            os.path.join(tmp, name),
                            os.path.join(ASSETS, name),
                            shallow=False,
                        ),
                        f"assets/{name} is stale: rerun scripts/make_diagrams.py",
                    )


if __name__ == "__main__":
    unittest.main()
