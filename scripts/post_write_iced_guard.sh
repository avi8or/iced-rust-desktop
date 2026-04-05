#!/usr/bin/env bash
set -eu

if [ ! -f Cargo.toml ]; then
  exit 0
fi

contains_dep() {
  local dep="$1"
  if command -v rg >/dev/null 2>&1; then
    rg -n "^[[:space:]]*${dep}[[:space:]]*=" Cargo.toml >/dev/null 2>&1
  else
    grep -Eq "^[[:space:]]*${dep}[[:space:]]*=" Cargo.toml
  fi
}

if contains_dep iced && contains_dep egui; then
  printf '%s\n' "[iced-rust-desktop] note: direct iced and egui dependencies are both present. Keep migration staged and intentional."
fi

if [ -d src ] && command -v rg >/dev/null 2>&1; then
  if rg -n "use[[:space:]]+iced::|iced::widget::|\\biced::" src >/dev/null 2>&1 \
    && rg -n "use[[:space:]]+egui::|\\begui::|\\beframe::" src >/dev/null 2>&1; then
    printf '%s\n' "[iced-rust-desktop] note: source tree contains both Iced and egui imports. Verify which features are transitional versus complete."
  fi
fi

exit 0
