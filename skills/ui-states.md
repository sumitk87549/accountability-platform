# Skill: UI States Checklist (run after every new or changed screen)
Verify each, at 360px, 768px and 1280px, in light and dark theme:
- Loading: skeleton matches final layout, no layout shift.
- Empty: friendly copy + one clear next action.
- Error: human message, retry action, no raw errors.
- Success/optimistic: instant feedback, rollback + toast on failure.
- Slow network (throttled) and offline behavior: never stuck, never blank.
- Keyboard: tab order, visible focus, Esc closes sheets/modals.
- Reduced motion respected. Touch targets >= 44px. No horizontal scroll.
- Microcopy: warm, encouraging, firm; accountable, not guilty.
Take screenshots with the browser MCP at all three widths and attach them to the
summary.