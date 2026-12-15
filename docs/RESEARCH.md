# Research notes

Sources used in this repository, with what each one supports and how far to trust it. Searches were run on 2026-12-15. The pages were read as search summaries and were not all opened in full. Re-check a claim before relying on it in a publication.

## Token overhead of Claude Code

| Claim | Source | Trust |
|---|---|---|
| CLAUDE.md, auto memory, MCP tool names and skill descriptions load at session start | [Claude Code context-window docs](https://code.claude.com/docs/en/context-window) | Primary (vendor docs) |
| About 33K tokens consumed before the first prompt in one logged session | [DEV Community](https://dev.to/ashraf_chowdury09/claude-code-burns-33k-tokens-before-it-even-reads-your-prompt-45p2) | Single trace, community |
| System prompt about 14K tokens per call in one trace | Community trace (search summary) | Single trace; not linked here because the source URL was not matched |
| Tool definitions are the largest share of context in some sessions | Community breakdowns (search summary) | Varies widely by setup |
| `ENABLE_TOOL_SEARCH=auto` loads MCP schemas only when they fit within 10% of the context window | Community write-up (search summary) | Not checked against vendor docs |

Working range used in this repo: 20K to 33K tokens of overhead before the first prompt. It is a range of community measurements, not a vendor figure.

## Code knowledge graph

| Claim | Source | Trust |
|---|---|---|
| Tree-sitter graph in SQLite, 66 languages, 14 MCP tools | [arXiv:2603.27277](https://arxiv.org/html/2603.27277) | Preprint, author-run evaluation |
| About ten times lower token cost and 2.1 times fewer tool calls across 31 languages, with answer quality at 83% | Same preprint (search summary) | Preprint; not peer reviewed |
| Quality 83% for graph against 92% for file exploration | [Third-party review](https://dev.to/andrew-ooo/codebase-memory-mcp-review-99-fewer-tokens-for-ai-agents-4789) | Secondary |
| 99.2% reduction (about 3,400 vs 412,000 tokens) on five structural queries | [pkg.go.dev, v0.1.4](https://pkg.go.dev/github.com/DeusData/codebase-memory-mcp@v0.1.4) | Project README; grep baseline chosen by project |
| 120x reduction (same test, blog framing) | [Author's DEV post](https://dev.to/deusdata/how-i-cut-my-ai-coding-agents-token-usage-by-120x-with-a-code-knowledge-graph-4a3d) | Same author as the tool |

Caveats: the strongest numbers come from the tool's own author. No independent replication was found. The 99% and 120x figures use a grep baseline chosen by the project, on a small query set. The preprint is the more rigorous source. The "35 repos" claim appears only in a later README version.

## Output compression

| Claim | Source | Trust |
|---|---|---|
| Reduces LLM token consumption by 60% to 90% in shell output | [rtk-ai/rtk](https://github.com/rtk-ai/rtk) | Project README |
| Percentages describe shell output, not the bill | Same README | Project's own caveat |
| Overall savings of about 20% to 50% in one team's use | Community report (search summary) | Anecdotal |
| Aggressive compression can hide context needed for troubleshooting; the raw output is available through a bypass | Community testers (search summary) | Anecdotal; the bypass is documented by the tool |

Install note: another unrelated project named "rtk" (Rust Type Kit) exists on crates.io. Install from the official repository or Homebrew.

## Popular setups

| Setup | Claim | Source | Trust |
|---|---|---|---|
| everything-claude-code | About 170K stars and 26.4K forks | [Augment Code](https://www.augmentcode.com/learn/everything-claude-code-github-stars) (undated) | Third-party tracker; not checked on GitHub |
| everything-claude-code | 151.8K stars as of 2026-04-12 | [Star History](https://www.star-history.com/affaan-m/everything-claude-code) | Third-party tracker |
| everything-claude-code | MIT license, published January 2026 | Search summary | Not checked |
| awesome-claude-code | Curated index of Claude Code resources | [subinium/awesome-claude-code](https://github.com/subinium/awesome-claude-code) | Repository listing |
| AGENTS.md | Donated to the Agentic AI Foundation under the Linux Foundation alongside MCP and goose, December 2025 | [OpenAI announcement](https://openai.com/index/agentic-ai-foundation/) | Launch announcement; no 2026 status found |

Star counts change daily and differ by source. Treat them as a date-stamped snapshot. Check the repository page before quoting a count.

## Open items

- No vendor source found for the 14K system-prompt figure. Keep it out of published text until one is found.
- No 2026 status found for AGENTS.md beyond the launch announcement. Confirm on the foundation's site before calling it a formal standard.
- The 20K to 33K overhead range is not from a vendor. Measure it locally with `/context` before quoting it as this setup's number.
