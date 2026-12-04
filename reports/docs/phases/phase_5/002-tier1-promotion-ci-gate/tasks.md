# Tasks — 002 Tier 1 Promotion CI Gate

**Status:** APPROVED — owner approved 2026-12-02. Stage 2 authorized 2026-12-04; T1G-T01…T04 implemented, Gate 2 pending remote CI evidence.

Phase-level order and gates are controlled by [`../execution_plan.md`](../execution_plan.md). These tasks implement only P5-02.

## T1G-T01 — Add passing export-path control ✅ **Complete 2026-12-04**

- **Objective:** Prove the gate is not permanently closed and the existing export path accepts a control satisfying both approved thresholds.
- **Requirements:** P5-T1-01/04.
- **Scope:** Call `promote_and_export_model` with deterministic vectors, current config, MLflow disabled, an unfitted serializable test model, and a temporary output path.
- **Dependencies:** Approved P5-02 plan.
- **Affected components:** `tests/unit/test_model_promotion.py`.
- **Done when:** The gate result passes and a bundle is written only inside `tmp_path`; no model fit or prediction occurs.
- **Validation:** `uv run pytest tests/unit/test_model_promotion.py -q -k export_control` — 6 passed; the passing control asserts both thresholds, a temporary bundle, and that the model remains unfitted.
- **Evidence:** Synthetic 50/50 labels with probabilities `0.01`/`0.99` pass Brier and AUC and write only `tmp_path/passing_control.joblib`.

## T1G-T02 — Prove both failure modes stop before export ✅ **Complete 2026-12-04**

- **Objective:** Prove calibration and discrimination failures each block the real export boundary.
- **Requirements:** P5-T1-02/03/05.
- **Scope:** Add a high-AUC/miscalibrated control and a calibrated/chance-AUC control; each calls `promote_and_export_model`.
- **Dependencies:** T1G-T01; approved threshold configuration.
- **Affected components:** `tests/unit/test_model_promotion.py`.
- **Done when:** Both calls raise `PromotionGateError`; neither creates the requested output artifact; controls require no processed parquet, DVC, or training.
- **Validation:** Focused `-k export_control` run executes both controls with no `processed_data_dir` fixture, no skip, and no artifact.
- **Evidence:** High-AUC/miscalibrated (AUC 1.0, Brier ~0.608) and calibrated/chance-AUC (Brier ~0.0291, AUC 0.5) both raise `PromotionGateError`; neither output path exists.

## T1G-T03 — Verify invalid input fails closed ✅ **Complete 2026-12-04**

- **Objective:** Prove malformed or missing evaluation inputs cannot reach artifact export.
- **Requirements:** P5-T1-03 and constraints/error behavior.
- **Scope:** Exercise empty, length-mismatched, and out-of-range input through the promotion boundary where applicable; assert an exception/rejection and no output artifact.
- **Dependencies:** T1G-T01/T02.
- **Affected components:** `tests/unit/test_model_promotion.py`; reuse validation cases in `tests/unit/test_promotion_gate.py`.
- **Done when:** Invalid controls fail closed before artifact creation and do not pass as a valid candidate.
- **Validation:** Parametrized focused test covers empty arrays, length mismatch, and out-of-range probabilities; all raise before export and leave no artifact.
- **Evidence:** No local data or training fixture is used by these controls.

## T1G-T04 — Confirm default CI collection and regression ✅ **Local complete 2026-12-04; remote CI pending**

- **Objective:** Verify the new export controls run under the repository's default CI pytest command and do not disturb existing tests.
- **Requirements:** P5-T1-03/04/06.
- **Scope:** Run focused tests, then the default suite; inspect only necessary CI changes. The current workflow runs `uv run pytest tests/ -v`, so no workflow edit is planned unless Stage 0 evidence shows otherwise.
- **Dependencies:** T1G-T01…T03; Phase 5 Stage 0 gate.
- **Affected components:** `tests/unit/test_model_promotion.py`; `.github/workflows/ci.yml` only if required by verified collection evidence and approved change control.
- **Done when:** Both negative controls execute in clean CI, pass control remains green, and the suite reports no synthetic score as a model-quality result.
- **Validation:** `uv run pytest tests/unit/test_promotion_gate.py tests/unit/test_model_promotion.py -q` — 16 passed; `uv run pytest tests/ -q` — 440 passed / 5 skipped. Ruff, Pyright, and module-size checks passed. The export controls are collected by the default `tests/` path and use no data/training fixture.
- **Evidence:** No workflow change is needed. Actual GitHub Actions execution has not been observed, so Gate 2 remains open pending remote CI evidence. Synthetic vectors are labeled as gate-behavior evidence only.

## Traceability

| Requirement | Task | Validation |
| --- | --- | --- |
| P5-T1-01/04 | T1G-T01/T04 | Passing gate case collected in CI |
| P5-T1-02/05 | T1G-T02 | Both metric failures block before artifact output |
| P5-T1-03 | T1G-T02/T03/T04 | Clean-checkout test is dataset-independent; invalid input fails closed |
| P5-T1-06 | T1G-T04 | Results labeled as synthetic gate-behavior evidence |
