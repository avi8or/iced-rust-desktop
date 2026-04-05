# Iced Desktop UX Review Checklist

Use this when reviewing a screen, flow, or refactor.

## Structure

- The primary action is obvious within three seconds.
- Secondary actions are visually subordinate.
- Dense screens group related controls and separate unrelated controls with spacing, framing, or headings.
- The user can tell what screen they are in and what happens next.

## States

- Empty, loading, success, warning, and error states are all intentional.
- Disabled actions explain why they are disabled.
- Long-running work shows progress, not just a frozen interface.
- Destructive actions require a clear confirmation path.

## Affordances

- Interactive elements look interactive before hover.
- Hover, focus, pressed, selected, and disabled states are visually distinct.
- Small clickable text is avoided for primary actions.
- Tooltips are supplemental, not the only way to understand an action.

## Input And Focus

- The default focus target is sensible.
- Tab order follows visual order.
- Keyboard shortcuts exist for frequent desktop actions.
- Text entry fields have clear labels, validation timing, and recovery guidance.

## Layout

- The window can be resized without making the core flow unusable.
- Very wide layouts do not turn into long scanning problems.
- Narrow layouts degrade by stacking, collapsing, or prioritizing instead of clipping.
- Tables, inspectors, and forms keep labels aligned and readable.

## Accessibility

- Contrast remains readable in light and dark themes.
- Color is not the only status signal.
- Focus is visible without relying on hover.
- The screen remains understandable at larger text sizes and under IME/CJK input.

## Verification

- Use `iced_devtools` when inspection helps explain widget tree or state behavior.
- Use `iced_tester` for interaction-heavy flows that should not regress.
- Verify exact widget APIs against the pinned Iced docs before editing code.
