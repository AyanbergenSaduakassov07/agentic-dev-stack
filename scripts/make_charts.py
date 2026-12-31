"""Render the README charts as SVG from a pinned measurement snapshot.

Input: a snapshot file of `key: value` lines (the output of scripts/measure.py,
plus the budget lines from scripts/context-budget.sh). Output: SVG files in
assets/. Standard library only, so the charts rebuild on any machine.

Usage:
    python3 -I scripts/make_charts.py docs/snapshot-2026-12-16.txt [assets_dir]

Every number drawn here is either measured (copied from the snapshot) or a
model estimate computed by the formulas in docs/COMPARISON.md. The chart labels
say which is which.
"""

from __future__ import annotations

import os
import sys
from xml.sax.saxutils import escape

# One editorial system shared with make_diagrams.py: paper, ink, one accent.
PALETTE = {
    "bg": "#f4f1ea",
    "card": "#fbfaf6",
    "fg": "#17150f",
    "muted": "#6e685c",
    "grid": "#cfc8b8",
    "measured": "#17150f",
    "estimate": "#b7ab94",
    "graph": "#2b4c7e",
    "raw": "#c2410c",
    "limit": "#c2410c",
}
FONT = "font-family='Helvetica Neue,Inter,Arial,sans-serif'"
# Fraction of Read tokens the graph could save per redirected Read (cited: ~10x lower cost).
GRAPH_REDUCTION = 0.90
SHARE_STEPS = (0.25, 0.50, 1.00)
REQUIRED_KEYS = (
    "Read",
    "Read_output_tokens_est",
    "Bash",
    "Bash_rtk_wrapped",
    "Bash_raw_grep_or_rg",
    "Bash_raw_cat_head_tail",
    "Bash_raw_find_or_ls",
    "codebase_memory_lookups",
    "codebase_memory_maintenance",
    "cost_sessions",
    "cost_usd_last_row_per_session",
    "budget_claude_bytes",
    "budget_codex_bytes",
    "budget_limit_bytes",
)


def parse_snapshot(text: str) -> dict[str, float]:
    """Parse `key: value` lines. Non-numeric lines are skipped."""
    values: dict[str, float] = {}
    for line in text.splitlines():
        key, sep, raw = line.partition(":")
        if not sep:
            continue
        try:
            values[key.strip()] = float(raw.strip())
        except ValueError:
            continue
    missing = [key for key in REQUIRED_KEYS if key not in values]
    if missing:
        raise KeyError(f"snapshot is missing: {', '.join(missing)}")
    return values


def derive(v: dict[str, float]) -> dict[str, float]:
    """Compute the chart inputs. Estimates follow docs/COMPARISON.md."""
    tokens = v["Read_output_tokens_est"]
    raw_bash = (
        v["Bash_raw_grep_or_rg"]
        + v["Bash_raw_cat_head_tail"]
        + v["Bash_raw_find_or_ls"]
    )
    return {
        "read_tokens": tokens,
        "other_bash": v["Bash"] - v["Bash_rtk_wrapped"] - raw_bash,
        "raw_bash": raw_bash,
        "rtk_bash": v["Bash_rtk_wrapped"],
        "reads": v["Read"],
        "graph_lookups": v["codebase_memory_lookups"],
        "graph_maintenance": v["codebase_memory_maintenance"],
        "cost_per_session": v["cost_usd_last_row_per_session"] / v["cost_sessions"],
        **{
            f"saved_{int(share * 100)}": round(tokens * GRAPH_REDUCTION * share)
            for share in SHARE_STEPS
        },
    }


def _text(x, y, s, size=14, fill=None, weight=400, anchor="start"):
    return (
        f"<text x='{x}' y='{y}' {FONT} font-size='{size}' font-weight='{weight}' "
        f"fill='{fill or PALETTE['fg']}' text-anchor='{anchor}'>{escape(s)}</text>"
    )


def _doc(width, height, parts, label):
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
        f"viewBox='0 0 {width} {height}' role='img' aria-label='{escape(label)}'>"
        f"<rect width='100%' height='100%' rx='14' fill='{PALETTE['bg']}'/>"
        + "".join(parts)
        + "</svg>\n"
    )


