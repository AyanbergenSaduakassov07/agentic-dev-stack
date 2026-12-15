#!/usr/bin/env bash
# Always-on instruction budget for Claude Code and Codex. Read-only.
# Claude: CLAUDE.md + its imports (core-rules.md, RTK.md) + every rules/**/*.md
#         without `paths:` frontmatter (those load every session).
# Codex:  AGENTS.md (generated; already includes RTK and managed blocks).
# Exit 1 when either tool exceeds LIMIT_BYTES.
set -u

LIMIT_BYTES=15360
CLAUDE_HOME="$HOME/.claude"
CODEX_AGENTS="$HOME/.codex/AGENTS.md"

file_bytes() {
  wc -c < "$1" | tr -d ' '
}

claude_always_on_bytes() {
  local total=0 file
  for file in "$CLAUDE_HOME/CLAUDE.md" "$HOME/.agents/core-rules.md" "$CLAUDE_HOME/RTK.md"; do
    total=$((total + $(file_bytes "$file")))
  done
  while IFS= read -r file; do
    if ! head -20 "$file" | grep -q '^paths:'; then
      total=$((total + $(file_bytes "$file")))
    fi
  done < <(find "$CLAUDE_HOME/rules" -name '*.md' | sort)
  echo "$total"
}

report() {
  local label="$1" bytes="$2"
  if [ "$bytes" -gt "$LIMIT_BYTES" ]; then
    echo "FAIL $label always-on ${bytes} B > ${LIMIT_BYTES} B"
    return 1
  fi
  echo "OK   $label always-on ${bytes} B (limit ${LIMIT_BYTES} B)"
}

status=0
report "claude" "$(claude_always_on_bytes)" || status=1
report "codex " "$(file_bytes "$CODEX_AGENTS")" || status=1
exit "$status"
