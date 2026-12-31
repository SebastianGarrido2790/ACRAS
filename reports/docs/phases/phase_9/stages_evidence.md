# Phase 9 — Stage Evidence

**Phase:** 9 — PD Epsilon Floor for the Monte Carlo Simulation
**Status:** Stage 0 passed 2026-12-31; Stage 1 passed 2026-12-31 — Stage 2 next.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Baseline Verification | ✅ Passed — 2026-12-31 | This record |
| 1 | ADR-038 Decision Record | ✅ Passed — 2026-12-31 | This record |
| 2 | Config + Engine Floor | Not started | — |
| 3 | Disclosure & Chart Consistency | Not started | — |
| 4 | Validation & Sign-Off | Not started | — |

---

## Stage 0 — Baseline Verification

**Date:** 2026-12-31
**Baseline commit:** `f46022d` (Phase 9 plan approval; HEAD before edits).

### Verification results (observed)

| Check | Result |
| --- | --- |
| Fresh image builds (`acras-tier1:stage7`, `acras-dashboard:stage7`) | Clean |
| `uv run pytest -q --cov=src --cov-report=term` | **`686 passed, 2 skipped, 89.24%`** (204.62 s) — identical counts to Phase 8 close (Stage C) |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS |
| Regression pin PD=0.032 @ seed 42 | `(0.006882, 0.022468, 0.061888)` — matches plan pin exactly |

### Anchor check (§3 of implementation plan)

Degenerate branches present in `engine.py` (`_scenario_pds` zeros/ones + band mirror); `SimulationConfig` snapshotted per record; band derives from the shared `_scenario_pds` draw. No drift from plan assumptions.

### Gate

✅ **Passed 2026-12-31.** Baseline green and identical to Phase 8 close; regression pin reproduced. Stage 1 (ADR-038) authorized per execution plan.

---

## Stage 1 - ADR-038 Decision Record

**Date:** 2026-12-31
**Baseline:** Stage 0 at commit `0410a97`.

### Changes

| Artifact | Change |
| --- | --- |
| `reports/docs/architecture/system_design.md` §3 | ADR-038 inserted after ADR-037 (sole diff: +3 lines). Decision: simulation-input-only floor ε = 1e-4, symmetric 1−ε ceiling, pinned via `SimulationConfig.pd_floor`; global PD floor and display-only clamp explicitly rejected with reasons. Status: Accepted 2026-12-30 (owner-approved with Phase 9 plan). |

### Verification

- Diff review: only the ADR-038 block added; no existing ADR text altered (ledger immutability preserved).
- Gate criteria from execution plan: ADR drafted + indexed; owner acceptance on record (D9-01..D9-04 approved 2026-12-30 in implementation plan).

### Gate

Passed 2026-12-31. Stage 2 (config + engine floor) authorized per execution plan.
