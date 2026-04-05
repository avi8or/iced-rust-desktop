#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
PLUGIN_ROOT=$(cd "$SCRIPT_DIR/.." && pwd)
REPO_ROOT=$(git rev-parse --show-toplevel)
DOC_GUARD="$PLUGIN_ROOT/scripts/require_recent_doc_lookup.sh"
QUALITY_CHECK="$PLUGIN_ROOT/scripts/pre_commit_quality.sh"

while IFS= read -r relative_path; do
  [ -n "$relative_path" ] || continue
  python3 - "$REPO_ROOT/$relative_path" <<'PY' | "$DOC_GUARD"
from __future__ import annotations

import json
import sys

print(json.dumps({"tool_input": {"file_path": sys.argv[1]}}), end="")
PY
done < <(git diff --cached --name-only --diff-filter=ACMR -- '*.rs')

exec bash "$QUALITY_CHECK" "$@"
