# iced-rust-desktop

`iced-rust-desktop` is a self-contained local plugin for Rust desktop UI work with:

- version-aware Iced docs lookup
- official Rust docs lookup
- crates.io discovery and crate metadata lookup
- Iced greenfield, migration, review, and UX guidance
- hook-based enforcement for docs lookup, file protection, formatting, and commit hygiene
- compatibility with both Codex and Claude

It is designed for:

- building new Iced applications
- reviewing or repairing existing Iced codebases
- migrating `egui` / `eframe` applications toward Iced
- enforcing a "do not guess APIs from memory" workflow

This repository is the plugin root. To use it in another project, clone or copy this repository into:

```text
plugins/iced-rust-desktop/
```

## Quick install

Inside the target project:

```bash
mkdir -p plugins
git clone https://github.com/avi8or/iced-rust-desktop.git plugins/iced-rust-desktop
bash plugins/iced-rust-desktop/scripts/setup_repo_hooks.sh
```

Then:

- add the Codex marketplace entry
- add Codex hook config
- add Claude hook config if you use Claude

## What it includes

Plugin contents:

- `.codex-plugin/plugin.json`
- `.mcp.json`
- `hooks.json`
- `skills/`
- `scripts/`

Bundled skills:

- `iced-greenfield`
- `iced-migrate-from-egui`
- `iced-review`
- `rust-desktop-architecture`
- `iced-desktop-ux`

Bundled enforcement:

- protected file guard
- Rust docs lookup guard
- Iced UX reminder hook
- post-edit Rust formatting
- pre-commit quality gate
- commit message guard

## How the MCP server runs

The MCP server is a local `stdio` process. It is not a Docker container and it does not open a local port.

Runtime model:

1. The host client reads `.mcp.json`.
2. It launches a local command:

```bash
bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec python3 "$repo_root/plugins/iced-rust-desktop/scripts/rust_iced_docs_mcp.py"'
```

3. The client and the Python process communicate over standard input/output using framed MCP messages.
4. The Python server fetches docs from:
   - `docs.rs`
   - `doc.rust-lang.org`
   - `crates.io`
5. Docs lookup audit events are written to `state/rust-iced-docs-lookups.jsonl` inside the plugin root so the write guards can verify live lookups.

So the server is:

- local
- on-demand
- stateless between launches except for the plugin-local docs lookup log in `state/`

It uses the local Python SSL trust store, and falls back to common CA bundle locations when needed.

## Requirements

Required:

- `bash`
- `python3` 3.11 or newer
- `git`
- `cargo`
- network access to `docs.rs`, `doc.rust-lang.org`, and `crates.io`

Optional:

- `rg` for faster file scanning

No Docker is required.

## Install

### 1. Add the plugin to a repo

Clone or copy this repository into your target repo:

```text
plugins/iced-rust-desktop/
```

Example:

```bash
mkdir -p plugins
git clone https://github.com/avi8or/iced-rust-desktop.git plugins/iced-rust-desktop
```

### 2. Codex integration

Add a marketplace entry:

```json
{
  "name": "my-plugins",
  "interface": {
    "displayName": "My Plugins"
  },
  "plugins": [
    {
      "name": "iced-rust-desktop",
      "source": {
        "source": "local",
        "path": "./plugins/iced-rust-desktop"
      },
      "policy": {
        "installation": "AVAILABLE",
        "authentication": "ON_INSTALL"
      },
      "category": "Coding"
    }
  ]
}
```

Recommended file:

```text
.agents/plugins/marketplace.json
```

