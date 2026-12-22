#!/usr/bin/env bash
# Copy Claude Code config (subagents, /review-run, permissions) into .claude/ of this repo.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .claude/agents .claude/commands
cp -u claude-config/agents/*.md .claude/agents/ && cp -u claude-config/commands/*.md .claude/commands/
if [ -f .claude/settings.json ] && ! cmp -s .claude/settings.json claude-config/settings.json; then cp .claude/settings.json .claude/settings.json.bak; echo "đã sao lưu settings cũ → .claude/settings.json.bak"; fi
cp claude-config/settings.json .claude/settings.json
ls -R .claude
