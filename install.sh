#!/bin/sh
# Link the Chief team into a CLI's skill directory.
# Usage: ./install.sh [claude|grok|codex|cursor|agents|all]
set -eu

ROOT=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
CHOICE=${1:-all}
AGENTS="chief ba architect engineer qa security"

link_agents() {
  dest=$1
  mkdir -p "$dest"
  for agent in $AGENTS; do
    target=$dest/$agent
    if [ -e "$target" ] && [ ! -L "$target" ]; then
      echo "skip $target (already a real file or directory)"
      continue
    fi
    ln -sfn "$ROOT/skills/$agent" "$target"
    echo "linked $target"
  done
}

install_one() {
  case $1 in
    claude) link_agents "${HOME}/.claude/skills" ;;
    grok)
      link_agents "${HOME}/.grok/skills"
      mkdir -p "${HOME}/.grok/workflows"
      cp "$ROOT/.grok/workflows/chief.rhai" "${HOME}/.grok/workflows/chief.rhai"
      echo "installed ${HOME}/.grok/workflows/chief.rhai"
      ;;
    codex) link_agents "${HOME}/.codex/skills" ;;
    cursor) link_agents "${HOME}/.cursor/skills" ;;
    agents) link_agents "${HOME}/.agents/skills" ;;
    *)
      echo "usage: ./install.sh [claude|grok|codex|cursor|agents|all]" >&2
      exit 1
      ;;
  esac
}

if [ "$CHOICE" = "all" ]; then
  install_one claude
  install_one grok
  install_one codex
  install_one cursor
  install_one agents
else
  install_one "$CHOICE"
fi
