#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
FILE_PATH=$(python3 "$SCRIPT_DIR/extract_tool_file_path.py")

if [ -z "$FILE_PATH" ]; then
  exit 0
fi

case "$FILE_PATH" in
  *.rs) ;;
  *) exit 0 ;;
esac

resolve_project_root() {
  local start_dir candidate

  start_dir=$(dirname "$FILE_PATH")
  if git -C "$start_dir" rev-parse --show-toplevel >/dev/null 2>&1; then
    git -C "$start_dir" rev-parse --show-toplevel
    return 0
  fi

  candidate=$(cd "$start_dir" && pwd)
  while [ "$candidate" != "/" ]; do
    if [ -f "$candidate/Cargo.toml" ]; then
      printf '%s\n' "$candidate"
      return 0
    fi
    candidate=$(dirname "$candidate")
  done

  return 1
}

PROJECT_ROOT=$(resolve_project_root || true)

contains_iced_dep() {
  if [ -z "$PROJECT_ROOT" ] || [ ! -f "$PROJECT_ROOT/Cargo.toml" ]; then
    return 1
  fi

  if command -v rg >/dev/null 2>&1; then
    rg -n "^[[:space:]]*iced[[:space:]]*=" "$PROJECT_ROOT/Cargo.toml" >/dev/null 2>&1
  else
    grep -Eq "^[[:space:]]*iced[[:space:]]*=" "$PROJECT_ROOT/Cargo.toml"
  fi
}

looks_like_ui_file() {
  case "$FILE_PATH" in
    */ui/*|*/views/*|*/widgets/*|*/components/*) return 0 ;;
    *) return 1 ;;
  esac
}

contains_iced_usage() {
  if [ ! -f "$FILE_PATH" ]; then
    return 1
  fi

  if command -v rg >/dev/null 2>&1; then
    rg -n "use[[:space:]]+iced::|\\biced::|iced::widget::" "$FILE_PATH" >/dev/null 2>&1
  else
    grep -Eq "use[[:space:]]+iced::|\\biced::|iced::widget::" "$FILE_PATH"
  fi
}

if contains_iced_usage || { contains_iced_dep && looks_like_ui_file; }; then
  printf '%s\n' "[iced-rust-desktop] reminder: if this change is about layout, responsiveness, affordances, accessibility, or desktop fit, use the iced-desktop-ux skill alongside iced-greenfield or iced-review."
fi

exit 0
