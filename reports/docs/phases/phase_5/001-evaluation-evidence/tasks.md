# Tasks — 001 Evaluation Evidence

**Status:** APPROVED — owner approved 2026-12-02. EV-T01…EV-T05 complete; Stage 1 / Gate 1 passed 2026-12-04.

Phase-level order and gates are controlled by [`../execution_plan.md`](../execution_plan.md). These tasks implement only P5-01 and do not replace phase stages.

## EV-T01 — Add the test-only evaluation record validator ✅ **Complete 2026-12-03**

- **Objective:** Parse and validate the Tier 1 control records and Tier 3 case manifest without changing `EvidenceBundle`.
- **Requirements:** P5-EV-01/03/04/05.
- **Scope:** Add a minimal typed contract and loader in `tests/evaluation_support.py`.
- **Dependencies:** Approved P5-01 `spec.md` and `plan.md`.
- **Affected components:** `tests/evaluation_support.py`.
- **Done when:** Unknown labels, missing version metadata, duplicate IDs, and missing fixture references are rejected; existing v2 bundles still validate unchanged.
- **Validation:** `uv run pytest tests/unit/test_evaluation_evidence.py -q` — 19 passed; `uv run ruff check tests/evaluation_support.py tests/unit/test_evaluation_evidence.py` — passed; `uv run pyright` — 0 errors/warnings; module-size check — passed.
- **Evidence:** Test-first red collection failed because `tests.evaluation_support` did not yet exist; after adding the validator/loader, the focused suite passed. Existing EvidenceBundle v2 fixtures load unchanged.

## EV-T02 — Version Tier 1 gate-control cases ✅ **Complete 2026-12-03**

- **Objective:** Store a separate deterministic synthetic control asset for gate-sensitivity tests.
- **Requirements:** P5-EV-01/02.
- **Scope:** Add `tests/fixtures/tier1_gate_controls.json` with a pass control and a high-discrimination/miscalibrated control; label the asset explicitly as synthetic gate evidence.
- **Dependencies:** EV-T01; P5-02 promotion-path test consumes this asset.
- **Affected components:** `tests/fixtures/tier1_gate_controls.json`; Tier 1 test consumer identified in P5-02 tasks.
- **Done when:** Both cases have binary labels and predicted probabilities in range; no record implies independent model-quality evidence.
- **Validation:** `uv run pytest tests/unit/test_promotion_gate.py tests/unit/test_evaluation_evidence.py -q` — 26 passed; Ruff passed; Pyright 0 errors/warnings; module-size check passed.
- **Evidence:** Three versioned synthetic controls load and match their expected pass, calibration-fail, and discrimination-fail outcomes. Two existing MLflow/Pydantic deprecation warnings were emitted; no failures.

## EV-T03 — Build the initial Tier 3 golden manifest ✅ **Complete 2026-12-03**

- **Objective:** Create the approved initial 20-case set with explicit divergence and review labels.
- **Requirements:** P5-EV-03/04/06/07.
- **Scope:** Retain SC-01…SC-05; add cases to reach 20 across clear convergence, engineered divergence, threshold/boundary behavior, confidence-only review, evidence gaps, and incomplete-evidence scenarios with valid verdicts. Record rationale and provenance. Do not exceed 40 without a documented coverage gap.
- **Dependencies:** EV-T01; approved P5-01 plan and coverage matrix.
- **Affected components:** `tests/fixtures/tier3_golden_manifest.json`; existing `sc_01…sc_05_bundle.json` are reused unless an integrity defect is demonstrated and approved for correction.
- **Done when:** Exactly 20 uniquely identified cases are present initially; each references a valid v2 bundle and carries its case class, expected divergence, expected review reasons, rationale, provenance, and set version. Runtime worker-failure cases are not mislabeled as divergence observations.
- **Validation:** `uv run pytest tests/unit/test_evaluation_evidence.py -q` — 24 passed; full suite — 426 passed / 5 skipped; Ruff passed; Pyright 0 errors/warnings; module-size check passed. The manifest integrity test verifies 20 unique SC-01…SC-20 cases, all six case classes, `EvidenceBundle` v2/provenance coherence, and that every authored divergence/review label matches the deterministic divergence, Tier 1 confidence, and escalation results. Owner review of labels and rationales remains pending.
- **Evidence:** `tests/fixtures/tier3_golden_manifest.json` version `tier3-golden-v1` references `sc_01…sc_20_bundle.json`; SC-01…SC-05 are retained unchanged. No Tier 1/Tier 2 or `EvidenceBundle` schema change.

## EV-T04 — Prove evidence separation and fail-closed validation ✅ **Complete 2026-12-04**

- **Objective:** Ensure invalid evaluation evidence cannot silently enter either evaluator.
- **Requirements:** P5-EV-01/02/05/06; acceptance criteria 1–5.
- **Scope:** Add `tests/unit/test_evaluation_evidence.py` covering asset separation, label reason distinctions, malformed entries, and deterministic loading.
- **Dependencies:** EV-T01…EV-T03.
- **Affected components:** `tests/unit/test_evaluation_evidence.py`.
- **Done when:** A Tier 3 synthetic case cannot be used as a Tier 1 calibration label; a confidence-only review is not counted as divergence; malformed evidence fails.
- **Validation:** `uv run pytest tests/unit/test_evaluation_evidence.py -q` — 32 passed; full suite — 434 passed / 5 skipped; Ruff passed; Pyright 0 errors/warnings; module-size check passed. `git status` after the suite showed only the intended test-file change; no tracked GX suite or DVC data was modified.
- **Evidence:** Cross-loading Tier 1 and Tier 3 assets fails; Tier 3 records reject `y_true`/`y_prob`; SC-05 is a confidence-only review, not divergence; SC-04 remains converge with no divergence reason; empty rationale and bundles without recorded verdicts fail closed; repeated loads preserve order and metadata.

## EV-T05 — Record corpus provenance and limitations ✅ **Complete 2026-12-04**

- **Objective:** Make the initial evidence set reviewable and prevent overclaiming.
- **Requirements:** P5-EV-04/06/07.
- **Scope:** Record case-set version, label-review outcome, public-dataset caveat, selection-leakage caveat, and any excluded cases in the Phase 5 execution plan's Stage 1 record.
- **Dependencies:** EV-T04; Stage 1 evidence review.
- **Affected components:** `reports/docs/phases/phase_5/execution_plan.md` Stage 1 record.
- **Done when:** The stage record identifies the exact asset versions and says explicitly that authored synthetic cases are not population truth.
- **Validation:** Documentation-to-fixture audit confirmed `tier1-gate-controls-v1` (3 controls) and `tier3-golden-v1` (20 cases, SC-01…SC-20, all referenced fixtures present); `git diff --check` passed. The record is maintained in `stages_evidence.md` per the phase rule that keeps detailed stage records out of `execution_plan.md`.
- **Evidence:** Stage 1 record states the exact asset versions, synthetic/public provenance, selection-leakage caveat, exclusions, label-review outcome, and the explicit non-population caveat. Gate 1 passed 2026-12-04.

## Traceability

| Requirement | Task | Validation |
| --- | --- | --- |
| P5-EV-01/02 | EV-T02, EV-T04 | Separate assets; synthetic controls excluded from quality claims |
| P5-EV-03/04/07 | EV-T01, EV-T03, EV-T05 | IDs, labels, provenance, version, coverage review |
| P5-EV-05 | EV-T01, EV-T04 | Deterministic offline load and malformed-input rejection |
| P5-EV-06 | EV-T03, EV-T05 | Synthetic/public data and privacy review |