Add Codex hook config:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|compact",
        "hooks": [
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/session_policy.sh\"'"
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/protect_workspace_files.sh\"'"
          },
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/require_recent_doc_lookup.sh\"'"
          },
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/suggest_iced_ux_skill.sh\"'"
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/post_edit_rust_fmt.sh\"'"
          },
          {
            "type": "command",
            "command": "bash -lc 'repo_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd); exec bash \"$repo_root/plugins/iced-rust-desktop/scripts/post_write_iced_guard.sh\"'"
          }
        ]
      }
    ]
  }
}
```

Recommended file:

```text
.Codex/settings.local.json
```

### 3. Claude integration

Add shared Claude hook config:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup|resume|compact",
        "hooks": [
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/session_policy.sh\"",
            "timeout": 5
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/protect_workspace_files.sh\"",
            "timeout": 5
          },
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/require_recent_doc_lookup.sh\"",
            "timeout": 10
          },
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/suggest_iced_ux_skill.sh\"",
            "timeout": 5
          }
        ]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/post_edit_rust_fmt.sh\"",
            "timeout": 30
          },
          {
            "type": "command",
            "command": "bash \"$CLAUDE_PROJECT_DIR/plugins/iced-rust-desktop/scripts/post_write_iced_guard.sh\"",
            "timeout": 5
          }
        ]
      }
    ]
  }
}
```

Recommended file:

```text
.claude/settings.json
```

### 4. Git hook integration

Run:

```bash
bash plugins/iced-rust-desktop/scripts/setup_repo_hooks.sh
```

This will:

- create `.githooks/pre-commit`
- create `.githooks/commit-msg`
- point `core.hooksPath` at `.githooks`

## Repository layout

Published repo root:

```text
iced-rust-desktop/
├── .codex-plugin/plugin.json
├── .mcp.json
├── hooks.json
├── README.md
├── skills/
├── scripts/
└── state/.gitignore
```

## Typical workflow

1. Ask for an Iced feature, migration, or review in normal language.
2. The relevant skill should resolve the workspace context first.
3. The MCP server should be used before naming Iced or Rust APIs from memory.
4. Rust edits can be blocked until a recent docs lookup exists for the crates used in the file.
5. On commit, the plugin checks docs discipline, Rust quality, and commit message shape.

## MCP tools

The bundled `rust-iced-docs` MCP server exposes:

- `resolve_workspace_context`
- `search_crates`
- `get_crate_metadata`
- `search_iced_items`
- `search_crate_items`
- `search_rust_docs`
- `lookup_error_code`
- `fetch_official_doc_page`

## Environment variables

Docs guard:

- `RUST_ICED_DOCS_MAX_AGE_SECONDS`
- `RUST_ICED_DOCS_ALLOW_STALE=1`

Pre-commit quality gate:

- `RUST_ICED_PRECOMMIT_RUN_FMT=0|1`
- `RUST_ICED_PRECOMMIT_RUN_CLIPPY=0|1`
- `RUST_ICED_PRECOMMIT_RUN_TESTS=0|1`

Defaults:

- `fmt`: on
- `clippy`: on
- `tests`: off

## Notes on portability

- The plugin is path-portable: it resolves the repo root at runtime instead of hardcoding machine paths.
- The plugin is self-contained: hook logic lives under `plugins/iced-rust-desktop/scripts/`.
- The `.claude/hooks/*` files in this repo are only compatibility wrappers; they are not the source of truth.

## Troubleshooting

### MCP tools fail to fetch docs

Check:

- `python3` is available
- the machine can reach `docs.rs`, `doc.rust-lang.org`, and `crates.io`
- the local CA bundle is configured correctly

Quick check:

```bash
python3 plugins/iced-rust-desktop/scripts/rust_iced_docs_mcp.py --self-test
```

If the local Python build does not use the system trust store automatically, the MCP server also tries common CA bundle locations like `/etc/ssl/cert.pem` and Homebrew OpenSSL cert bundles.

### Rust edits are blocked

Run a matching docs lookup first through the MCP server:

- `search_iced_items`
- `search_crate_items`
- `search_rust_docs`
- `get_crate_metadata`

### Git commits are blocked

Common reasons:

- missing docs lookup for a changed Rust file
- `cargo fmt --check` failed
- `cargo clippy --all-targets --all-features -- -D warnings` failed
- commit body is missing `Why:` / `Checks:` lines for Rust changes
