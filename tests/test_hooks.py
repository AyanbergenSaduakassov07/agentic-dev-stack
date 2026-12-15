"""Regression tests for the PreToolUse gates and the measurement script.

Run: python3 -m unittest discover -s tests -v
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
HOOKS = os.path.join(ROOT, "hooks")
MEASURE = os.path.join(ROOT, "scripts", "measure.py")


def run_hook(name, stdin_text):
    """Run a hook the way Claude Code does: event JSON on stdin, exit code and stderr out."""
    result = subprocess.run(
        [sys.executable, os.path.join(HOOKS, name)],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    return result.returncode, result.stderr


def grep_event(pattern, **scope):
    return json.dumps(
        {"tool_name": "Grep", "tool_input": {"pattern": pattern, **scope}}
    )


def read_event(path, **extra):
    return json.dumps({"tool_name": "Read", "tool_input": {"file_path": path, **extra}})


class SymbolGateTests(unittest.TestCase):
    def test_blocks_bare_identifier_without_scope(self):
        code, message = run_hook("cbm-symbol-gate", grep_event("ExtractedItem"))
        self.assertEqual(code, 2)
        self.assertIn("search_graph", message)

    def test_passes_identifier_with_path_scope(self):
        code, _ = run_hook("cbm-symbol-gate", grep_event("ExtractedItem", path="src"))
        self.assertEqual(code, 0)

    def test_passes_identifier_with_glob_scope(self):
        code, _ = run_hook("cbm-symbol-gate", grep_event("ExtractedItem", glob="*.py"))
        self.assertEqual(code, 0)

    def test_passes_literal_text_with_spaces(self):
        code, _ = run_hook("cbm-symbol-gate", grep_event("TODO: fix"))
        self.assertEqual(code, 0)

    def test_passes_too_short_identifier(self):
        code, _ = run_hook("cbm-symbol-gate", grep_event("ab"))
        self.assertEqual(code, 0)

    def test_fails_open_on_bad_json(self):
        code, _ = run_hook("cbm-symbol-gate", "not json")
        self.assertEqual(code, 0)


class ReadGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="read-gate-")
        cls.large = cls._write("large.py", 401)
        cls.boundary = cls._write("boundary.py", 400)
        cls.doc = cls._write("notes.md", 2000)

    @classmethod
    def _write(cls, name, lines):
        path = os.path.join(cls.tmp, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x = 1\n" * lines)
        return path

    def test_blocks_whole_read_of_large_source(self):
        code, message = run_hook("cbm-read-gate", read_event(self.large))
        self.assertEqual(code, 2)
        self.assertIn("401 lines", message)

    def test_passes_file_at_threshold(self):
        code, _ = run_hook("cbm-read-gate", read_event(self.boundary))
        self.assertEqual(code, 0)

    def test_passes_ranged_read_of_large_source(self):
        code, _ = run_hook("cbm-read-gate", read_event(self.large, offset=10, limit=50))
        self.assertEqual(code, 0)

    def test_passes_non_source_file(self):
        code, _ = run_hook("cbm-read-gate", read_event(self.doc))
        self.assertEqual(code, 0)

    def test_passes_missing_file(self):
        code, _ = run_hook(
            "cbm-read-gate", read_event(os.path.join(self.tmp, "absent.py"))
        )
        self.assertEqual(code, 0)

    def test_fails_open_on_bad_json(self):
        code, _ = run_hook("cbm-read-gate", "{")
        self.assertEqual(code, 0)


class MeasureClassifyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("measure", MEASURE)
        if spec is None or spec.loader is None:
            raise unittest.SkipTest("measure.py could not be loaded")
        cls.measure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.measure)

    def test_classifies_rtk_wrapped(self):
        kinds = self.measure.classify_bash("rtk git status")
        self.assertEqual(kinds["rtk_wrapped"], 1)
        self.assertEqual(kinds["bash_total"], 1)

    def test_classifies_raw_grep(self):
        kinds = self.measure.classify_bash("grep -r needle src")
        self.assertEqual(kinds["raw_grep_or_rg"], 1)

    def test_never_returns_command_text(self):
        kinds = self.measure.classify_bash("cat ~/.ssh/id_rsa")
        self.assertTrue(all(isinstance(key, str) and " " not in key for key in kinds))
        self.assertEqual(kinds["raw_cat_head_tail"], 1)


if __name__ == "__main__":
    unittest.main()
