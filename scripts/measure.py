#!/usr/bin/env python3
"""Reproduce the usage statistics in docs/MEASUREMENTS.md from your own local Claude Code logs.

Reads only aggregate counts from ~/.claude (no prompts, paths or file contents are printed).
Run:  python3 -I scripts/measure.py [--days 30]
"""

import argparse
import collections
import datetime
import glob
import json
import os
import time

CLAUDE_DIR = os.path.expanduser("~/.claude")
COST_FILE = os.path.join(CLAUDE_DIR, "metrics", "costs.jsonl")
GRAPH_PREFIX = "mcp__codebase-memory-mcp__"
GRAPH_LOOKUPS = {
    "search_graph",
    "get_code_snippet",
    "trace_path",
    "query_graph",
    "get_architecture",
}
GRAPH_MAINTENANCE = {
    "index_repository",
    "index_status",
    "delete_project",
    "list_projects",
    "check_index_coverage",
}


def epoch(record):
    """Seconds since the epoch for a log record, or 0.0 when it has no usable timestamp."""
    try:
        stamp = str(record.get("timestamp")).replace("Z", "+00:00")
        return datetime.datetime.fromisoformat(stamp).timestamp()
    except ValueError:
        return 0.0


def transcript_records(cutoff):
    """Yield (path, record) for tool records stamped at or after `cutoff`."""
    for path in glob.glob(os.path.join(CLAUDE_DIR, "projects", "*", "*.jsonl")):
        # A file untouched since the cutoff cannot hold newer records.
        if os.path.getmtime(path) < cutoff:
            continue
        with open(path, encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                if '"tool_use"' not in line and '"tool_result"' not in line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if epoch(record) >= cutoff:
                    yield path, record


def tool_usage(cutoff):
    """Count tool_use blocks since `cutoff`, deduplicated by tool_use id."""
    counts = collections.Counter()
    bash_kinds = collections.Counter()
    seen = set()
    transcripts = set()
    for path, record in transcript_records(cutoff):
        transcripts.add(path)
        for block in (record.get("message") or {}).get("content") or []:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            if block.get("id") in seen:
                continue
            seen.add(block.get("id"))
            name = block.get("name", "?")
            counts[name] += 1
            if name == "Bash":
                bash_kinds.update(
                    classify_bash((block.get("input") or {}).get("command", ""))
                )
    return len(transcripts), counts, bash_kinds


def classify_bash(command):
    """Return a Counter of coarse Bash command kinds. Never returns the command text."""
    kinds = collections.Counter()
    words = command.strip().split()
    first = words[0] if words else ""
    kinds["bash_total"] += 1
    if first == "rtk" or command.startswith("rtk "):
        kinds["rtk_wrapped"] += 1
    if first in ("grep", "rg", "ack"):
        kinds["raw_grep_or_rg"] += 1
    if first in ("cat", "head", "tail"):
        kinds["raw_cat_head_tail"] += 1
    if first in ("find", "ls"):
        kinds["raw_find_or_ls"] += 1
    return kinds


def read_output_bytes(cutoff):
    """Sum the characters returned by Read tool results (bytes approximate tokens at ~4 chars each)."""
    read_ids = set()
    total_chars = 0
    seen_results = set()
    for _, record in transcript_records(cutoff):
        for block in (record.get("message") or {}).get("content") or []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and block.get("name") == "Read":
                read_ids.add(block.get("id"))
            elif (
                block.get("type") == "tool_result"
                and block.get("tool_use_id") in read_ids
            ):
                if block["tool_use_id"] in seen_results:
                    continue
                seen_results.add(block["tool_use_id"])
                content = block.get("content")
                if isinstance(content, list):
                    total_chars += sum(
                        len(part.get("text", ""))
                        for part in content
                        if isinstance(part, dict)
                    )
                elif isinstance(content, str):
                    total_chars += len(content)
    return total_chars


def graph_usage(counts):
    lookups = maintenance = 0
    for name, value in counts.items():
        if not name.startswith(GRAPH_PREFIX):
            continue
        tool = name[len(GRAPH_PREFIX) :]
        if tool in GRAPH_LOOKUPS:
            lookups += value
        elif tool in GRAPH_MAINTENANCE:
            maintenance += value
    return lookups, maintenance


def session_cost(cutoff):
    """Spend since `cutoff`. Rows are running totals per session, so subtract the earlier total."""
    if not os.path.exists(COST_FILE):
        return 0, 0.0
    before, within = {}, {}
    with open(COST_FILE, encoding="utf-8") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            session = record.get("session_id")
            if session:
                target = within if epoch(record) >= cutoff else before
                target[session] = float(record.get("estimated_cost_usd") or 0)
    total = sum(cost - before.get(session, 0.0) for session, cost in within.items())
    return len(within), round(total, 2)


def config_inventory():
    """Count configured components without printing their names or contents."""

    def count(pattern):
        return len(glob.glob(os.path.join(CLAUDE_DIR, pattern)))

    return {
        "skills": count("skills/*"),
        "agents": count("agents/*.md"),
        "commands": count("commands/*.md"),
        "hook_scripts": count("hooks/*"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=30)
    args = parser.parse_args()

    cutoff = time.time() - args.days * 86400
    transcripts, counts, bash_kinds = tool_usage(cutoff)
    lookups, maintenance = graph_usage(counts)
    sessions, cost = session_cost(cutoff)
    inventory = config_inventory()

    print(f"window_days: {args.days}")
    print(f"transcripts: {transcripts}")
    print(f"tool_calls_total: {sum(counts.values())}")
    print(f"Read: {counts.get('Read', 0)}")
    read_chars = read_output_bytes(cutoff)
    print(f"Read_output_chars: {read_chars}")
    print(f"Read_output_tokens_est: {read_chars // 4}")
    print(f"Grep_native: {counts.get('Grep', 0)}")
    print(f"Bash: {counts.get('Bash', 0)}")
    for kind in (
        "rtk_wrapped",
        "raw_grep_or_rg",
        "raw_cat_head_tail",
        "raw_find_or_ls",
    ):
        print(f"  Bash_{kind}: {bash_kinds.get(kind, 0)}")
    print(f"codebase_memory_lookups: {lookups}")
    print(f"codebase_memory_maintenance: {maintenance}")
    print(
        f"gbrain_calls: {sum(v for k, v in counts.items() if k.startswith('mcp__gbrain__'))}"
    )
    print(f"cost_sessions: {sessions}")
    print(f"cost_usd_last_row_per_session: {cost}")
    for key, value in inventory.items():
        print(f"config_{key}: {value}")


if __name__ == "__main__":
    main()
