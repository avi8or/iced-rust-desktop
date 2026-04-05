#!/usr/bin/env bash
set -euo pipefail

cat <<'EOF'
iced-rust-desktop enforcement:
- Use the iced-rust-desktop skills before Rust desktop implementation work.
- For Iced UI/UX work, also use iced-desktop-ux.
- Use live docs before editing Rust APIs: rust-iced-docs MCP first, then any repo-curated references if they exist.
- Rust edits may be blocked unless a recent docs lookup matches a crate or Rust source used in the file.
- Commit coherent features after validation with an imperative subject and a short Why:/Checks: body.
EOF
