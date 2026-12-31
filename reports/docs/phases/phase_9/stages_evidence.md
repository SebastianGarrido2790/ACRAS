# Phase 9 — Stage Evidence

**Phase:** 9 — PD Epsilon Floor for the Monte Carlo Simulation
**Status:** Stage 0 passed 2026-12-31 — Stage 1 not started.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Baseline Verification | ✅ Passed — 2026-12-31 | This record |
| 1 | ADR-038 Decision Record | Not started | — |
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
