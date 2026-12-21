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

- The app at `127.0.0.1:8080` serves the revised HTML, CSS, and JavaScript, but the supplied split-screen screenshot still shows a dark canvas and horizontal overflow around the preset selector. Split browser panes around 600–800 px wide need another visual pass.
- Explicitly set the page canvas colors, constrain controls and grid children to their containers, allow long preset descriptions to wrap, and verify the layout in split-screen widths. Add a stylesheet asset version if cache inspection shows the browser is using stale CSS.
- Browser visual inspection is still pending. The focused pytest command was attempted but could not run because `uv` is unavailable in the environment.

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
