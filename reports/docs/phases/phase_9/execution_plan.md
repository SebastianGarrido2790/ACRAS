# Phase 9 — Execution Plan: PD Epsilon Floor for the Monte Carlo Simulation

**Status:** Approved 2026-12-30 (D9-01…D9-04) — Stage 0 ✅ Passed 2026-12-31; Stage 1 ✅ Passed 2026-12-31; Stage 2 ✅ Passed 2027-01-01; Stage 3 ✅ Passed 2027-01-01; Stage 4 ✅ Passed 2027-01-02 with owner sign-off — Phase 9 closed.
**Phase Implementation Plan:** [`implementation_plan.md`](implementation_plan.md)

Sequential stages; each starts only after the previous gate passes.

---

## Stage 0 — Baseline Verification

**Actions:** rebuild test images; full suite + Ruff/Pyright/module-size; record counts (baseline from Phase 8 close: 686 passed / 2 skipped / 89.24%, plus post-close UI commits); confirm §3 anchors; pin PD=0.032 regression percentiles (0.006882 / 0.022468 / 0.061888 @ seed 42).

**Gate:** baseline green, recorded in `stages_evidence.md`. ✅ Passed.

## Stage 1 — Decision Record (ADR-038)

**Actions:** draft ADR-038 in `system_design.md` §3: simulation-input-only floor, ε = 1e-4, symmetric ceiling, snapshot pinning via `SimulationConfig.pd_floor`, rejected alternatives (global PD floor, display-only clamp); owner acceptance recorded before any engine code changes.

**Gate:** ADR-038 accepted. ✅ Passed 2026-12-31 — ADR-038 inserted in system_design.md §3 after ADR-037 (simulation-only floor, ε=1e-4, symmetric, snapshot-pinned; alternatives rejected). Full evidence in stages_evidence.md § Stage 1.

## Stage 2 — Config + Engine Floor

**Actions:**
1. `SimulationConfig.pd_floor: float = 1e-4` (bounded `(0.0, 0.25]`); `params.yaml` sets `pd_floor: 0.0001`.
2. `_scenario_pds`: `pd_eff = min(max(pd, ε), 1−ε)`; remove zero/one degenerate branches (floor subsumes them); band and samples share the floored draw exactly as today.
3. No changes to Tier 1 scoring, rating mapping, or confidence-proxy formulas.

**Falsification:** PD=0.0 → all 10,000 samples > 0 with micro-band ≈ ε-scale percentiles; PD=1.0 symmetric (all < 1.0); PD=0.032 percentiles bit-identical to Stage 0 pin; latency benchmark still < 5.0 ms P95.
**Gate:** engine tests + benchmark green; numerics for non-degenerate PDs unchanged. ✅ Passed 2027-01-01 — PD=0 floored micro-band, PD=1 symmetric, PD=0.032 pin bit-identical; simulation/perf suites green. Full evidence in stages_evidence.md § Stage 2.

## Stage 3 — Disclosure & Chart Consistency

**Actions:**
1. Trace page: extend “What the scoring model returns” — simulation floors PD at 0.01% (and caps at 99.99%) so stress futures remain visible; chart note states the applied floor from the snapshot.
2. M1 recompute cross-check must still pass for new records (floored draw is the same helper); legacy records (band 0/0/0, no `pd_floor` in snapshot → default applies only to *new* draws; displayed band remains the stored one, cross-check compares recompute-with-floor vs stored and reports mismatch honestly for pre-floor records — or better: recompute uses snapshot floor, defaulting to 0.0-equivalent behavior when absent).

   Implementation choice to settle in-stage: snapshot-absent `pd_floor` defaults to the field default (1e-4) for *new* snapshots; legacy record charts recompute with the stored snapshot value (absent ⇒ treat as no-floor legacy draw) so historical charts stay truthful. Pin whichever is chosen with a test.
3. Full suite + static checks.

**Gate:** disclosure text live; legacy vs floored charts both truthful; suite green. ✅ Passed 2027-01-01 — trace/chart disclose the applied floor (or pre-floor legacy origin); canonical exclusion preserves legacy digests; focused suites 52 passed. Full evidence in [`stages_evidence.md` § Stage 3](stages_evidence.md#stage-3---disclosure--chart-consistency).

## Stage 4 — Validation & Sign-Off

**Actions:** final full run; PIR (short form) in `implementation_plan.md`; `system_design.md` Phase 9 row; roadmap Phase 9 → Complete; runbook note; owner sign-off.

**Gate:** exit criteria evidenced, no unresolved High findings, owner sign-off recorded. ✅ Passed 2027-01-02 with owner sign-off — final run 690 passed/2 skipped/89.26%, static checks clean, ADR-038 consolidated, PIR complete, system_design/roadmap/runbook updated. **Owner sign-off recorded 2027-01-02.** Full evidence in stages_evidence.md § Stage 4.

---

## Stage Index

| Stage | Name | Depends on | Gate |
| --- | --- | --- | --- |
| 0 | Baseline verification | Phase 8 close | ✅ Passed 2026-12-31 |
| 1 | ADR-038 decision record | 0 | ✅ Passed 2026-12-31 |
| 2 | Config + engine floor | 1 | ✅ Passed 2027-01-01 |
| 3 | Disclosure & chart consistency | 2 | ✅ Passed 2027-01-01 |
| 4 | Validation & sign-off | 3 | ✅ Passed 2027-01-02 (owner sign-off recorded) |

## Global controls

- Tier 1 output is never floored — the scored PD in every report/band input stays the model’s truth; only the simulation draw is floored.
- Non-degenerate numerics must not move (Stage 0 regression pin is a stop-the-line check).
- Legacy records must render as recorded (no retroactive flooring of history).
- ε is configuration, not UI: no operator control may change it per run.
