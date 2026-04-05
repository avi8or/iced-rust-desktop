#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
FILE_PATH=$(python3 "$SCRIPT_DIR/extract_tool_file_path.py")

case "$FILE_PATH" in
  *.rs) ;;
  *) exit 0 ;;
esac

if ! command -v cargo >/dev/null 2>&1; then
  exit 0
fi

FILE_DIR=$(dirname "$FILE_PATH")
if ! REPO_ROOT=$(git -C "$FILE_DIR" rev-parse --show-toplevel 2>/dev/null); then
  exit 0
fi

RELATIVE_PATH=$(python3 - "$REPO_ROOT" "$FILE_PATH" <<'PY'
from __future__ import annotations

from pathlib import Path
import sys

repo_root = Path(sys.argv[1]).resolve()
file_path = Path(sys.argv[2]).resolve()

try:
    print(file_path.relative_to(repo_root))
except ValueError:
    print(file_path)
PY
)

(cd "$REPO_ROOT" && cargo fmt -- "$RELATIVE_PATH") 2>/dev/null || true
exit 0
