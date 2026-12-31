"""Render the README figures as SVG. Standard library only.

Six figures in assets/: orca-layout, hook-pipeline, routing, memory-flow,
skills-map, two-agent-flow. Output is deterministic: rebuilding the figures
never changes a file unless this script changes.

Design system (shared with make_charts.py): paper background, ink text and
strokes, one accent colour reserved for gates and open items, hairline rules,
mono labels for metadata. No gradients, shadows or decorative glyphs.

Usage:
    python3 -I scripts/make_diagrams.py [assets_dir]

Numbers shown in the figures (tiers, thresholds, timeouts) come from
docs/ROUTING.md and docs/ARCHITECTURE.md. Change those first, then this file.
"""

from __future__ import annotations

import math
import os
import sys
from itertools import pairwise
from xml.sax.saxutils import escape

PAPER = "#f4f1ea"
CARD = "#fbfaf6"
INK = "#17150f"
MUTED = "#6e685c"
RULE = "#cfc8b8"
ACCENT = "#c2410c"
SANS = "font-family='Helvetica Neue,Inter,Arial,sans-serif'"
MONO = "font-family='SF Mono,ui-monospace,Menlo,Consolas,monospace'"


class Figure:
    """Collects SVG parts for one figure. Coordinates are in user units."""

    def __init__(self, width: int, height: int, number: str, title: str) -> None:
        self.width = width
        self.height = height
        self.title = title
        self.parts: list[str] = []
        self.parts.append(
            self._text(32, 40, f"FIG. {number}", MONO, 11, MUTED, "start", 400, 0.08)
        )
        self.parts.append(self._text(32, 68, title, SANS, 20, INK, "start", 600))
        self.parts.append(
            f"<line x1='32' y1='84' x2='{width - 32}' y2='84' stroke='{INK}' stroke-width='1'/>"
        )

    @staticmethod
    def _text(
        x, y, value, font, size, color, anchor="start", weight=400, spacing=0.0
    ) -> str:
        track = f" letter-spacing='{spacing}em'" if spacing else ""
        return (
            f"<text x='{x}' y='{y}' text-anchor='{anchor}' fill='{color}' font-size='{size}' "
            f"font-weight='{weight}'{track} {font}>{escape(value)}</text>"
        )

    def node(self, x, y, w, h, name, lines=(), accent=False) -> None:
        self.parts.append(
            f"<rect x='{x}' y='{y}' width='{w}' height='{h}' fill='{CARD}' stroke='{INK}' stroke-width='1'/>"
        )
        if accent:
            self.parts.append(
                f"<rect x='{x}' y='{y}' width='3' height='{h}' fill='{ACCENT}'/>"
            )
        left = x + 16
        self.parts.append(self._text(left, y + 26, name, SANS, 14, INK, "start", 600))
        for i, line in enumerate(lines):
            if line:
                self.parts.append(
                    self._text(left, y + 48 + i * 17, line, MONO, 11, MUTED)
                )

    def path(self, points, accent=False, dashed=False, label=None, arrow=True) -> None:
        color = ACCENT if accent else INK
        d = " ".join(f"{x},{y}" for x, y in points)
        dash = " stroke-dasharray='4 3'" if dashed else ""
        marker = (
            f" marker-end='url(#{'arr-accent' if accent else 'arr'})'" if arrow else ""
        )
        self.parts.append(
            f"<polyline points='{d}' fill='none' stroke='{color}' stroke-width='1.2'{dash}{marker}/>"
        )
        if label:
            self._label(points, label, color)

    def _label(self, points, label, color) -> None:
        best = max(pairwise(points), key=lambda seg: math.dist(*seg))
        (x1, y1), (x2, y2) = best
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        if y1 == y2:
            self.parts.append(
                self._text(
                    mx, my - 8, label.upper(), MONO, 10, color, "middle", 400, 0.06
                )
            )
        else:
            self.parts.append(
                self._text(
                    mx + 8, my + 4, label.upper(), MONO, 10, color, "start", 400, 0.06
                )
            )

    def rule(self, x1, y1, x2, y2, color=RULE) -> None:
        self.parts.append(
            f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{color}' stroke-width='1'/>"
        )

    def label(self, x, y, value, color=MUTED) -> None:
        self.parts.append(
            self._text(x, y, value.upper(), MONO, 10, color, "start", 400, 0.08)
        )

    def line(self, x, y, value, color=INK, size=13) -> None:
        self.parts.append(self._text(x, y, value, SANS, size, color))

    def footer(self, value) -> None:
        self.parts.append(self._text(32, self.height - 22, value, MONO, 11, MUTED))

    def render(self) -> str:
        defs = (
            "<defs>"
            "<marker id='arr' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='6' markerHeight='6' orient='auto'>"
            f"<path d='M0,0 L10,5 L0,10 z' fill='{INK}'/></marker>"
            "<marker id='arr-accent' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='6' markerHeight='6' orient='auto'>"
            f"<path d='M0,0 L10,5 L0,10 z' fill='{ACCENT}'/></marker>"
            "</defs>"
        )
        head = (
            f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {self.width} {self.height}' "
            f"width='{self.width}' height='{self.height}' role='img' aria-labelledby='t'>"
            f"<title id='t'>{escape(self.title)}</title>{defs}"
            f"<rect width='100%' height='100%' fill='{PAPER}'/>"
        )
        return head + "".join(self.parts) + "</svg>\n"


