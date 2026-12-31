"""Runs codex-quota.py as a subprocess against a fake HOME, the way the review gate calls it.

Run: python3 -m unittest discover -s tests -v
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "codex-quota.py")
ALLOW, OVER, NO_DATA = 0, 1, 2


def record(weekly, five_hour):
    limits = {
        "primary": {"used_percent": five_hour},
        "secondary": {"used_percent": weekly},
    }
    line = {"timestamp": "2026-12-31T10:00:00Z", "payload": {"rate_limits": limits}}
    return json.dumps(line) + "\n"


class CodexQuotaGate(unittest.TestCase):
    def run_gate(self, body):
        with tempfile.TemporaryDirectory() as home:
            sessions = os.path.join(home, ".codex", "sessions", "2026", "12", "31")
            os.makedirs(sessions)
            if body is not None:
                with open(
                    os.path.join(sessions, "rollout.jsonl"), "w", encoding="utf-8"
                ) as f:
                    f.write(body)
            env = {**os.environ, "HOME": home}
            done = subprocess.run(
                [sys.executable, "-I", SCRIPT],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            return done.returncode, done.stdout

    def test_five_hour_window_at_100_blocks(self):
        code, out = self.run_gate(record(weekly=31, five_hour=100))
        self.assertEqual(code, OVER, out)

    def test_weekly_window_over_threshold_blocks(self):
        code, out = self.run_gate(record(weekly=85, five_hour=10))
        self.assertEqual(code, OVER, out)

    def test_both_windows_under_threshold_allows(self):
        code, out = self.run_gate(record(weekly=31, five_hour=10))
        self.assertEqual(code, ALLOW, out)

    def test_no_sessions_is_no_data(self):
        code, out = self.run_gate(None)
        self.assertEqual(code, NO_DATA, out)

    def test_missing_window_is_no_data_not_allowed(self):
        partial = (
            json.dumps({"payload": {"rate_limits": {"secondary": {"used_percent": 5}}}})
            + "\n"
        )
        code, out = self.run_gate(partial)
        self.assertEqual(code, NO_DATA, out)

    def test_expired_window_no_longer_blocks(self):
        line = json.loads(record(weekly=31, five_hour=100))
        line["payload"]["rate_limits"]["primary"]["resets_at"] = 1
        code, out = self.run_gate(json.dumps(line) + "\n")
        self.assertEqual(code, ALLOW, out)

    def test_null_window_falls_back_to_earlier_complete_record(self):
        broken = {"payload": {"rate_limits": {"primary": None, "secondary": None}}}
        body = record(weekly=85, five_hour=10) + json.dumps(broken) + "\n"
        code, out = self.run_gate(body)
        self.assertEqual(code, OVER, out)


if __name__ == "__main__":
    unittest.main()
