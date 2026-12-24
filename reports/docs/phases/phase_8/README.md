# ACRAS Phase 8 — Governed Customization & User Preferences

**Status:** Planned 2026-12-23 — not started. Decisions D8-01/D8-02 recorded below; implementation requires owner approval of this plan.

## Purpose

Let users tailor *how the application is used* without ever letting presentation preferences — or convenience controls — silently change a credit outcome. Delivered in two phases inside Phase 8:

- **Phase A — Presentation preferences (zero audit impact):** display settings, report view options, saved queue views, record export.
- **Phase B — Governed execution profiles (real-portfolio controls):** named threshold profiles and certified model presets, stamped into every audit record so any run remains reproducible and auditor-defensible.

## Contents

- `implementation_plan.md` — approved decisions (D8-01 real-portfolio use, D8-02 auditor transparency), scope boundaries, current-state anchors.
- `execution_plan.md` — sequential stages 0, A1–A3, B1–B4, C (close-out), each with gate and falsification criteria.

## Non-negotiable boundaries (carried from prior phases)

- INV-1/INV-3: model selection can only ever choose among **promoted, calibration-gated** bundles — never arbitrary files.
- INV-2/INV-4: divergence remains deterministic over structured verdicts; profiles change the *threshold value*, never the mechanism.
- INV-10: no customization may imply approval; non-default profiles are banners, not decorations.
- Offline replay stays exact-preset-only; governed profiles apply to live execution.
- Safety bounds (cost/time/call caps) are display-only, never editable controls.