def orca_layout() -> str:
    f = Figure(1000, 400, "01", "Orca workspace: sessions, worktrees, services")
    f.label(32, 110, "Repos")
    f.label(292, 110, "Agent sessions")
    f.label(732, 110, "Services")
    f.node(
        32,
        124,
        220,
        110,
        "Worktrees",
        ["one per task", "branch agent/<task>", "folder contexts"],
    )
    f.node(32, 254, 220, 90, "Terminals", ["orca terminal read, wait, send"])
    f.node(
        292,
        124,
        400,
        120,
        "Claude Code",
        [
            "opusplan: Opus plans, Sonnet executes",
            "hooks and gates on every tool call",
            "GBrain recall on session start",
        ],
    )
    f.node(
        292,
        264,
        400,
        100,
        "Codex worker",
        [
            "spawned from orca-cli",
            "gated by codex-quota.py",
            "reviewed by Claude, never itself",
        ],
    )
    f.node(732, 124, 236, 80, "GBrain", ["credential in Orca settings"])
    f.node(732, 224, 236, 70, "codebase-memory", ["index per project"])
    f.node(732, 314, 236, 60, "exa and figma", ["sign-in pending in Orca"], accent=True)
    f.path([(252, 179), (292, 179)])
    f.path([(252, 299), (292, 299)])
    f.path([(692, 164), (732, 164)])
    f.path([(692, 206), (712, 206), (712, 259), (732, 259)])
    f.path([(692, 344), (732, 344)], accent=True)
    f.footer(
        "Orca is the workspace. Rules and memory sit outside it, so switching a surface changes nothing."
    )
    return f.render()


def hook_pipeline() -> str:
    f = Figure(1000, 360, "02", "Hook pipeline around every tool call")
    f.node(32, 120, 150, 120, "Tool call", ["Bash, Read,", "Grep, Agent"])
    f.node(
        226,
        120,
        300,
        120,
        "PreToolUse gates",
        [
            "destructive-guard · Bash",
            "agent-model-gate · Agent",
            "cbm-symbol-gate · Grep",
            "cbm-read-gate · Read",
        ],
        accent=True,
    )
    f.node(560, 120, 150, 120, "Tool runs", ["RTK condenses", "shell output"])
    f.node(744, 120, 224, 120, "PostToolUse", ["ruff-py lints", "Python writes"])
    f.path([(182, 180), (226, 180)])
    f.path([(526, 180), (560, 180)], label="pass")
    f.path([(710, 180), (744, 180)])
    f.label(226, 110, "Before")
    f.label(744, 110, "After")
    f.node(
        32,
        262,
        936,
        56,
        "Around every turn: session and prompt hooks",
        ["gbrain-hook-safe.sh · inner timeouts 4 / 2 / 4 s under outer 5 / 3 / 5 s"],
    )
    f.footer(
        "A guard exits 2 to block the call. A parse or runtime error exits 0, so a broken hook never stops work."
    )
    return f.render()


def routing() -> str:
    f = Figure(1000, 352, "03", "Model tiers, gates and escalation")
    f.node(32, 110, 216, 130, "Plan", ["planner, architect", "model: Opus"])
    f.node(
        272,
        110,
        216,
        130,
        "Implement",
        ["bounded spec, one test", "model: Codex or Sonnet"],
    )
    f.node(512, 110, 216, 130, "Search", ["graph scout, docs, git", "model: Haiku"])
    f.node(
        752,
        110,
        216,
        130,
        "Review",
        ["code-reviewer", "once per finished module", "model: Opus"],
        accent=True,
    )
    f.rule(32, 262, 968, 262)
    f.rule(32, 318, 968, 318)
    f.rule(333, 262, 333, 318)
    f.rule(666, 262, 666, 318)
    f.label(46, 282, "Quota gate", ACCENT)
    f.line(46, 304, "weekly or 5 h window at 80%: Sonnet builds", size=12)
    f.label(347, 282, "Escalation")
    f.line(347, 304, "two failed attempts: move up one tier", size=12)
    f.label(680, 282, "Review fallback")
    f.line(680, 304, "Opus unavailable: Codex reviews, never itself", size=12)
    f.footer("Opus reviews once per finished module, after tests pass, before commit.")
    return f.render()


