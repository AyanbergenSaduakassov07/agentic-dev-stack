#!/usr/bin/env python3
"""Print the latest Codex rate-limit snapshot and exit 1 when the weekly window is at or over the threshold.

Usage: python3 -I codex-quota.py [threshold_percent]   (default 80)
Reads ~/.codex/sessions/**/*.jsonl, newest file first; the newest rate_limits record wins.
"""

import glob
import json
import os
import sys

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
                if limits:
                    found = (record.get("timestamp"), limits)
        if found:
            return found
    return None, None


def main():
    stamp, limits = latest_rate_limits()
    if limits is None:
        print("codex-quota: no rate_limits found under ~/.codex/sessions")
        return 2
    weekly = float((limits.get("secondary") or {}).get("used_percent", 0))
    fives = float((limits.get("primary") or {}).get("used_percent", 0))
    print(
        f"as_of={stamp} weekly_used={weekly:.0f}% five_hour_used={fives:.0f}% threshold={THRESHOLD:.0f}%"
    )
    if weekly >= THRESHOLD:
        print("verdict: over threshold, implement with Sonnet instead of Codex")
        return 1
    print("verdict: under threshold, Codex dispatch allowed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
