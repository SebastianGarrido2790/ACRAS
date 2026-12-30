# Phase 9 — Implementation Plan: PD Epsilon Floor for the Monte Carlo Simulation

**Status:** Approved 2026-12-30 (owner decisions below). Implementation authorized at Stage 0.
**Predecessor:** Phase 8 (closed 2026-12-29, owner sign-off).

## 1. Decisions

| ID | Decision | Status |
| --- | --- | --- |
| D9-01 | Floor is applied to the **simulation input only** (`max(PD, ε)`), never to the scored PD. Tier 1 output, rating mapping, and report PD stay truthful at 0.0. | ✅ Owner-approved 2026-12-30 |
| D9-02 | ε = **1e-4** (0.01%) — small enough to remain visibly “safest end”, large enough that stress futures produce a displayable spread. | ✅ Owner-approved 2026-12-30 |
| D9-03 | **Symmetric ceiling** `min(pd, 1−ε)` for PD = 1.0 (same Φ⁻¹ degeneracy at +∞). | ✅ Owner-approved 2026-12-30 |
| D9-04 | The floor value is pinned into every run via `SimulationConfig.pd_floor` (manifest snapshot), so any stored band is explainable from its record alone. Default 1e-4. | ✅ Owner-approved 2026-12-30 |

Explicitly rejected: flooring the scored PD globally (falsifies model output; wide blast radius) and display-only chart clamping (breaks the M1 recompute-vs-stored-band cross-check).

## 2. Scope

**In scope:** `SimulationConfig.pd_floor` + `params.yaml`; `_scenario_pds` floor/ceiling application in `src/tier2_simulation/engine.py`; falsification tests (degenerate positives, symmetric ceiling, non-degenerate regression pins); trace-page disclosure text; ADR-038.

**Out of scope:** Tier 1 model/scoring changes; rating thresholds; confidence-proxy formula changes (values shift negligibly for floored cases — verified, not redesigned); any change to stored historical bands (records are immutable; floor applies to new runs only).

## 3. Current-state anchors (verified 2026-12-30)

- Degenerate branches: `engine.py` `_scenario_pds` returns zeros/ones for PD 0.0/1.0; `run_monte_carlo_simulation` mirrors this for the band.
- Band percentiles derive from the same `_scenario_pds` draw — floor applied there keeps band, samples, and M1 chart mutually consistent.
- `SimulationConfig` is snapshotted into `VersionManifest.simulation` per record — adding a defaulted field keeps legacy records parseable (same pattern as B2 stamps).
- Analyzer checkpoints: PD 0.032 percentiles (0.006882 / 0.022468 / 0.061888 at seed 42) are the regression pin — must be unchanged by the floor.

## 4. Risks

- **Historical comparability:** PD = 0.0 companies get micro-bands instead of 0/0/0 from this phase onward; pre/post records differ by design and the snapshot field explains why.
- **Confidence proxy:** band dispersion for floored cases becomes tiny-but-nonzero; verify no escalation flips for the stable preset in tests.
- **Latency:** floor path must keep the <5 ms P95 budget (benchmark re-check in Stage 2).

## 5. ADR expectation

ADR-038 is expected (hard to reverse once bands are stored under it; surprising without context; real trade-off among floor locations/values). Drafted in Stage 1 for owner acceptance before engine changes.
