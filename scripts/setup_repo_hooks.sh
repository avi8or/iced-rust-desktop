#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)
PLUGIN_ROOT=$(cd "$SCRIPT_DIR/.." && pwd)
REPO_ROOT=$(git rev-parse --show-toplevel)
HOOKS_DIR="$REPO_ROOT/.githooks"

mkdir -p "$HOOKS_DIR"

cat >"$HOOKS_DIR/pre-commit" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT=$(git rev-parse --show-toplevel)
for candidate in "$REPO_ROOT/plugins/iced-rust-desktop" "$REPO_ROOT"; do
  if [ -f "$candidate/.codex-plugin/plugin.json" ] && [ -f "$candidate/scripts/pre_commit_entrypoint.sh" ]; then
    exec bash "$candidate/scripts/pre_commit_entrypoint.sh" "$@"
  fi
done

echo "iced-rust-desktop: unable to locate plugin root for git pre-commit hook" >&2
exit 1
EOF

cat >"$HOOKS_DIR/commit-msg" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT=$(git rev-parse --show-toplevel)
for candidate in "$REPO_ROOT/plugins/iced-rust-desktop" "$REPO_ROOT"; do
  if [ -f "$candidate/.codex-plugin/plugin.json" ] && [ -f "$candidate/scripts/commit_msg_guard.sh" ]; then
    exec bash "$candidate/scripts/commit_msg_guard.sh" "$@"
  fi
done

echo "iced-rust-desktop: unable to locate plugin root for git commit-msg hook" >&2
exit 1
EOF

chmod +x \
  "$HOOKS_DIR/pre-commit" \
  "$HOOKS_DIR/commit-msg" \
  "$PLUGIN_ROOT/scripts/extract_tool_file_path.py" \
  "$PLUGIN_ROOT/scripts/protect_workspace_files.sh" \
  "$PLUGIN_ROOT/scripts/post_edit_rust_fmt.sh" \
  "$PLUGIN_ROOT/scripts/pre_commit_quality.sh" \
  "$PLUGIN_ROOT/scripts/pre_commit_entrypoint.sh" \
  "$PLUGIN_ROOT/scripts/commit_msg_guard.sh"

git config core.hooksPath .githooks

echo "Configured core.hooksPath=.githooks"
echo "Active hooks:"
echo "  pre-commit"
echo "  commit-msg"
