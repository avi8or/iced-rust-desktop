---
name: iced-greenfield
description: Build a new Rust desktop application in Iced using the plugin-local docs connector before selecting APIs, crates, or architecture.
---

# Iced Greenfield

Use this skill when the task is to create or extend a Rust desktop app that should use Iced.

If the work is mainly about layout, affordances, accessibility, or platform fit, also use `iced-desktop-ux`.

## Workflow

1. Call `resolve_workspace_context` first.
2. If the app needs new capabilities, call `search_crates` before naming a crate from memory and `get_crate_metadata` before adopting a new dependency.
3. For non-Iced crate APIs already in the workspace or under consideration, call `search_crate_items`.
4. For Iced APIs, call `search_iced_items` and then `fetch_official_doc_page` on the exact result you plan to use.
5. For Rust semantics or tooling details, use `search_rust_docs`, `lookup_error_code`, and `fetch_official_doc_page`.

## Rules

- Treat `docs.rs/iced/<version>/iced/all.html` as the search surface and fetch exact item pages before writing code.
- Prefer the version from `Cargo.lock`. If none exists, note that Iced docs are using `latest`.
- Keep application architecture explicit: `State`, `Message`, `update`, `view`, `Task`, and `Subscription` boundaries should be obvious.
- Do not translate from examples blindly. Verify symbols against the connector first.

## Design Bias

- Favor feature slices over giant UI modules.
- Prefer clear `Message` enums and screen-local actions instead of broad global mutation.
- Use crate discovery only when the app actually needs new capability. Do not add crates speculatively.
