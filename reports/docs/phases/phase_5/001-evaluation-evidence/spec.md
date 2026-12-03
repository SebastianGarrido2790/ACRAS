# Feature Specification — 001 Evaluation Evidence

**Status:** APPROVED — owner approved 2026-12-02; planning authorization only.
**Phase:** Phase 5 — Evaluation Harness & Governance Gates
**Feature ID:** P5-01

## 1. Context and Objective

Phase 5 needs evidence to verify two different controls: Tier 1 probability calibration/discrimination and Tier 3 persona divergence. They use different labels and cannot share one score. The existing SC-01…SC-05 files are synthetic evidence bundles with recorded persona verdicts; they are not a labeled default-outcome sample.

**Objective:** define and maintain separate, versioned evidence for model gate controls and Tier 3 converge/diverge evaluation, with enough provenance to reproduce each result and state its limitations.

## 2. Scope

### In scope

- Distinct Tier 1 labeled evaluation/control evidence and Tier 3 persona golden cases.
- Version identity, provenance, labels, and expected outcomes for each case.
- A minimal shared evaluation-run record linking evidence version, candidate/config version, results, and limitations.
- Reuse of Phase 4 fixtures as seed cases where coherent with the approved labels.

### Out of scope

- A claim that the public-company dataset represents SME lending populations.
- Treating synthetic inputs as actual observed default outcomes.
- A Tier 1 retrain, new dataset acquisition, or independent population-quality claim.
- Provider calls in routine CI.

## 3. Requirements

- **P5-EV-01:** Tier 1 calibration evidence and Tier 3 persona-evaluation evidence MUST remain separately labeled and scored.
- **P5-EV-02:** A Tier 1 Brier score MUST use observed binary labels and candidate probabilities; synthetic gate controls MUST be reported as gate-sensitivity tests, not model-quality estimates.
- **P5-EV-03:** Each Tier 3 case MUST have a stable identifier, evidence provenance, expected converge/diverge label, and a concise labeling rationale.
- **P5-EV-04:** Each evaluation result MUST identify the evidence-set version and the relevant model/config/prompt version; missing version information MUST prevent a promotion-ready result.
- **P5-EV-05:** Tier 3 offline replay MUST be deterministic and MUST NOT call an external provider.
- **P5-EV-06:** Evaluation evidence MUST contain only synthetic/public data; no real borrower PII.
- **P5-EV-07:** The intended Tier 3 set is approximately 20–40 cases per the PRD; the exact composition and data source remain subject to the feature plan and approved evidence.

## 4. Constraints and Risks

- The current Phase 1 test split has documented selection leakage. Reusing it may exercise control flow, but MUST NOT be described as an independent final quality estimate.
- Tier 3 labels are authored expectations, not external truth; report authorship and limitations.
- A small golden set supports engineered control checks, not statistical population inference.
- Storage and clean-clone availability must follow the approved DVC/CI boundary; this spec does not authorize remote provisioning or `dvc repro`.

## 5. Acceptance Criteria

1. Tier 1 and Tier 3 evidence are separate assets with distinct label semantics.
2. Invalid, duplicate, unlabeled, or unversioned case records are rejected or explicitly excluded with a recorded reason; they are never silently dropped.
3. A Tier 3 evaluation result is reproducible from its recorded evidence and candidate/config versions.
4. No synthetic persona case is used as the truth label for Brier/calibration scoring.
5. The evidence is synthetic/public and carries the project dataset caveat and selection-leakage limitation where applicable.

## 6. Definition of Done

The evidence contract and initial datasets are approved, versioned, validated, and referenced by the Tier 1/Tier 3 SDDs. Results are reproducible offline, with provenance and limitations recorded. No claim exceeds what the labels support.

## 7. Clarification Gate

- **Resolved — Tier 1 evidence:** use deterministic synthetic arrays only for gate-sensitivity controls. Do not claim a fresh calibration estimate; retain the existing dataset disclosure and selection-leakage caveat.
- **Resolved — Tier 3 seed-set scope:** begin with 20 synthetic cases, retaining SC-01…SC-05 and covering converge, diverge, threshold/boundary, and incomplete-evidence cases. Incomplete-evidence cases still have valid persona verdicts and a converge/diverge label; runtime worker-failure controls are separate. Expand toward 40 only if the coverage review finds a gap. The feature plan records the initial coverage matrix.

## References

- [Phase 5 decisions](../implementation_plan.md)
- [Phase 5 execution plan](../execution_plan.md)
- [PRD](../../../grounding/prd.md)
- [Phase 4 evidence](../../phase_4/stages_evidence.md)
- [Tier 1 calibration disclosure](../../../evaluations/tier1_calibration_disclosure.md)
