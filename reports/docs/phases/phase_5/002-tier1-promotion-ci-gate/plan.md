# Technical Plan — 002 Tier 1 Promotion CI Gate

**Status:** APPROVED — owner approved 2026-12-02. Implementation remains blocked until the Phase 5 execution plan and Stage 0 gate are approved.
**Inputs:** `spec.md`; Phase 5 `implementation_plan.md` D5-02/D5-03; Phase 5 `execution_plan.md`; PRD FR12; INV-3; ADR-003/010/022/027.

## 1. Objective and Scope

Prove that the existing Tier 1 dual promotion gate is enforced by the actual artifact-export function in the default, dataset-independent CI test run.

This feature adds no metric implementation, model training, DVC reproduction, new promotion service, serving behavior, or empirical model-quality estimate.

## 2. Design

### 2.1 Reuse the existing gate and promotion boundary

- The gate remains `evaluate_promotion_gate` using the approved `params.yaml` values: Brier `<= 0.030`, ROC-AUC `>= 0.850`.
- The integration control calls `promote_and_export_model`; it does not duplicate the condition or call the internal checks instead.
- Disable MLflow registration and write only to a per-test temporary directory.
- Use a serializable, unfitted test model object for the pass-path export control; no `fit`, `predict`, data loading, or DVC access is needed. The model is only a serializable payload because this feature validates the gate/export boundary, not inference behavior.
- Retain the existing real-model round-trip test for environments where processed data is present; it is supplementary and may continue to skip in clean CI.

### 2.2 Dataset-independent controls

Use deterministic vectors with the configured thresholds:

| Control | Test shape | Expected gate result | Export behavior |
| --- | --- | --- | --- |
| Pass | Both classes; well-separated probabilities with Brier below `.030` and AUC above `.850` | Pass | A temporary artifact is written |
| Calibration failure | High-AUC ranking with probabilities deliberately shifted high | Fail on Brier despite passing AUC | `PromotionGateError`; no artifact |
| Discrimination failure | Constant base-rate probability with Brier below `.030`, AUC at chance | Fail on AUC despite passing Brier | `PromotionGateError`; no artifact |
| Invalid input | Empty, length-mismatched, or out-of-range evaluation vectors | Reject/fail closed | Exception; no artifact |

These vectors are synthetic gate controls. Their scores are not model-quality measurements. The model's existing selection-leakage and calibration disclosure remain unchanged.

### 2.3 CI integration

The existing CI test job runs `uv run pytest tests/ -v`; place the new test(s) in the existing test tree so normal CI collects them. No new workflow job, data download, secret, dependency, DVC stage, or branch-protection change is proposed.

Stage 0 verifies the required-status-check policy before anyone claims a failed job blocks merges. A failing test job is evidence of a failing CI status, not by itself evidence of a protected merge.

## 3. Inputs and Control Flow

1. Load `ProjectParams`/approved gate thresholds.
2. Construct labels and probabilities in the test.
3. Build a minimal `ModelEvaluationResult` with a serializable, unfitted test model and a `YeoJohnsonTransformer`; do not fit or invoke either.
4. Call `promote_and_export_model(..., register_in_mlflow=False, output_bundle_path=tmp_path/...)`.
5. Assert the pass case returns a passing result and temporary bundle; for each fail case assert `PromotionGateError` and absence of the output bundle.
6. Remove temporary files through pytest's `tmp_path` lifecycle; no repository artifact persists.

## 4. Affected Components

- Extend `tests/unit/test_model_promotion.py` with clean-checkout-safe export-boundary controls.
- Reuse `tests/unit/test_promotion_gate.py` for the existing pure pass/fail controls; add only missing assertions if necessary.
- No changes expected to `src/pipelines/training/promotion_gate.py`, `promote.py`, `params.yaml`, `dvc.yaml`, `.github/workflows/ci.yml`, or serving code.

If test typing/serialization requires changing production interfaces, stop and return for a decision rather than expanding the feature silently.

## 5. Testing and Validation Strategy

- Focused: `uv run pytest tests/unit/test_promotion_gate.py tests/unit/test_model_promotion.py -q`.
- Default CI-equivalent: `uv run pytest tests/ -v`; confirm the dataset-independent controls are collected and not skipped.
- Full quality validation at Phase 5 Stage 6: Ruff, Pyright, module-size check, and full test suite.
- Confirm fail cases leave no temporary artifact and the pass control reaches the export path.
- Preserve and exercise malformed-input tests; invalid/missing arrays must not reach export.
- Preserve the existing data-dependent integration test; do not weaken or delete it to make clean CI green.
- No live model/provider, DVC remote, MLflow service, raw data, or training run is part of the controls.

## 6. Security, Observability, and Recovery

- Use only synthetic labels/probabilities.
- Disable external MLflow registration explicitly.
- Temporary exports use `tmp_path` and are not checked in.
- Test output records the gate reason and whether an artifact existed; no PII or credentials are involved.
- Recovery is limited to the test changes; no serving artifact or model/config state changes.

## 7. Traceability and Risks

| Requirement | Plan coverage | Evidence |
| --- | --- | --- |
| P5-T1-01/04 | §2.1/2.2 | Configured dual thresholds; positive and both negative controls |
| P5-T1-02/05 | §2.1/2.2/3 | Production export function blocks before writing |
| P5-T1-03 | §2.3/5 | Clean CI collection with no data/training/DVC dependency |
| P5-T1-03 (invalid inputs) | §2.2/5 | Invalid vectors fail before artifact export |
| P5-T1-06 | §2.2/6 | Synthetic controls labeled as gate-behavior evidence only |

**Risk:** a test could pass through the pure function while the export path bypasses it. The integration controls call `promote_and_export_model` and assert file effects to cover that seam.

## 8. Decisions and Approval

- **Recommended:** extend the existing test module and default CI pytest job; do not create a separate CI workflow.
- **No new ADR proposed.** The plan implements the existing Tier 1 gate and export boundary.

**Approval:** Owner approved 2026-12-02. Tasks are approved for the P5-02 scope but do not begin until the Phase 5 execution plan and Stage 0 gate are approved.
