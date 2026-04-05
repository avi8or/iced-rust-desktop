# Iced Widget Selection

Choose the simplest surface that matches the job. Verify exact APIs against the pinned Iced docs before writing code.

## Layout

- `row`, `column`, `container`: default building blocks for most screens
- `Responsive`: swap layout strategy when the available size changes materially
- `Grid`: use for aligned forms, property inspectors, and metrics that need column rhythm
- `Stack`: layer overlays, adornments, and transient content without hand-rolled absolute positioning
- `Float`: reserve for anchored transient controls when layering is the real need

## Navigation And Choice

- `ComboBox`: searching and selecting a single value from a longer option set
- Sidebars or tabs: use for mode changes, not one-off actions
- Toolbars: use for global or screen-level commands that benefit from persistent visibility
- Context menus: use for expert secondary actions, never as the only path to a core task

## Content

- `Tooltip`: add supporting detail, shortcut hints, or clarifying copy
- `TextEditor`: use when plain text input grows into a true editing surface
- `Svg`: prefer for scalable diagrams, icons, and technical illustrations
- `Shader`: reserve for graphics where the visual output is part of the product, not for routine chrome

## Theming

- `Themer`: scope a local theme adjustment when the screen genuinely needs it
- Global theme changes belong at the app level; do not create many unrelated local style islands

## Selection Heuristics

- If users scan first and act second, optimize hierarchy before adding controls.
- If users repeat the same action many times, favor visible controls over hidden menus.
- If a screen mixes editing and monitoring, separate the read-only region from the mutation region.
- If a layout needs many exceptions, revisit the screen structure before adding more custom styling.