def hbar_chart(title, subtitle, rows, label, vmax=None, limit=None, width=900):
    """Horizontal bars. rows: (name, value, color, tag). Optional limit line."""
    row_h, top, left = 58, 92, 300
    bar_room = width - left - 190
    scale_max = vmax or max(r[1] for r in rows)
    height = top + row_h * len(rows) + 24
    parts = [
        _text(24, 40, title, size=22, weight=700),
        _text(24, 66, subtitle, size=13, fill=PALETTE["muted"]),
    ]
    for i, (name, value, color, tag) in enumerate(rows):
        y = top + i * row_h
        bar = max(3.0, bar_room * value / scale_max)
        parts += [
            _text(24, y + 22, name, size=15, weight=600),
            _text(24, y + 40, tag, size=12, fill=PALETTE["muted"]),
            f"<rect x='{left}' y='{y + 8}' width='{bar:.1f}' height='24' rx='5' fill='{color}'/>",
            _text(left + bar + 10, y + 26, f"{value:,.0f}", size=14, weight=600),
        ]
    if limit:
        x = left + bar_room * limit / scale_max
        parts.append(
            f"<line x1='{x:.1f}' y1='{top - 8}' x2='{x:.1f}' y2='{height - 30}' "
            f"stroke='{PALETTE['limit']}' stroke-width='2' stroke-dasharray='6 5'/>"
        )
        parts.append(
            _text(
                x + 6, top - 12, f"limit {limit:,.0f}", size=12, fill=PALETTE["limit"]
            )
        )
    return _doc(width, height, parts, label)


def column_chart(title, subtitle, cols, label, width=900, height=420):
    """Vertical columns. cols: (name, value, color, tag)."""
    base, top, left = height - 80, 100, 60
    plot_h = base - top
    vmax = max(c[1] for c in cols)
    slot = (width - left - 40) / len(cols)
    bar_w = slot * 0.56
    parts = [
        _text(24, 40, title, size=22, weight=700),
        _text(24, 66, subtitle, size=13, fill=PALETTE["muted"]),
        f"<line x1='{left}' y1='{base}' x2='{width - 30}' y2='{base}' stroke='{PALETTE['grid']}'/>",
    ]
    for i, (name, value, color, tag) in enumerate(cols):
        h = max(3.0, plot_h * value / vmax)
        x = left + slot * i + (slot - bar_w) / 2
        y = base - h
        parts += [
            f"<rect x='{x:.1f}' y='{y:.1f}' width='{bar_w:.1f}' height='{h:.1f}' rx='6' fill='{color}'/>",
            _text(
                x + bar_w / 2,
                y - 10,
                f"{value:,.0f}",
                size=14,
                weight=700,
                anchor="middle",
            ),
            _text(x + bar_w / 2, base + 22, name, size=13, weight=600, anchor="middle"),
            _text(
                x + bar_w / 2,
                base + 40,
                tag,
                size=11,
                fill=PALETTE["muted"],
                anchor="middle",
            ),
        ]
    return _doc(width, height, parts, label)


def hero(
    d: dict[str, float], v: dict[str, float], label="agentic-dev-stack at a glance"
):
    """Summary banner with four headline tiles. Measured tiles are green, estimates amber."""
    tiles = [
        (
            f"{d['read_tokens'] / 1000:,.0f}K",
            "Read tokens, 30 days",
            "measured",
            PALETTE["measured"],
        ),
        (
            f"{d['graph_lookups']:,.0f}",
            "graph symbol lookups",
            "measured",
            PALETTE["graph"],
        ),
        (
            f"{d['saved_100'] / 1000:,.0f}K",
            "graph ceiling, tokens",
            "model estimate",
            PALETTE["estimate"],
        ),
        (
            f"${d['cost_per_session']:,.2f}",
            "average cost per session",
            "measured",
            PALETTE["measured"],
        ),
    ]
    parts = [
        _text(32, 56, "agentic-dev-stack", size=30, weight=700),
        _text(
            32,
            86,
            "Claude Code + Codex as one orchestrated team, measured on real work",
            size=15,
            fill=PALETTE["muted"],
        ),
    ]
    tile_w = (960 - 64 - 3 * 18) / 4
    for i, (big, small, tag, color) in enumerate(tiles):
        x = 32 + i * (tile_w + 18)
        parts += [
            f"<rect x='{x:.1f}' y='118' width='{tile_w:.1f}' height='160' rx='2' fill='{PALETTE['card']}' stroke='{PALETTE['grid']}'/>",
            f"<rect x='{x:.1f}' y='118' width='6' height='160' rx='3' fill='{color}'/>",
            _text(x + 24, 180, big, size=40, weight=700, fill=color),
            _text(x + 24, 218, small, size=14, fill=PALETTE["fg"]),
            _text(x + 24, 254, tag, size=12, fill=PALETTE["muted"]),
        ]
    footer = (
        f"Snapshot: {v['Read']:,.0f} Read, {v['Bash']:,.0f} Bash, "
        f"{v['cost_sessions']:,.0f} sessions. Formulas: docs/COMPARISON.md"
    )
    parts.append(_text(32, 306, footer, size=12, fill=PALETTE["muted"]))
    return _doc(960, 320, parts, label)


