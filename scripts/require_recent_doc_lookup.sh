#!/usr/bin/env bash
set -euo pipefail

if [ "${RUST_ICED_DOCS_ALLOW_STALE:-0}" = "1" ]; then
  exit 0
fi

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
PLUGIN_ROOT=$(cd "$SCRIPT_DIR/.." && pwd)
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

if ! REPO_ROOT=$(resolve_project_root); then
  exit 0
fi

LOG_PATH="$PLUGIN_ROOT/state/rust-iced-docs-lookups.jsonl"
MAX_AGE_SECONDS="${RUST_ICED_DOCS_MAX_AGE_SECONDS:-3600}"

if [ ! -f "$LOG_PATH" ]; then
  echo "Rust edit blocked: no docs lookup log found at $LOG_PATH" >&2
  echo "Run a rust-iced-docs MCP lookup first: search_crate_items, search_iced_items, search_rust_docs, or get_crate_metadata." >&2
  exit 2
fi

if stat -f %m "$LOG_PATH" >/dev/null 2>&1; then
  LAST_MODIFIED=$(stat -f %m "$LOG_PATH")
else
  LAST_MODIFIED=$(stat -c %Y "$LOG_PATH")
fi

NOW=$(date +%s)
AGE=$((NOW - LAST_MODIFIED))

if [ "$AGE" -gt "$MAX_AGE_SECONDS" ]; then
  echo "Rust edit blocked: latest rust-iced-docs lookup is stale (${AGE}s old)." >&2
  echo "Refresh the docs context with a live MCP lookup before editing Rust code." >&2
  exit 2
fi

python3 - "$REPO_ROOT" "$FILE_PATH" "$LOG_PATH" "$MAX_AGE_SECONDS" <<'PY'
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import tomllib

repo_root = Path(sys.argv[1])
file_path = Path(sys.argv[2])
log_path = Path(sys.argv[3])
max_age_seconds = int(sys.argv[4])

if not file_path.exists():
    raise SystemExit(0)

cargo_toml_path = repo_root / "Cargo.toml"
if not cargo_toml_path.exists():
    raise SystemExit(0)

cargo = tomllib.loads(cargo_toml_path.read_text())
dependencies: dict[str, str] = {}
for section in ("dependencies", "dev-dependencies", "build-dependencies"):
    values = cargo.get(section, {})
    if isinstance(values, dict):
        for crate_name in values:
            root_name = crate_name.replace("-", "_")
            dependencies[root_name] = crate_name

content = file_path.read_text(encoding="utf-8", errors="ignore")
prefixes = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)::", content))

required_targets: set[str] = set()
for prefix in prefixes:
    if prefix in {"std", "core", "alloc"}:
        required_targets.add("rust:std")
        continue
    crate_name = dependencies.get(prefix)
    if crate_name:
        required_targets.add(f"crate:{crate_name}")

if not required_targets:
    raise SystemExit(0)

now = datetime.now(timezone.utc)
fresh_targets: set[str] = set()
with log_path.open(encoding="utf-8") as handle:
    for raw_line in handle:
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        timestamp = payload.get("timestamp")
        targets = payload.get("targets", [])
        if not isinstance(timestamp, str) or not isinstance(targets, list):
            continue
        try:
            event_time = datetime.fromisoformat(timestamp)
        except ValueError:
            continue
        age = (now - event_time).total_seconds()
        if age > max_age_seconds:
            continue
        for target in targets:
            if isinstance(target, str):
                fresh_targets.add(target)

if required_targets & fresh_targets:
    raise SystemExit(0)

required = ", ".join(sorted(required_targets))
fresh = ", ".join(sorted(fresh_targets)) or "(none)"
print(
    f"Rust edit blocked: no recent docs lookup matches this file's external crates. "
    f"Required one of: {required}. Recent targets: {fresh}.",
    file=sys.stderr,
)
print(
    "Refresh docs with a matching rust-iced-docs lookup such as search_crate_items or "
    "get_crate_metadata for the crate used in this file.",
    file=sys.stderr,
)
raise SystemExit(2)
PY

exit 0
