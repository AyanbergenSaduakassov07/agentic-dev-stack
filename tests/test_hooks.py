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


def run_hook_io(name, stdin_text, args=(), env=None):
    """Run a hook and return (exit code, stderr, stdout). `env` replaces the environment when given."""
    result = subprocess.run(
        [sys.executable, os.path.join(HOOKS, name), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
        env=env,
    )
    return result.returncode, result.stderr, result.stdout


def run_hook(name, stdin_text):
    """Run a hook the way Claude Code does: event JSON on stdin, exit code and stderr out."""
    code, stderr, _ = run_hook_io(name, stdin_text)
    return code, stderr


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


def bash_event(command, cwd=None):
    event = {"tool_name": "Bash", "tool_input": {"command": command}}
    if cwd:
        event["cwd"] = cwd
    return json.dumps(event)


class BashGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="bash-gate-")
        with open(os.path.join(cls.tmp, "large.py"), "w", encoding="utf-8") as handle:
            handle.write("x = 1\n" * 401)
        with open(os.path.join(cls.tmp, "small.py"), "w", encoding="utf-8") as handle:
            handle.write("x = 1\n" * 10)

    def test_blocks_cat_of_large_source(self):
        code, message = run_hook("cbm-bash-gate", bash_event("cat large.py", self.tmp))
        self.assertEqual(code, 2)
        self.assertIn("401 lines", message)

    def test_passes_cat_of_small_source(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("cat small.py", self.tmp))
        self.assertEqual(code, 0)

    def test_passes_ranged_sed_of_large_source(self):
        code, _ = run_hook(
            "cbm-bash-gate", bash_event("sed -n '10,60p' large.py", self.tmp)
        )
        self.assertEqual(code, 0)

    def test_blocks_cat_after_cd_chain(self):
        code, _ = run_hook(
            "cbm-bash-gate", bash_event("cd . && cat large.py", self.tmp)
        )
        self.assertEqual(code, 2)

    def test_blocks_bare_identifier_grep_without_path(self):
        code, message = run_hook("cbm-bash-gate", bash_event("grep ExtractedItem"))
        self.assertEqual(code, 2)
        self.assertIn("search_graph", message)

    def test_blocks_bare_identifier_rg_with_flags_only(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("rg -n ExtractedItem"))
        self.assertEqual(code, 2)

    def test_passes_identifier_grep_with_path(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("grep -rn ExtractedItem src"))
        self.assertEqual(code, 0)

    def test_passes_identifier_grep_with_include_glob(self):
        code, _ = run_hook(
            "cbm-bash-gate", bash_event("grep -r --include=*.py ExtractedItem")
        )
        self.assertEqual(code, 0)

    def test_passes_grep_filtering_piped_output(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("git log | grep fix"))
        self.assertEqual(code, 0)

    def test_passes_literal_text_grep(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("grep 'TODO: fix'"))
        self.assertEqual(code, 0)

    def test_passes_non_bash_event(self):
        code, _ = run_hook("cbm-bash-gate", grep_event("ExtractedItem"))
        self.assertEqual(code, 0)

    def test_fails_open_on_unbalanced_quotes(self):
        code, _ = run_hook("cbm-bash-gate", bash_event("grep 'ExtractedItem"))
        self.assertEqual(code, 0)

    def test_fails_open_on_bad_json(self):
        code, _ = run_hook("cbm-bash-gate", "{")
        self.assertEqual(code, 0)


class ImageReadGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="image-gate-home-")
        cls.env = {**os.environ, "HOME": cls.home}

    def test_blocks_image_read_by_default(self):
        code, message, _ = run_hook_io(
            "cbm-read-gate", read_event("/x/shot.png"), env=self.env
        )
        self.assertEqual(code, 2)
        self.assertIn("browser_snapshot", message)

    def test_passes_image_read_with_flag_file(self):
        flag_dir = os.path.join(self.home, ".claude")
        os.makedirs(flag_dir, exist_ok=True)
        flag = os.path.join(flag_dir, "allow-image-reads")
        open(flag, "w", encoding="utf-8").close()
        try:
            code, _, _ = run_hook_io(
                "cbm-read-gate", read_event("/x/shot.jpg"), env=self.env
            )
            self.assertEqual(code, 0)
        finally:
            os.remove(flag)


class ContextNudgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="nudge-")

    def transcript(self, cache_read):
        path = os.path.join(self.tmp, f"s{cache_read}.jsonl")
        lines = [
            {"type": "user", "message": {"content": "hi"}},
            {
                "type": "assistant",
                "message": {
                    "usage": {
                        "input_tokens": 5,
                        "cache_read_input_tokens": cache_read,
                        "cache_creation_input_tokens": 0,
                    }
                },
            },
        ]
        with open(path, "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(line) + "\n" for line in lines)
        return json.dumps({"transcript_path": path})

    def test_silent_below_warn_threshold(self):
        code, _, out = run_hook_io(
            "context-budget-nudge", self.transcript(50_000), args=("prompt",)
        )
        self.assertEqual((code, out), (0, ""))

    def test_warns_above_warn_threshold(self):
        _, _, out = run_hook_io(
            "context-budget-nudge", self.transcript(150_000), args=("prompt",)
        )
        self.assertIn("/checkpoint", out)
        self.assertNotIn("Run /checkpoint now", out)

    def test_hard_message_above_hard_threshold(self):
        _, _, out = run_hook_io(
            "context-budget-nudge", self.transcript(210_000), args=("prompt",)
        )
        self.assertIn("Run /checkpoint now", out)

    def test_model_warning_on_opus_start(self):
        _, _, out = run_hook_io(
            "context-budget-nudge",
            json.dumps({"model": "claude-opus-5-5"}),
            args=("start",),
        )
        self.assertIn("/model haiku", out)

    def test_silent_on_haiku_start(self):
        _, _, out = run_hook_io(
            "context-budget-nudge",
            json.dumps({"model": "claude-haiku-5-5"}),
            args=("start",),
        )
        self.assertEqual(out, "")

    def test_fails_open_on_missing_transcript(self):
        code, _, out = run_hook_io(
            "context-budget-nudge",
            json.dumps({"transcript_path": "/no/such.jsonl"}),
            args=("prompt",),
        )
        self.assertEqual((code, out), (0, ""))


class MeasureDedupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("measure", MEASURE)
        if spec is None or spec.loader is None:
            raise unittest.SkipTest("measure.py could not be loaded")
        cls.measure = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.measure)
        cls.tmp = tempfile.mkdtemp(prefix="measure-")
        project = os.path.join(cls.tmp, "projects", "proj")
        os.makedirs(project)
        streamed = [
            {
                "type": "assistant",
                "message": {"id": "m1", "content": [{"type": "text", "text": "hi"}]},
            },
            {
                "type": "assistant",
                "message": {
                    "id": "m1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "t1",
                            "name": "Bash",
                            "input": {"command": "cd x && grep -r foo src"},
                        }
                    ],
                },
            },
            {
                "type": "assistant",
                "message": {
                    "id": "m1",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "t1",
                            "name": "Bash",
                            "input": {"command": "cd x && grep -r foo src"},
                        }
                    ],
                },
            },
            {
                "type": "assistant",
                "message": {
                    "id": "m2",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "t2",
                            "name": "Read",
                            "input": {"file_path": "a.png"},
                        }
                    ],
                },
            },
            {
                "type": "user",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "t2",
                            "content": [
                                {"type": "text", "text": "abcd"},
                                {"type": "image"},
                            ],
                        }
                    ]
                },
            },
            {
                "type": "user",
                "message": {
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": "t2",
                            "content": [
                                {"type": "text", "text": "abcd"},
                                {"type": "image"},
                            ],
                        }
                    ]
                },
            },
        ]
        with open(os.path.join(project, "s.jsonl"), "w", encoding="utf-8") as handle:
            handle.writelines(json.dumps(line) + "\n" for line in streamed)
        cls.measure.CLAUDE_DIR = cls.tmp

    def test_streamed_tool_call_counted_once_across_lines(self):
        _, counts, _ = self.measure.tool_usage(30)
        self.assertEqual(counts["Bash"], 1)
        self.assertEqual(counts["Read"], 1)

    def test_bash_segment_after_cd_is_classified(self):
        _, _, kinds = self.measure.tool_usage(30)
        self.assertEqual(kinds["raw_grep_or_rg"], 1)

    def test_read_output_counts_text_and_images_separately(self):
        self.assertEqual(self.measure.read_output(30), (4, 1))

    def test_piped_grep_is_not_a_code_search(self):
        kinds = self.measure.classify_bash("git log | grep fix")
        self.assertEqual(kinds["raw_grep_or_rg"], 0)
        self.assertEqual(kinds["bash_total"], 1)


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
