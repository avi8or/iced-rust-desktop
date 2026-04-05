---
name: iced-review
description: Review an Iced codebase or a migration branch for architecture, API correctness, state flow, and avoidable framework mistakes.
---

# Iced Review

Use this skill when auditing an existing Iced app or a migration effort.

If the main question is UX quality instead of architecture correctness, pair this with `iced-desktop-ux`.

## Review Priorities

1. Verify every questionable API against `search_iced_items`, `search_crate_items`, or `fetch_official_doc_page`.
2. Check state ownership and message flow before focusing on styling.
3. Flag blocking work in UI paths, broad mutable state, or implicit side effects.
4. Use `search_rust_docs` and `lookup_error_code` when the issue is really about Rust ownership, trait bounds, or compiler diagnostics.

## Findings To Look For

- View logic performing business work or I/O.
- Async work done outside `Task` or `Subscription`.
- Messages that are too broad to preserve feature boundaries.
- Mixed `egui` and Iced imports that look accidental rather than staged.
- APIs borrowed from outdated Iced examples instead of the pinned docs version.