def memory_flow() -> str:
    f = Figure(1000, 410, "04", "Memory: one store, four clients, one mirror")
    names = ["Claude Code", "Codex CLI", "OpenCode", "Orca sessions"]
    for i, name in enumerate(names):
        f.node(32, 124 + i * 68, 200, 50, name)
    f.node(
        300,
        150,
        260,
        170,
        "GBrain serve",
        [
            "127.0.0.1:3131 · launchd",
            "one page per project",
            "decisions: append_page",
            "facts: remember",
            "secrets: never stored",
        ],
        accent=True,
    )
    f.node(680, 124, 288, 64, "Keychain", ["one token per client, via launchd"])
    f.node(680, 224, 288, 64, "codebase-memory", ["code graph, index only"])
    f.node(680, 324, 288, 64, "Obsidian mirror", ["read-only, rebuilt at session end"])
    for i in range(4):
        y = 149 + i * 68
        f.path([(232, y), (266, y)], arrow=False)
    f.path([(266, 149), (266, 353)], arrow=False)
    f.path([(266, 235), (300, 235)])
    f.path([(680, 156), (560, 156)], dashed=True, label="auth")
    f.path(
        [(560, 300), (620, 300), (620, 356), (680, 356)],
        dashed=True,
        label="brain_sync",
    )
    f.footer(
        "codebase-memory is a separate store and does not feed GBrain. Secrets stay in the Keychain."
    )
    return f.render()


def skills_map() -> str:
    f = Figure(1000, 360, "05", "Skill activation: what the model sees")
    columns = [
        (
            32,
            "Live · listed to the model",
            INK,
            [
                "AI engineering and applied AI",
                "Deep tech and forward-deployed work",
                "Coding: Python, TypeScript, React",
                "Workflow: grill, TDD, diagnose, checkpoint",
                "Review, verification, security",
            ],
        ),
        (
            352,
            "/name only · hidden",
            MUTED,
            [
                "Writing and Office documents",
                "Personal document tools",
                "Dataviz, widgets, Obsidian",
                "Cowork plugin authoring",
                "ui-ux-pro-max, Figma (paused)",
            ],
        ),
        (
            672,
            "Off · disabled",
            MUTED,
            ["Dead-weight skill packs", "Kept only to restore later"],
        ),
    ]
    for x, heading, color, rows in columns:
        f.label(x, 112, heading, color)
        f.rule(x, 124, x + 296, 124, INK)
        for i, row in enumerate(rows):
            top = 124 + i * 36
            f.rule(x, top, x + 296, top)
            accent = row.startswith("ui-ux")
            f.line(x, top + 23, row, ACCENT if accent else INK, 14)
    f.footer(
        "skillOverrides in settings.json: 76 user-invocable-only, 29 off; 33 skill directories installed."
    )
    return f.render()


def two_agent_flow() -> str:
    f = Figure(
        1000, 380, "06", "Two agents, one rulebook: implement, review, integrate"
    )
    f.node(
        32,
        116,
        200,
        216,
        "Task spec",
        [
            "files to touch",
            "expected behavior",
            "one runnable test",
            "",
            "handoff.md, 60 lines max",
        ],
    )
    f.node(290, 116, 220, 90, "Claude implements", ["Sonnet, own worktree"])
    f.node(290, 242, 220, 90, "Codex implements", ["when the quota gate allows"])
    f.node(596, 116, 190, 90, "Opus reviews", ["after tests pass"])
    f.node(596, 242, 190, 90, "Claude reviews Codex", ["a different agent"])
    f.node(
        818,
        164,
        150,
        130,
        "Integrator",
        ["one agent/* branch", "at a time, then", "tests rerun"],
        accent=True,
    )
    f.path([(232, 161), (290, 161)])
    f.path([(232, 287), (290, 287)])
    f.path([(510, 161), (596, 161)])
    f.path([(510, 287), (596, 287)])
    f.path([(786, 161), (802, 161), (802, 229), (818, 229)])
    f.path([(786, 287), (802, 287), (802, 229), (818, 229)])
    f.footer(
        "Both lanes take the same spec. Each task has its own agent/* worktree. Nobody reviews their own output."
    )
    return f.render()


DIAGRAMS = {
    "orca-layout.svg": orca_layout,
    "hook-pipeline.svg": hook_pipeline,
    "routing.svg": routing,
    "memory-flow.svg": memory_flow,
    "skills-map.svg": skills_map,
    "two-agent-flow.svg": two_agent_flow,
}


def main(argv: list[str]) -> int:
    default = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
    assets = argv[1] if len(argv) > 1 else default
    os.makedirs(assets, exist_ok=True)
    for name, build in DIAGRAMS.items():
        with open(os.path.join(assets, name), "w", encoding="utf-8") as fh:
            fh.write(build())
        print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
