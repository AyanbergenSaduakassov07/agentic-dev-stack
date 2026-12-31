#!/usr/bin/env python3
"""Print the latest Codex rate-limit snapshot and gate Codex dispatch on both windows.

Exit 0: both the weekly and the five-hour window are under the threshold (dispatch allowed).
Exit 1: either window is at or over the threshold (implement with Sonnet instead).
Exit 2: no complete rate_limits record found. Callers must treat 2 as a block, not as allowed.

Usage: python3 -I codex-quota.py [threshold_percent]   (default 80)
Reads ~/.codex/sessions/**/*.jsonl, newest file first; the newest complete rate_limits record wins.
A window whose resets_at has passed counts as unused: a blocked gate writes no newer record.
"""

import glob
import json
import os
import sys
import time

THRESHOLD = float(sys.argv[1]) if len(sys.argv) > 1 else 80.0
SESSIONS = os.path.expanduser("~/.codex/sessions")


def latest_rate_limits():
    files = glob.glob(os.path.join(SESSIONS, "**", "*.jsonl"), recursive=True)
    for path in sorted(files, key=os.path.getmtime, reverse=True):
        found = None
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if "rate_limits" not in line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                payload = record.get("payload") or {}
                limits = payload.get("rate_limits")
                if limits and all(
                    isinstance(limits.get(k), dict) for k in ("primary", "secondary")
                ):
                    found = (record.get("timestamp"), limits)
        if found:
            return found
    return None, None


def used_percent(window):
    resets_at = window.get("resets_at")
    if resets_at and float(resets_at) <= time.time():
        return 0.0
    return float(window.get("used_percent", 100))


def main():
    stamp, limits = latest_rate_limits()
    if limits is None:
        print(
            "codex-quota: no complete rate_limits record under ~/.codex/sessions; treat as BLOCKED"
        )
        return 2
    weekly = used_percent(limits["secondary"])
    fives = used_percent(limits["primary"])
    print(
        f"as_of={stamp} weekly_used={weekly:.0f}% five_hour_used={fives:.0f}% threshold={THRESHOLD:.0f}%"
    )
    if weekly >= THRESHOLD or fives >= THRESHOLD:
        print(
            "verdict: over threshold on at least one window, implement with Sonnet instead of Codex"
        )
        return 1
    print("verdict: under threshold on both windows, Codex dispatch allowed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
