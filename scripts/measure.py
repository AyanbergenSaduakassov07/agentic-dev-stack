#!/usr/bin/env python3
"""Reproduce the usage statistics in docs/MEASUREMENTS.md from your own local Claude Code logs.

Reads only aggregate counts from ~/.claude (no prompts, paths or file contents are printed).
Run:  python3 -I scripts/measure.py [--days 30]

Counting rules (v2, 2026-12-16):
- A tool call is counted once per tool_use block id. A streamed assistant message is written as
  several lines that share one message id, and each line can carry different content blocks, so
  deduplicating by message id drops calls. v1 did that and undercounted Bash by about 40 percent.
- A Bash command is split on &&, || and ; and each segment is classified by its first word. A pipe
  is not searched further: a grep that filters another command's output is not a code search.
- Read results are counted once per tool_use_id. Images are counted separately because they cost
  about 1,500 tokens each, not chars/4.
"""

import argparse
import collections
import glob
import json
import os
import re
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
COMMAND_SPLIT = re.compile(r"&&|\|\||;")
BASH_KINDS = {
    "rtk": "rtk_wrapped",
    "grep": "raw_grep_or_rg",
    "rg": "raw_grep_or_rg",
    "ack": "raw_grep_or_rg",
    "cat": "raw_cat_head_tail",
    "head": "raw_cat_head_tail",
    "tail": "raw_cat_head_tail",
    "less": "raw_cat_head_tail",
    "more": "raw_cat_head_tail",
    "sed": "raw_sed_awk",
    "awk": "raw_sed_awk",
    "find": "raw_find_or_ls",
    "ls": "raw_find_or_ls",
}


def transcript_paths(cutoff):
    for path in glob.glob(os.path.join(CLAUDE_DIR, "projects", "*", "*.jsonl")):
        if os.path.getmtime(path) >= cutoff:
            yield path


def iter_blocks(path, marker):
    """Yield (block) for every content block in lines that contain `marker`. Bad lines are skipped."""
    with open(path, encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            if marker not in line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            for block in (record.get("message") or {}).get("content") or []:
                if isinstance(block, dict):
                    yield block


def tool_usage(days):
    """Count tool_use blocks in transcripts modified within `days`, once per block id."""
    cutoff = time.time() - days * 86400
    counts = collections.Counter()
    bash_kinds = collections.Counter()
    seen_ids = set()
    transcripts = 0
    for path in transcript_paths(cutoff):
        transcripts += 1
        for block in iter_blocks(path, '"tool_use"'):
            if block.get("type") != "tool_use":
                continue
            block_id = block.get("id")
            if block_id in seen_ids:
                continue
            seen_ids.add(block_id)
            name = block.get("name", "?")
            counts[name] += 1
            if name == "Bash":
                bash_kinds.update(
                    classify_bash((block.get("input") or {}).get("command", ""))
                )
    return transcripts, counts, bash_kinds


def classify_bash(command):
    """Return a Counter of coarse Bash command kinds. Never returns the command text."""
    kinds = collections.Counter()
    kinds["bash_total"] += 1
    for part in COMMAND_SPLIT.split(command):
        words = part.split("|")[0].split()
        while words and "=" in words[0] and not words[0].startswith("-"):
            words = words[1:]  # leading VAR=value assignments
        if words and words[0] in BASH_KINDS:
            kinds[BASH_KINDS[words[0]]] += 1
    return kinds


def read_output(days):
    """Return (text_chars, image_results) for Read tool results, each tool_use_id counted once."""
    cutoff = time.time() - days * 86400
    read_ids = set()
    seen_results = set()
    text_chars = 0
    images = 0
    for path in transcript_paths(cutoff):
        for block in iter_blocks(path, '"tool_'):
            kind = block.get("type")
            if kind == "tool_use" and block.get("name") == "Read":
                read_ids.add(block.get("id"))
            elif kind == "tool_result" and block.get("tool_use_id") in read_ids:
                result_id = block["tool_use_id"]
                if result_id in seen_results:
                    continue
                seen_results.add(result_id)
                content = block.get("content")
                if isinstance(content, str):
                    text_chars += len(content)
                for part in content if isinstance(content, list) else []:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "image":
                        images += 1
                    else:
                        text_chars += len(part.get("text", ""))
    return text_chars, images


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


def session_cost():
    """Last cumulative row per session_id (the tracker writes running totals)."""
    if not os.path.exists(COST_FILE):
        return 0, 0.0
    last = {}
    with open(COST_FILE, encoding="utf-8") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            session = record.get("session_id")
            if session:
                last[session] = record
    total = sum(float(r.get("estimated_cost_usd") or 0) for r in last.values())
    return len(last), round(total, 2)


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

    transcripts, counts, bash_kinds = tool_usage(args.days)
    lookups, maintenance = graph_usage(counts)
    text_chars, images = read_output(args.days)
    sessions, cost = session_cost()
    inventory = config_inventory()

    print(f"window_days: {args.days}")
    print(f"transcripts: {transcripts}")
    print(f"tool_calls_total: {sum(counts.values())}")
    print(f"Read: {counts.get('Read', 0)}")
    print(f"Read_output_chars: {text_chars}")
    print(f"Read_output_tokens_est: {text_chars // 4}")
    print(f"Read_image_results: {images}")
    print(f"Grep_native: {counts.get('Grep', 0)}")
    print(f"Bash: {counts.get('Bash', 0)}")
    for kind in (
        "rtk_wrapped",
        "raw_grep_or_rg",
        "raw_cat_head_tail",
        "raw_sed_awk",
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
