---
name: rust-desktop-architecture
description: Shared architecture rules for Rust desktop apps that use Iced, especially around module boundaries, tasks, error handling, and crate discovery.
---

# Rust Desktop Architecture

Use this skill alongside the Iced-specific skills when the task affects application structure.

## Source Priority

1. `resolve_workspace_context`
2. `search_crates` for capability discovery and `get_crate_metadata` before adding or replacing dependencies
3. `search_crate_items` for dependency APIs and `search_iced_items` plus `fetch_official_doc_page` for Iced APIs
4. `search_rust_docs`, `lookup_error_code`, and `fetch_official_doc_page` for Rust language and tooling details

## Architecture Bias

- Separate view composition from domain and data work.
- Keep runtime and background work explicit.
- Add dependencies only when discovery justifies them.
- Preserve version-aware documentation discipline. Do not guess APIs from memory.

## Rust Sources Covered By The Connector

- `crates.io` for capability discovery
- `docs.rs/iced` all-items index and exact item pages for Iced
- `doc.rust-lang.org/std`
- `doc.rust-lang.org/cargo/guide`
- `doc.rust-lang.org/nightly/clippy`
- `doc.rust-lang.org/rustc`
- `doc.rust-lang.org/error_codes`
- `doc.rust-lang.org/reference`
- `github.com/rust-lang/reference` as a fetchable source mirror
