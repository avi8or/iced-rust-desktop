# Desktop Platform Patterns

This file is for direction, not imitation. Use it when choosing between equally valid Iced layouts.

## Cross-Platform Baseline

- Keep the primary workflow visible without depending on hover-only discovery.
- Respect standard desktop expectations: keyboard shortcuts, clear focus, resizable windows, and persistent navigation for multi-step tasks.
- Favor content-first layouts over decorative chrome.

## macOS

- Sidebars, split views, and restrained toolbars usually feel more native than crowded command ribbons.
- Put persistent navigation on the left and detail or inspector content on the right when the task benefits from comparison.
- Modal interruptions should be rare and focused.

## Windows

- Commands can be more explicit and labeled.
- Clear top-level actions, settings surfaces, and keyboard-accessible controls matter more than visual minimalism.
- Dense business workflows benefit from strong grouping, visible filters, and obvious apply/reset actions.

## Linux And GNOME-Like Environments

- Simpler header and toolbar structures generally fit better than highly customized chrome.
- Prefer straightforward content regions and avoid unnecessary nesting.
- Keep behavior predictable across theme and distro differences.

## Accessibility And Internationalization

- Plan for larger text, longer translated strings, and input method editors early.
- Do not assume pointer-first interaction.
- Treat contrast, focus visibility, and shortcut discoverability as first-class requirements.
