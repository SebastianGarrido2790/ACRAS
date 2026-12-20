# ACRAS MVP UI refresh

## Summary

Restyle the existing server-rendered dashboard so analysts can submit an assessment, scan its result, and find cases needing review more easily. Keep the work presentation-only: preserve current routes, payloads, calculations, and read-only review behavior.

## Implementation changes

- Use a light-first, neutral palette with clearer typography, spacing, focus states, and responsive layouts. Keep the existing FastAPI/Jinja/CSS/JavaScript stack; add no frontend framework or dependency.
- Refine the assessment flow with friendlier field labels, short guidance, grouped inputs, and a visually secondary advanced JSON area. Make execution mode and its consequences clear: replay presets are read-only; editable inputs are for live mode. Preserve the required offline replay badge.
- Make report status, human-review state, PD range, and divergence easy to scan. Keep persona rationale, provenance, trace details, and governance disclosures available without suggesting that a successful run approves a loan.
- Improve queue, trace, recent-run, and error-page readability, including narrow-screen handling for tables and long values.

## Interfaces and constraints

- No public API, schema, route, or persistence changes.
- Keep Jinja auto-escaping and existing validation/error behavior. Do not alter assessment or escalation logic.
- Focus the visual pass on the assessment and report screens while applying the same styling to the rest of the workflow.

## Test plan

- Preserve existing dashboard view, replay, and security expectations, including mode badges, governance notices, escaped content, incomplete-run handling, and read-only queue behavior.
- Review assessment, report, queue, trace, and error screens at desktop and narrow viewport widths. Check keyboard focus and that status meaning remains clear without relying on color alone.

## Assumptions

- Use the recommended light-first theme and cover all current dashboard screens.
- In `offline_replay`, prevent edits that the backend would reject; retain editable fields in `live_gateway`.
