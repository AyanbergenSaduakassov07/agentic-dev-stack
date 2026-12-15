# Comparison with vanilla Claude Code

"Vanilla" means Claude Code installed with default settings: no `CLAUDE.md`, no custom hooks, no MCP servers beyond the defaults, and no routing rules.

This document uses three labels for every number:

- **Measured**: produced by `scripts/measure.py` from local logs. Reproducible.
- **Cited**: taken from a named external source. The source may be self-reported.
- **Model estimate**: arithmetic on the stated assumptions. It is not an observation. The formula and every parameter are shown so you can replace them.

No benchmark of this setup against vanilla Claude Code on the same tasks has been run. Until one is run, no speed or quality difference is claimed.

## 1. Feature comparison

| Area | Vanilla | This setup | Verifiable in |
|---|---|---|---|
| Always-on rules | None beyond Claude Code's own prompt | `CLAUDE.md` plus shared `core-rules.md`, size-gated at 15 KB | `scripts/context-budget.sh` |
| Codex parity | Not applicable | Codex `AGENTS.md` generated from the same source | `scripts/build-codex-agents.py` |
| Model routing | One model per session | Opus for plan and review, Sonnet for build, Haiku for lookup | [ROUTING.md](ROUTING.md) |
| Code discovery | File search and reads | Knowledge graph first, enforced by two PreToolUse gates | [ARCHITECTURE.md](ARCHITECTURE.md#4-enforcement-gates-pretooluse) |
| Whole-file reads of large sources | Allowed | Blocked above 400 lines without a range | `hooks/cbm-read-gate` |
| Shell output | Raw | Condensed by RTK before the model reads it | [ARCHITECTURE.md](ARCHITECTURE.md#5-output-compression-bash) |
| Cross-session memory | Auto memory only | Durable knowledge store plus a read-only vault mirror | [ARCHITECTURE.md](ARCHITECTURE.md#6-memory) |
| Second implementer | None | Codex, gated by weekly quota | `scripts/codex-quota.py` |
| Review gate | Optional | One Opus review per finished module, different agent from the implementer | [ROUTING.md](ROUTING.md#rules) |
| Cost tracking | Session cost display | Per-session cost log and a report | [MEASUREMENTS.md](MEASUREMENTS.md#method) |
| Tests for the setup's own hooks and charts | Not applicable | 18 regression tests | `tests/` |

Items in the setup column can each be removed. The layers are independent by design (see [ARCHITECTURE.md](ARCHITECTURE.md)).

## 2. Overhead: what this setup costs

This is the part that makes the setup more expensive, and it should be read first.

- **Cited:** Community traces report 20K to 33K tokens of overhead per session before the first prompt. Sources: [DEV Community trace](https://dev.to/ashraf_chowdury09/claude-code-burns-33k-tokens-before-it-even-reads-your-prompt-45p2) (about 33K) and the [Claude Code context-window documentation](https://code.claude.com/docs/en/context-window), which lists what loads at start (CLAUDE.md, memory, MCP tool names, skill descriptions). The documentation does not give a total; these figures vary by version and setup.
- **Measured:** Always-on instruction files total 13,042 bytes for Claude (`context-budget.sh`).
- **Model estimate:** At 4 characters per token, 13,042 bytes is about 3,260 tokens per session. That is 10% to 16% of the cited 20K to 33K baseline, and it is added on top of it. It is the price of the rules layer.

## 3. Read traffic: the largest measured lever

- **Measured:** 1,084 `Read` calls returned 1,789,135 characters in 30 days, about 447,283 tokens at 4 characters per token (snapshot `docs/snapshot-2026-12-16.txt`).
- **Cited:** The codebase-memory paper reports roughly ten times lower token cost than file exploration across 31 languages. Its authors ran the evaluation, and the work is an arXiv preprint: [arXiv:2603.27277](https://arxiv.org/html/2603.27277). A third-party review gives 83% answer quality for the graph approach against 92% for file exploration: [review](https://dev.to/andrew-ooo/codebase-memory-mcp-review-99-fewer-tokens-for-ai-agents-4789). The 99.2% figure in the project README uses a grep baseline chosen by the project: [pkg.go.dev](https://pkg.go.dev/github.com/DeusData/codebase-memory-mcp@v0.1.4).
- **Model estimate:** Savings from the graph on Read traffic, per 30 days:

  ```
  saved_tokens = f × T × r
  T = 447,283   (measured Read tokens, 30 days)
  r = 0.90      (cited: ten times lower cost)
  f = share of Read tokens that the gate can redirect to the graph (not measured)
  ```

  Sensitivity, computed from the same formula. Rows are `f`, columns are `r`. Replace either with your own values:

  | f \ r | 0.50 | 0.75 | 0.90 |
  |---|---|---|---|
  | 0.10 | 22,364 | 33,546 | 40,255 |
  | 0.25 | 55,910 | 83,866 | 100,639 |
  | 0.50 | 111,821 | 167,731 | 201,277 |
  | 0.75 | 167,731 | 251,597 | 301,916 |
  | 1.00 (ceiling) | 223,642 | 335,462 | 402,555 |

  `f` is the unknown. It depends on how many Reads hit files over 400 lines. The next measurement window can estimate it by counting `Read` tool results on files above that length.

## 4. Shell output: cited, not measured here

- **Cited:** RTK reports 60% to 90% reduction in shell output: [github.com/rtk-ai/rtk](https://github.com/rtk-ai/rtk). Its README says those percentages describe shell output, not the bill. Independent reports seen in search were anecdotal. The only benchmark cited here is the project's own README.
- **Measured:** Bash made 10,240 calls. Of those, 81 went through the RTK wrapper, and 623 were raw search or read commands.
- **Not estimated:** Without the output volume of Bash calls, a token figure would be invented. It is left out on purpose.

## 5. Best-case potential

The levers in this setup, with the reduction each one is cited for and the baseline it acts on.

| Lever | Acts on | Cited reduction | Measured base (30 days) |
|---|---|---|---|
| Graph lookup instead of Read | Whole-file reads | About 90% on the redirected part | 447,283 tokens |
| RTK output compression | Bash output | 60% to 90% | Not measured |
| Tool search deferral | MCP tool schemas at start | Described in community write-ups (see [RESEARCH.md](RESEARCH.md)); not quantified here | Not measured |
| Model routing | Cost per token by model | Not estimated: tier prices are not in this repo | $1,340.43 total cost |

Rules for combining them:

- **Do not multiply the reductions.** The levers act on overlapping traffic. A Read that the graph already answers cannot also be compressed by RTK.
- **The upper bound is the largest single lever**, not the sum. Here that is the Read ceiling: 402,555 tokens per 30 days, at f = 1.
- **The best case for the whole setup** is therefore: every redirectable Read goes to the graph, every shell output is compressed at the top of the cited range, and the always-on overhead stays at its measured size. This is a bound, not a forecast. The real number depends on `f` and on the unmeasured output volume.

## 6. Cost

- **Measured:** $1,340.43 across 109 sessions, last cumulative row per session. That is $12.30 per session on average.
- **Not measured:** The cost of the same sessions on vanilla Claude Code. A cost comparison needs both runs on the same tasks.

## 7. Position against popular setups

These are the best-known public setups in the same space. Figures are as reported by third parties on the date noted, and were not checked on GitHub directly.

| Setup | What it is | Reported popularity | Source |
|---|---|---|---|
| everything-claude-code | Harness with agents, skills and hooks for Claude Code | About 170K stars (Augment Code article, undated; 151.8K on 2026-04-12 per Star History) | [Augment Code](https://www.augmentcode.com/learn/everything-claude-code-github-stars), [Star History](https://www.star-history.com/affaan-m/everything-claude-code) |
| awesome-claude-code | Curated list of Claude Code resources | Not checked | [subinium/awesome-claude-code](https://github.com/subinium/awesome-claude-code) |
| AGENTS.md | Open format for agent instructions, under the Agentic AI Foundation at the Linux Foundation | Launch announced December 2025 | [OpenAI announcement](https://openai.com/index/agentic-ai-foundation/) |

What this setup does that these setups do not, as far as the public descriptions show: it enforces the graph lookup order with hooks, size-gates the always-on rules for both tools, gates Codex dispatch on quota, and ships a reproducible measurement script. Those are the claims to check. The comparison is about design choices, not about which setup is better.

## Summary

| Question | Answer | Label |
|---|---|---|
| Does the setup cost more per session at start? | Yes, about 3,260 tokens of always-on instructions | Measured, then model estimate |
| How much Read traffic could the graph redirect? | Ceiling of 402,555 tokens per 30 days | Model estimate |
| Is the output compression effect known here? | No | Not measured |
| Is it faster or better than vanilla Claude Code? | Not tested | Not measured |
