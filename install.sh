#!/usr/bin/env bash
# Install the VibeSono skill for Claude Code, Codex, WorkBuddy, CodeBuddy or any Agent Skills host.
#
#   ./install.sh                         auto-detect agents on this machine, install for each (user scope)
#   ./install.sh --agent claude --agent codex
#   ./install.sh --agent all --project ~/my-video-repo      install into a project instead of your home
#   ./install.sh --dest ~/some/skills    any other host that reads <dir>/<skill>/SKILL.md
#   ./install.sh --link ...              symlink instead of copy (develop VibeSono and test live)
#   ./install.sh --uninstall ...         remove what an earlier run installed
#   ./install.sh --deps ...              also prepare Python deps now (runs `vibesono doctor`)
#   ./install.sh --dry-run ...           print what would happen
set -euo pipefail

NAME="vibesono"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills/$NAME"
agents=()
dests=()
project=""
mode="copy"
action="install"
deps=0
dry=0

usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --agent) agents+=("$2"); shift 2 ;;
    --agent=*) agents+=("${1#*=}"); shift ;;
    --project) project="$2"; shift 2 ;;
    --project=*) project="${1#*=}"; shift ;;
    --dest) dests+=("$2"); shift 2 ;;
    --dest=*) dests+=("${1#*=}"); shift ;;
    --link) mode="link"; shift ;;
    --copy) mode="copy"; shift ;;
    --uninstall) action="uninstall"; shift ;;
    --deps) deps=1; shift ;;
    --dry-run) dry=1; shift ;;
    -h|--help) usage 0 ;;
    *) echo "unknown option: $1" >&2; usage 2 ;;
  esac
done

[ -f "$SRC/SKILL.md" ] || { echo "SKILL.md not found under $SRC" >&2; exit 1; }

# user-scope skill folders (Codex reads ~/.agents/skills; releases before 2026 read ~/.codex/skills: use --dest for those)
user_dir() {
  case "$1" in
    claude) echo "$HOME/.claude/skills" ;;
    codex|agents) echo "$HOME/.agents/skills" ;;
    workbuddy) echo "$HOME/.workbuddy/skills" ;;
    codebuddy) echo "$HOME/.codebuddy/skills" ;;
    *) return 1 ;;
  esac
}
project_dir() {
  case "$1" in
    claude) echo "$2/.claude/skills" ;;
    codex|agents) echo "$2/.agents/skills" ;;
    codebuddy) echo "$2/.codebuddy/skills" ;;
    workbuddy) return 2 ;;
    *) return 1 ;;
  esac
}

if [ ${#agents[@]} -eq 0 ] && [ ${#dests[@]} -eq 0 ]; then
  [ -d "$HOME/.claude" ] && agents+=(claude)
  [ -d "$HOME/.codex" ] && agents+=(codex)
  [ -d "$HOME/.workbuddy" ] && agents+=(workbuddy)
  [ -d "$HOME/.codebuddy" ] && agents+=(codebuddy)
  if [ ${#agents[@]} -eq 0 ]; then
    echo "No agent folders found (~/.claude, ~/.codex, ~/.workbuddy, ~/.codebuddy). Use --agent or --dest." >&2
    exit 1
  fi
  echo "Detected: ${agents[*]}"
fi

expanded=()
for a in ${agents[@]+"${agents[@]}"}; do
  if [ "$a" = "all" ]; then expanded+=(claude codex workbuddy codebuddy); else expanded+=("$a"); fi
done

targets=()
for a in ${expanded[@]+"${expanded[@]}"}; do
  if [ -n "$project" ]; then
    set +e; d="$(project_dir "$a" "$(cd "$project" && pwd)")"; rc=$?; set -e
    if [ $rc -eq 2 ]; then echo "note: WorkBuddy loads skills from ~/.workbuddy/skills (user scope); skipping it for --project"; continue; fi
  else
    set +e; d="$(user_dir "$a")"; rc=$?; set -e
  fi
  [ $rc -eq 0 ] || { echo "unknown agent: $a (claude, codex, workbuddy, codebuddy, agents, all)" >&2; exit 2; }
  targets+=("$d")
done
for d in ${dests[@]+"${dests[@]}"}; do targets+=("$d"); done

run() { if [ $dry -eq 1 ]; then echo "  would run: $*"; else "$@"; fi; }

is_ours() {  # an earlier VibeSono install (copy, link, or a dangling link left by a moved checkout)?
  if [ -L "$1" ] && [ ! -e "$1" ]; then return 0; fi
  grep -q "^name: $NAME\$" "$1/SKILL.md" 2>/dev/null
}

seen=" "
for dir in ${targets[@]+"${targets[@]}"}; do
  case "$seen" in *" $dir "*) continue ;; esac
  seen="$seen$dir "
  dst="$dir/$NAME"
  if [ "$action" = "uninstall" ]; then
    if [ -e "$dst" ] || [ -L "$dst" ]; then
      is_ours "$dst" || { echo "skip $dst: not a VibeSono install" >&2; continue; }
      echo "remove $dst"; run rm -rf "$dst"
    fi
    continue
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then
    is_ours "$dst" || { echo "refusing to overwrite $dst (not a VibeSono install)" >&2; exit 1; }
    run rm -rf "$dst"
  fi
  run mkdir -p "$dir"
  if [ "$mode" = "link" ]; then
    echo "link $dst -> $SRC"; run ln -s "$SRC" "$dst"
  else
    echo "copy $SRC -> $dst"; run cp -R "$SRC" "$dst"
    if [ $dry -eq 0 ]; then
      find "$dst" -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null || true
      find "$dst" -name ".DS_Store" -delete 2>/dev/null || true
    fi
  fi
  last="$dst"
done

if [ "$action" = "install" ] && [ $deps -eq 1 ] && [ -n "${last:-}" ] && [ $dry -eq 0 ]; then
  python3 "$last/scripts/vibesono.py" doctor
fi
[ "$action" = "install" ] && echo "Done. Restart your agent if the skill does not appear; try: \"用 vibesono 给这个视频配乐\" / \"score this video with vibesono\"."
exit 0
