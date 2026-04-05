---
name: iced-desktop-ux
description: Review or shape an Iced desktop UI for layout, affordances, platform fit, accessibility, and widget choice using official Iced docs plus bundled UX references.
---

# Iced Desktop UX

Use this skill when the task is mainly about layout, interaction design, visual hierarchy, responsiveness, accessibility, or native-feeling desktop behavior in an Iced app.

## Workflow

1. Call `resolve_workspace_context` first to pin the Iced version in use.
2. For any widget or API choice, call `search_iced_items` and then `fetch_official_doc_page` on the exact item before recommending code.
3. Start from the task flow, not the widget list: identify the primary action, supporting actions, failure states, and the densest screen in the feature.
4. Read only the reference file you need:
   - `references/review-checklist.md` for audits and polish passes
   - `references/widget-selection.md` for choosing Iced layout and interaction primitives
   - `references/platform-patterns.md` for macOS, Windows, and Linux desktop fit

## Review Priorities

- Information hierarchy and scanability
- Affordance clarity: hover, pressed, disabled, selected, and error states
- Keyboard flow, focus order, and text entry ergonomics
- Resize behavior for narrow, wide, and high-density desktop windows
- Platform-appropriate navigation, toolbar, dialog, and settings patterns

## Rules

- Prefer built-in Iced widgets first. Only consider `iced_aw` after version compatibility is verified.
- Treat accessibility as part of correctness, not a final polish pass.
- Do not add crates for cosmetic polish by default.
- If a UI recommendation depends on non-Iced crate behavior, verify that API with `search_crate_items` too.
