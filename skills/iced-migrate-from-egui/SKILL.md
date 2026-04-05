---
name: iced-migrate-from-egui
description: Refactor a Rust desktop app from egui or eframe toward Iced using staged migration steps and version-aware docs lookups.
---

# Iced Migrate From egui

Use this skill when the current app already uses `egui` or `eframe` and the target is Iced.

If a migration step is mainly about navigation, density, interaction polish, or platform fit, pair it with `iced-desktop-ux`.

## Workflow

1. Call `resolve_workspace_context` to confirm the current UI stack.
2. Inventory the app before editing: windows, panels, screens, custom widgets, async flows, and shared state.
3. Use `search_iced_items` for target Iced APIs, `search_crate_items` for workspace dependency APIs, and `search_rust_docs` for runtime, ownership, and compiler details.
4. Migrate shell and state flow first, then screen-by-screen UI, then styling polish.

## Rules

- Do not translate widget-for-widget by default.
- Convert immediate-mode interaction into explicit Iced state, `Message`, `update`, and `view` structure.
- Keep mixed `egui` and Iced usage intentional. Transitional overlap is allowed, but it should be bounded to a feature or screen.
- When replacing crates or helpers, use `search_crates` and `get_crate_metadata` instead of naming replacements from memory.

## Mapping Guidance

- egui panel trees become explicit screen or layout composition in Iced.
- egui callback-heavy mutation becomes message emission plus update handling.
- Runtime side effects move into `Task` and `Subscription`, not the view layer.
