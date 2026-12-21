# ACRAS MVP UI refresh

## Summary

Restyle the existing server-rendered dashboard so analysts can submit an assessment, scan its result, and find cases needing review more easily. Keep the work presentation-only: preserve current routes, payloads, calculations, and read-only review behavior.

## Implemented

- Replaced browser-inherited styling with a light-first neutral palette, stronger typography and spacing, visible focus states, labeled status treatments, and narrow-screen rules. No frontend dependency or framework was added.
- Grouped assessment inputs, replaced several raw field labels with readable labels, added guidance, and moved full JSON entry into a collapsed advanced section.
- Added execution-mode guidance and client-side locking for profile fields during `offline_replay`; fields become editable in `live_gateway`. Replay continues to use the unchanged checked-in preset.
- Improved report scanability for risk summary, human-review state, persona interpretations, and provenance. Added horizontally scrollable wrappers for wide report, queue, recent-run, and trace tables.
- Clarified queue copy and updated dashboard view tests for changed labels and replay controls.

## Follow-up from visual review

- A pre-fix split-screen screenshot showed a dark canvas and horizontal overflow around the preset selector at ~600–800 px pane widths.
- Fix applied (`54b2a2b`): explicit light page-canvas colors on `html`/`body`, constrained form controls and grid children (`min-width: 0`, `max-width: 100%`), long preset text wrapping (`white-space: normal`, `overflow-wrap: anywhere` on `#preset-select`), a split-pane breakpoint (`42.01rem–52rem`), and cache-busting version queries on `styles.css` and `app.js` (`?v=20261221-1`).
- Verified 2026-12-21: containers rebuilt via `launch_app.bat`; in-app browser inspection at 1000 px viewport — computed `html`/`body` background `rgb(244, 247, 248)`, no horizontal overflow on `/` or `/queue`, preset select wraps, and `offline_replay` locking disables the company/profile inputs. A rendered check at split-pane width is still pending: the browser tooling offers no viewport resize and the dashboard CSP (`frame-ancestors 'none'`) blocks iframe-based width simulation; the breakpoint rules themselves are covered by source inspection.
- Focused tests run 2026-12-21: dashboard view/app/API/security/replay suites — **54 passed**; Ruff clean.

## Interfaces and constraints

- No public API, schema, route, or persistence changes.
- Keep Jinja auto-escaping and existing validation/error behavior. Do not alter assessment or escalation logic.
- Focus the visual pass on the assessment and report screens while applying the same styling to the rest of the workflow.

## Validation and acceptance

- Preserve dashboard view, replay, and security expectations: mode badges, governance notices, escaped content, incomplete-run handling, and read-only queue behavior.
- Review assessment, report, queue, trace, and error screens at desktop and split-screen widths. Check that content fits its pane, form controls wrap, keyboard focus remains visible, and status meaning does not rely on color alone.

## Assumptions

- Use the light-first theme and cover the current dashboard workflow.
- In `offline_replay`, prevent edits that the backend would reject; retain editable fields in `live_gateway`.
