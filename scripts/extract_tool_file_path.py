#!/usr/bin/env python3
"""Extract the edited file path from a Codex hook payload."""

from __future__ import annotations

import json
import sys


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    tool_input = payload.get("tool_input", {})
    if not isinstance(tool_input, dict):
        return 0

    file_path = tool_input.get("file_path", "")
    if isinstance(file_path, str):
        sys.stdout.write(file_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
