#!/usr/bin/env bash
# Sentinel Skills installer: install, update, uninstall or check skills for
# Antigravity, Claude Code, Codex and OpenCode (globally or per project).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="$REPO_DIR/skills"
VERSION="$(sed -n 's/^ *"version": *"\([^"]*\)".*/\1/p' "$REPO_DIR/skills.json" | head -1)"
MARKER=".sentinel-skills"

usage() {
  cat <<EOF
Sentinel Skills ${VERSION} installer

Usage: ./install.sh [command] [target ...] [--link] [--force]

Commands (default: install)
  install     Copy (or --link) every skill into the target folders
  update      git pull, then reinstall wherever Sentinel Skills is already installed
  uninstall   Remove Sentinel Skills from the targets (your lessons in ~/.sentinel stay)
  status      Show where Sentinel Skills is installed
  list        List the skills in this repo

Targets (default: all)
  all             antigravity + claude + codex + opencode
  antigravity     ~/.gemini/config/skills
  claude          ~/.claude/skills
  codex           ~/.agents/skills   (current Codex location; ~/.codex/skills is legacy)
  opencode        ~/.config/opencode/skills
  project [dir]         <dir>/.agent/skills    (Antigravity workspace skills)
  claude-project [dir]  <dir>/.claude/skills
  codex-project [dir]   <dir>/.agents/skills

Options
  --link    Symlink instead of copy, so 'git pull' updates every agent at once
  --force   On uninstall, also remove same-named skill folders without the Sentinel marker

Examples
  ./install.sh                     # all agents
  ./install.sh claude --link       # Claude Code, auto-updating symlinks
  ./install.sh claude-project ~/code/my-app
  ./install.sh update
EOF
}

skill_names() {
  for skill in "$SKILLS_SRC"/*/; do
    [ -f "$skill/SKILL.md" ] && basename "$skill"
  done
}

dest_for() {
  case "$1" in
    antigravity) echo "$HOME/.gemini/config/skills" ;;
    claude)      echo "$HOME/.claude/skills" ;;
    codex)       echo "$HOME/.agents/skills" ;;
    codex-legacy) echo "$HOME/.codex/skills" ;;
    opencode)    echo "$HOME/.config/opencode/skills" ;;
    project)        echo "$2/.agent/skills" ;;
    claude-project) echo "$2/.claude/skills" ;;
    codex-project)  echo "$2/.agents/skills" ;;
    *) return 1 ;;
  esac
}

# Save lessons written by sentinel-skills 1.x inside the installed folder before replacing it.
migrate_lessons() {
  local old="$1/self-improve/references/lessons.md"
  if [ -f "$old" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$SKILLS_SRC/self-improve/scripts/log_lesson.py" --scope global --import "$old" >/dev/null 2>&1 \
      && echo "  ↳ kept your 1.x lessons in ~/.sentinel/lessons.md"
  fi
}

is_ours() {  # $1 = installed skill path
  local p="$1"
  if [ -L "$p" ]; then
    case "$(readlink "$p")" in "$SKILLS_SRC"/*) return 0 ;; esac
  fi
  [ -f "$p/$MARKER" ]
}

install_to() {
  local dest="$1" link="$2" count=0
  mkdir -p "$dest"
  migrate_lessons "$dest"
  for name in $(skill_names); do
    rm -rf "${dest:?}/$name"
    if [ "$link" = 1 ]; then
      ln -s "$SKILLS_SRC/$name" "$dest/$name"
    else
      cp -R "$SKILLS_SRC/$name" "$dest/$name"
      rm -rf "$dest/$name/scripts/__pycache__"
      echo "$VERSION" > "$dest/$name/$MARKER"
    fi
    count=$((count + 1))
  done
  echo "✓ $( [ "$link" = 1 ] && echo Linked || echo Installed ) $count skills (v$VERSION) -> $dest"
}

uninstall_from() {
  local dest="$1" force="$2" removed=0 skipped=0
  [ -d "$dest" ] || return 0
  migrate_lessons "$dest"
  for name in $(skill_names); do
    local p="$dest/$name"
    [ -e "$p" ] || [ -L "$p" ] || continue
    if is_ours "$p" || [ "$force" = 1 ]; then
      rm -rf "${p:?}"; removed=$((removed + 1))
    else
      skipped=$((skipped + 1))
    fi
  done
  [ $removed -gt 0 ] && echo "✓ Removed $removed skills from $dest"
  [ $skipped -gt 0 ] && echo "  skipped $skipped same-named folders without the Sentinel marker in $dest (use --force)"
  return 0
}

status_of() {
  local label="$1" dest="$2" n=0 ver="" mode="copy"
  for name in $(skill_names); do
    local p="$dest/$name"
    if [ -L "$p" ] || [ -f "$p/SKILL.md" ]; then
      n=$((n + 1))
      [ -L "$p" ] && mode="link"
      [ -f "$p/$MARKER" ] && ver="$(cat "$p/$MARKER")"
    fi
  done
  if [ $n -gt 0 ]; then
    printf "  %-12s %2d/%d skills  %-5s %s  %s\n" "$label" "$n" "$(skill_names | wc -l | tr -d ' ')" "$mode" "${ver:+v$ver}" "$dest"
  fi
}

# ---------------------------------------------------------------- parse args
COMMAND="install"; LINK=0; FORCE=0; TARGETS=()
while [ $# -gt 0 ]; do
  case "$1" in
    install|update|uninstall|status|list) COMMAND="$1" ;;
    -h|--help|help) usage; exit 0 ;;
    --link) LINK=1 ;;
    --force) FORCE=1 ;;
    all|antigravity|claude|codex|opencode) TARGETS+=("$1") ;;
    project|claude-project|codex-project)
      if [ $# -gt 1 ] && [ "${2#-}" = "$2" ] && [ -d "$2" ]; then
        TARGETS+=("$1=$(cd "$2" && pwd)"); shift
      else
        TARGETS+=("$1=$(pwd)")
      fi ;;
    *) echo "Unknown argument: $1"; echo; usage; exit 1 ;;
  esac
  shift
done
[ ${#TARGETS[@]} -eq 0 ] && TARGETS=(all)

expand_targets() {
  for t in "${TARGETS[@]}"; do
    if [ "$t" = all ]; then
      printf '%s\n' antigravity claude codex opencode
      [ "$COMMAND" = uninstall ] && echo codex-legacy
    else
      echo "$t"
    fi
  done
}

resolve() {  # "kind" or "kind=dir" -> destination folder
  local kind="${1%%=*}" dir=""
  [ "$kind" != "$1" ] && dir="${1#*=}"
  dest_for "$kind" "$dir"
}

case "$COMMAND" in
  list)
    for name in $(skill_names); do
      desc="$(awk '/^description:/{f=1; sub(/^description: *>?-? */,""); if(length) print; next} f&&/^  /{sub(/^ +/,""); print; next} f{exit}' "$SKILLS_SRC/$name/SKILL.md" | tr '\n' ' ' | cut -c1-110)"
      printf "  %-16s %s\n" "$name" "$desc"
    done ;;
  status)
    echo "Sentinel Skills v$VERSION — installed in:"
    for kind in antigravity claude codex codex-legacy opencode; do status_of "$kind" "$(dest_for "$kind")"; done
    for kind in project claude-project codex-project; do status_of "$kind" "$(dest_for "$kind" "$(pwd)")"; done
    [ -f "${SENTINEL_HOME:-$HOME/.sentinel}/lessons.md" ] && \
      echo "  lessons      $(grep -c '^- \*\*\[' "${SENTINEL_HOME:-$HOME/.sentinel}/lessons.md" || true) global lessons in ${SENTINEL_HOME:-~/.sentinel}/lessons.md"
    ;;
  update)
    if [ -d "$REPO_DIR/.git" ]; then
      git -C "$REPO_DIR" pull --ff-only
      VERSION="$(sed -n 's/^ *"version": *"\([^"]*\)".*/\1/p' "$REPO_DIR/skills.json" | head -1)"
    fi
    found=0
    for kind in antigravity claude codex codex-legacy opencode; do
      dest="$(dest_for "$kind")"
      if [ -e "$dest/security-guard" ]; then
        mode=0; [ -L "$dest/security-guard" ] && mode=1
        install_to "$dest" "$mode"; found=1
      fi
    done
    [ $found = 0 ] && echo "Nothing installed yet. Run ./install.sh first." ;;
  install)
    while IFS= read -r t; do install_to "$(resolve "$t")" "$LINK"; done < <(expand_targets)
    echo
    echo "Next: connect a project ->  python3 \"$REPO_DIR/scripts/init_project.py\" /path/to/project --hook" ;;
  uninstall)
    while IFS= read -r t; do uninstall_from "$(resolve "$t")" "$FORCE"; done < <(expand_targets)
    echo "Your lessons are kept in ${SENTINEL_HOME:-~/.sentinel}/lessons.md" ;;
esac
