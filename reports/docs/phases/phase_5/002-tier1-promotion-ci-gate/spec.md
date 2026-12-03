# Feature Specification — 002 Tier 1 Promotion CI Gate

**Status:** DRAFT — owner approval required before planning or implementation.
**Phase:** Phase 5 — Evaluation Harness & Governance Gates
**Feature ID:** P5-02

## 1. Context and Objective

Tier 1's pure Brier/AUC gate and artifact-export guard already exist. The pure negative control runs in the test suite, but the export-path test depends on processed data and may skip in a clean CI checkout.

**Objective:** prove in ordinary, dataset-independent CI that a candidate failing either approved metric cannot cross the existing artifact-export boundary.

## 2. Scope

### In scope

- Exercise the existing promotion gate and export guard with deterministic controls.
- Prove both a passing control and a high-discrimination/miscalibrated failing control.
- Ensure the negative control executes in clean CI without training or DVC retrieval.

### Out of scope

- Retraining, candidate reselection, changing thresholds, changing the frozen serving artifact, or creating a new model promotion mechanism.
- A new statistical estimate for the current model.
- Full DVC reproduction in each PR.

## 3. Requirements

- **P5-T1-01:** Promotion MUST require both Brier `<= 0.030` and ROC-AUC `>= 0.850`, as currently configured and approved.
- **P5-T1-02:** If either required metric fails, the production promotion/export path MUST reject the candidate before writing the promoted artifact.
- **P5-T1-03:** CI MUST exercise the actual promotion guard with deterministic inputs and MUST NOT depend on locally generated processed parquet, a live model fit, DVC remote access, or provider credentials.
- **P5-T1-04:** CI MUST include a passing control and a failing control so a permanently closed or bypassed gate is observable.
- **P5-T1-05:** A control test MUST fail if the high-AUC/miscalibrated candidate is allowed to export.
- **P5-T1-06:** Results MUST be described as gate-behavior evidence, not evidence of current model calibration or population performance.

## 4. Constraints and Error Behavior

- The frozen Phase 1 model and thresholds remain unchanged.
- No output artifact may remain after the failing control.
- MLflow, data pulls, and model training are not prerequisites for the negative control.
- Invalid or missing test inputs must fail closed; they must not be interpreted as a passing gate.

## 5. Acceptance Criteria

1. The passing control reaches the gate's success path with both thresholds met.
2. The deliberately miscalibrated, high-AUC control is rejected by the export path.
3. The failing control produces no promoted artifact.
4. The control executes in a clean CI environment and is not skipped for missing local data.
5. No threshold, training, model artifact, or Tier 1/Tier 2 serving behavior changes.

## 6. Definition of Done

The existing dual gate is exercised through its promotion boundary in default CI in both directions, with no dataset dependency or skipped negative-control path. Evidence and limitations are recorded.

## 7. Clarification Gate

The current branch-protection policy has not been inspected. The workflow may be demonstrated to fail on a failed check; do not claim it blocks merges unless the required-check policy is verified.

## References

- [Phase 5 decisions](../implementation_plan.md)
- [Phase 5 execution plan](../execution_plan.md)
- [PRD FR12](../../../grounding/prd.md)
- [Tier 1 gate implementation](../../../../../src/pipelines/training/promotion_gate.py)
- [Tier 1 promotion path](../../../../../src/pipelines/training/promote.py)
- [Tier 1 calibration disclosure](../../../evaluations/tier1_calibration_disclosure.md)
