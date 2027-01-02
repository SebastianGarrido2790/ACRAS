# Phase 9 — Stage Evidence

**Phase:** 9 — PD Epsilon Floor for the Monte Carlo Simulation
**Status:** Stage 0 passed 2026-12-31; Stage 1 passed 2026-12-31; Stage 2 passed 2027-01-01; Stage 3 passed 2027-01-01; Stage 4 passed 2027-01-02 with owner sign-off — Phase 9 closed.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Baseline Verification | ✅ Passed — 2026-12-31 | This record |
| 1 | ADR-038 Decision Record | ✅ Passed — 2026-12-31 | This record |
| 2 | Config + Engine Floor | ✅ Passed — 2027-01-01 | This record |
| 3 | Disclosure & Chart Consistency | ✅ Passed — 2027-01-01 | This record |
| 4 | Validation & Sign-Off | Passed - 2027-01-02 (owner sign-off recorded) | This record |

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

---

## Stage 2 - Config + Engine Floor

**Date:** 2027-01-01
**Baseline:** Stage 1 at commit `543eb87`.

### Changes

| Area | Change |
| --- | --- |
| `src/config/loader.py` | `SimulationConfig.pd_floor` (default 1e-4, bounded (0, 0.25]); defaulted so pre-Phase-9 snapshots validate. |
| `params.yaml` | `simulation.pd_floor: 0.0001`. |
| `src/tier2_simulation/engine.py` | `_scenario_pds` clamps input to [epsilon, 1-epsilon] (ADR-038); zero/one degenerate branches removed (floor subsumes them); band and samples share the floored draw. |
| `tests/unit/test_pd_floor.py` (new) | Floor falsifications: PD=0 all-positive micro-band with exact recompute match; PD=1 symmetric; PD=0.032 Stage-0 pin unchanged. |
| `tests/unit/test_simulation.py` | Legacy degenerate-band assertions updated to ADR-038 semantics (intentional behavior change). |

### Verification (observed)

- Manual numerics: PD 0.0 -> band (4e-06, 2.8e-05, 0.000183), 10000/10000 positive; PD 0.032 -> (0.006882, 0.022468, 0.061888) pin identical; PD 0.25 unchanged; PD 1.0 -> (0.999828, 0.999973, 0.999997).
- Focused suites: **43 passed** (floor + simulation + sensitivity + perf benchmark + dashboard views + report analysis); Ruff clean; Pyright 0 errors.
- Latency benchmark included in the focused run (perf gate green); full-suite confirmation in Stage 4.

### Gate

Passed 2027-01-01. Engine floor live with non-degenerate numerics bit-identical; Stage 3 authorized per execution plan.

---

## Stage 3 - Disclosure & Chart Consistency

**Date:** 2027-01-01
**Baseline:** Stage 2 commits through `1458096`.

### Legacy-snapshot semantics (chosen + pinned)

Snapshots written before Phase 9 have no `pd_floor` key and revalidate with the field default (1e-4). To keep historical charts truthful, `_distribution_context` detects legacy degenerate bands (stored 0/0/0 or 1/1/1) and recomputes with flooring disabled (pd_floor=0.0), reproducing the draw that produced the stored band; new records use the snapshot floor. The chart note states whichapplied ("with the ADR-038 floor (0.0001) applied" vs "as originally drawn (pre-floor record)").

### Canonical-digest correction (found in Stage 3 verification)

Stage 2's new snapshot field changed canonical bytes for pre-Phase-9 records, breaking digest verification (`AuditIntegrityError` on list). Fixed like B2: `canonical_record_json` excludes `simulation.pd_floor` when it equals the default, preserving legacy bytes/digests; non-default floors remain digest-bound. All 6 local legacy records verify again.

### Changes

| Area | Change |
| --- | --- |
| `src/assessment/audit_store.py` | Canonical exclusion for default pd_floor (legacy digest preservation). |
| `src/tier2_simulation/engine.py` | `_floored_pd` helper; floor<=0 disables flooring (legacy draw semantics). |
| `src/dashboard/views.py` | Legacy-degenerate detection in `_distribution_context`; histogram carries applied `pd_floor` + seed/n. |
| Templates | Trace engine paragraph discloses the 0.01% floor + symmetric cap and that scored PD is never altered; chart note states applied floor or pre-floor legacy; degenerate takeaway mentions Phase 9 visibility. |
| Tests | Legacy no-floor recompute pinned (samples all zero at floor 0.0; snapshot without key validates to default). |

### Verification (observed)

- Focused suites: **52 passed** (floor/simulation/views/audit-store); Ruff clean; Pyright 0 errors.
- Live (rebuilt): legacy run charts unchanged (all-zero, pre-floor note); fresh stable-preset replay run `f8439292...` persists band (3.6e-06, 2.8e-05, 0.000183) with legend P10 0.00% / P50 0.00% / P90 0.02% and stored-band match note; scored PD remains 0.0 in the report.

### Gate

Passed 2027-01-01. Disclosure live; legacy and floored charts both truthful; Stage 4 authorized per execution plan.

---

## Stage 4 - Validation & Sign-Off

**Date:** 2027-01-02
**Baseline:** Stage 3 commits through `c71328a`.

### Final validation (observed)

| Check | Result |
| --- | --- |
| Fresh image builds | Clean |
| Full suite (first run) | 688 passed, 2 failed, 2 skipped, 89.26% - failures: leftover legacy degenerate assertion in `test_engine.py` (updated to ADR-038 semantics) + transient dashboard-container failure (passed on isolated re-run) |
| Focused re-run (engine + container) | 10 passed |
| Full suite (final run) | **690 passed, 2 skipped, 89.26%** |
| Ruff / Pyright / module-size | Clean / 0 errors / PASS |
| Numerics spot-check | Stable preset PD 0.0 -> band (4e-06, 2.8e-05, 0.000183); stressed PD 0.006407 -> (0.000805, 0.003510, 0.012883); pin PD 0.032 unchanged |
| ADR consolidation | ADR-038 accepted/indexed; ledger ADR-001–ADR-038 |

### Records updated

| Artifact | Update |
| --- | --- |
| `implementation_plan.md` | §6 PIR complete (no unresolved High; canonical defect from Stage 3 corrected, legacy test updated); §7 closure checklist all Verified except sign-off (pending) |
| `system_design.md` | Phase 9 row Complete; header Phases 0–9 complete (ADR-038 already in §3) |
| `implementation_roadmap.md` | Phase 9 Complete (closed 2027-01-02) with summary; header updated |
| `operations.md` | Epsilon-floor limitation/disclosure note; Phase 9 evidence link |
| `tests/unit/test_engine.py` | Degenerate-case expectations updated to floor semantics |

### Gate

Passed 2027-01-02 with owner sign-off. Final suite green (690 passed / 2 skipped / 89.26%); PIR complete; all close-out records updated. **Owner sign-off recorded 2027-01-02 — Phase 9 closed.**