def build(snapshot_path: str, out_dir: str) -> list[str]:
    with open(snapshot_path, encoding="utf-8") as handle:
        v = parse_snapshot(handle.read())
    d = derive(v)
    os.makedirs(out_dir, exist_ok=True)

    outputs = {
        "hero.svg": hero(d, v),
        "tool-calls.svg": hbar_chart(
            "Where the tool calls went",
            "Measured, 30 days, deduplicated by message id. Graph lookups are the thin bar at the bottom.",
            [
                (
                    "Other Bash",
                    d["other_bash"],
                    PALETTE["muted"],
                    "all Bash not listed below",
                ),
                (
                    "Raw grep / cat / find",
                    d["raw_bash"],
                    PALETTE["raw"],
                    "search and reads run through Bash",
                ),
                (
                    "Read (native)",
                    d["reads"],
                    PALETTE["measured"],
                    "whole-file and ranged reads",
                ),
                (
                    "RTK-wrapped Bash",
                    d["rtk_bash"],
                    PALETTE["graph"],
                    "condensed shell output",
                ),
                (
                    "Graph index maintenance",
                    d["graph_maintenance"],
                    PALETTE["estimate"],
                    "index_repository, index_status and related",
                ),
                (
                    "Graph symbol lookups",
                    d["graph_lookups"],
                    PALETTE["graph"],
                    "search_graph, get_code_snippet, trace_path",
                ),
            ],
            label="Bar chart of tool calls by class, measured over 30 days",
        ),
        "read-tokens.svg": column_chart(
            "Read tokens, measured and the graph ceiling",
            "Measured Read output, then model estimates at three redirect shares (formulas: docs/COMPARISON.md)",
            [
                ("Measured", d["read_tokens"], PALETTE["measured"], "all Read output"),
                ("f = 25%", d["saved_25"], PALETTE["estimate"], "model estimate"),
                ("f = 50%", d["saved_50"], PALETTE["estimate"], "model estimate"),
                (
                    "f = 100%",
                    d["saved_100"],
                    PALETTE["estimate"],
                    "ceiling, every Read redirected",
                ),
            ],
            label="Column chart of measured Read tokens and estimated savings at three shares",
        ),
        "budget.svg": hbar_chart(
            "Always-on instruction budget",
            "Measured bytes of instructions loaded every session. The gate fails above the dashed line.",
            [
                (
                    "Claude Code",
                    v["budget_claude_bytes"],
                    PALETTE["measured"],
                    "CLAUDE.md, core rules, RTK, rules/",
                ),
                (
                    "Codex",
                    v["budget_codex_bytes"],
                    PALETTE["graph"],
                    "AGENTS.md generated from the same rules",
                ),
            ],
            label="Bar chart of always-on instruction bytes against the 15 KB limit",
            vmax=v["budget_limit_bytes"],
            limit=v["budget_limit_bytes"],
        ),
    }
    written = []
    for name, svg in outputs.items():
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(svg)
        written.append(path)
    return written


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print("usage: make_charts.py SNAPSHOT [OUT_DIR]", file=sys.stderr)
        return 2
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    out_dir = argv[2] if len(argv) > 2 else os.path.join(root, "assets")
    for path in build(argv[1], out_dir):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
