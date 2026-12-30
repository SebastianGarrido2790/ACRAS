# ACRAS Phase 9 — PD Epsilon Floor for the Monte Carlo Simulation

**Status:** Planned 2026-12-30 — decisions D9-01…D9-04 owner-approved; Stage 0 not started.

## Purpose

Companies the scoring model rates PD = 0.0 exactly (e.g. `SME-MFG-STABLE-001`, AAA) produce an all-zero Monte Carlo band — every simulated future is 0.0 — which reads as an empty/broken chart. Phase 9 floors the *simulation input* at ε = 1e-4 (symmetrically capped at 1−ε) so stress futures show a truthful micro-spread, while the scored PD itself remains untouched and the floor is pinned in every record’s simulation snapshot.

## Contents

- `implementation_plan.md` — decisions D9-01…D9-04, scope, anchors, risks.
- `execution_plan.md` — sequential stages 0–4 with gates and falsification criteria.
