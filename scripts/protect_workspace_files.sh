#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
FILE_PATH=$(python3 "$SCRIPT_DIR/extract_tool_file_path.py")

if [ -z "$FILE_PATH" ]; then
  exit 0
fi

PROTECTED_PATTERNS=(
  ".env"
  ".env.local"
  "Cargo.lock"
  ".git/"
)

for pattern in "${PROTECTED_PATTERNS[@]}"; do
  if [[ "$FILE_PATH" == *"$pattern"* ]]; then
    echo "Protected file: $FILE_PATH cannot be edited directly." >&2
    echo "Cargo.lock is managed by cargo. .env files contain secrets. .git/ is managed by git." >&2
    exit 2
  fi
done

exit 0
