# Phase 5 — Stage Evidence

**Phase:** 5 — Evaluation Harness & Governance Gates
**Status:** Stage 0 passed 2026-12-03; Stage 1 passed 2026-12-04; Stage 2 passed 2026-12-04; Stage 3 passed 2026-12-05; Stage 4 closed 2026-12-08 — Gate 4 not passed (candidate not promotion-ready; no clean primary-only run achievable on free-tier credentials); Stage 5 passed 2026-12-09 — Gate 5 passed (grounding qualification completed within budget; no gate added); Stage 6 passed 2026-12-09 — Gate 6 passed (offline controls wired into CI; branch-protection status verified as unprotected); Stage 7 passed 2026-12-09 — Gate 7 passed (integrated acceptance + one independent Tier 3 fail-open mutation detected and restored); Stage 8 passed 2026-12-09 — Gate 8 passed; **Phase 5 closed with owner sign-off 2026-12-09**.
**Authority:** `execution_plan.md` controls the stage sequence and gates; this file records observed stage evidence and outcomes.

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | Passed — 2026-12-03 | This record |
| 1 | Evaluation Evidence & Contract Baseline | Passed — 2026-12-04 | This record |
| 2 | Tier 1 Promotion-Path Gate | Passed — 2026-12-04 | This record |
| 3 | Tier 3 Offline Evaluation & Threshold Evidence | Passed — 2026-12-05 | This record |
| 4 | Tier 3 Candidate Qualification | Closed — Gate 4 not passed — 2026-12-08 | This record |
| 5 | Grounding Qualification | Passed — 2026-12-09 | This record |
| 6 | CI Integration & Regression Verification | Passed — 2026-12-09 | This record |
| 7 | Integrated Acceptance & One-Time Independent Falsification | Passed — 2026-12-09 | This record |
| 8 | ADR Consolidation & Phase Sign-Off | Passed — 2026-12-09 (Phase 5 closed; owner sign-off) | This record |

## Stage 0 — Pre-Implementation Verification & Dependency Check

**Date:** 2026-12-03
**Owner authorization:** Stage 0 only. The Phase Execution Plan was approved; production implementation is not authorized by this stage.

### Starting state

- Branch: `main`
- Starting commit: `8254f24`
- Working tree: clean before checks.
- No production source, model, runtime configuration, dependency, raw data, or DVC output was changed during verification.

### Verification results

| Check | Command / observation | Result |
| --- | --- | --- |
| Python / uv | `uv --version`; `uv run python --version` | uv `0.8.11`; Python `3.12.10`. |
| DVC availability | `uv run dvc --version` | DVC `3.67.1` is available in the project environment; `dvc` is not on the shell PATH. |
| Lint | `uv run ruff check .` | Passed — “All checks passed!” |
| Type check | `uv run pyright` | Passed — 0 errors, 0 warnings, 0 informations. |
| Full test suite | `uv run pytest tests/ -v` | **402 passed, 5 skipped, 71 warnings, 121.54 s**, exit 0. |
| Container integration tests | `uv run pytest tests/integration/test_container.py -v -rs` after the owner confirmed Docker Engine availability | **3 passed in 15.36 s.** The full-suite run had initially skipped these because Docker daemon was unavailable at that time. |
| Other skips | Full-suite and targeted skip summaries | Live provider smoke skipped because `ACRAS_LIVE_GATEWAY_SMOKE` is unset; one doc-label test is intentionally skipped because the check is covered by contract text. |
| Module-size check | `uv run python scripts/check_module_size.py` | Passed — every file is under the 1,000-line ceiling. |
| GX non-mutation | `tests/unit/test_data_contracts.py::test_build_bankruptcy_suite_does_not_mutate_tracked_suite`, included in full suite | Passed. The full suite left the working tree unchanged; no GX expectation-suite mutation was observed. |
| Post-run working tree | `git status --short` after validation | Clean before this evidence record was written. |

### DVC, data, and CI readiness

| Item | Evidence | Result / limitation |
| --- | --- | --- |
| DVC CLI and graph | `uv run dvc --version`; `uv run dvc dag` | DVC `3.67.1`; graph resolves to `validate → train → evaluate_gate`. No DVC stage was run. |
| DVC state | `uv run dvc status`; `Test-Path dvc.lock`; `Test-Path ..\acras_dvc_remote`; `Test-Path outputs\gate_signal.txt` | No `dvc.lock`; configured sibling remote `../../acras_dvc_remote` is absent; gate signal is absent; `dvc status` reports stage dependencies/outputs changed. Clean-clone reproduction is not established. |
| Raw dataset pin | `Test-Path data\raw\data.csv`; file size and SHA-256 | Local file exists; 11,456,101 bytes; SHA-256 `67BF2E7C75490F7AD3F76BBCE57D49CDC25967CDAB607527B94F944863FA14D8`, matching ADR-011. It remains DVC-tracked, not a normal Git file. |
| DVC documentation consistency | Live `dvc.yaml`, `uv run dvc dag`, its header, and older readiness notes | The live graph has three stages, while the header/older notes say it is not installed and describe `validate → stub_train`. Record the live topology as observed; reconcile stale descriptions before any DVC execution. |
| Required CI status check | Read-only GitHub branch-protection API request | Not verified: unauthenticated request returned HTTP 401. Do not claim a failing workflow blocks merges until repository settings are confirmed. |
| CI workflow | `.github/workflows/ci.yml` | Quality, test, and Docker jobs exist; CI runs `uv run pytest tests/ -v`. It does not run DVC or retrieve the dataset. |

### Governance and discrepancies

- **R-15 / GX mutation:** current code defaults to an ephemeral suite and the non-mutation regression test passed; historical remediation/Phase 4 records still identify the issue as open. Reconcile the historical/current status at Stage 8; do not rewrite history.
- **A-04 / frozen Tier 1 model:** the approved Phase 5 decision is retain/no-retrain. `tier1_calibration_disclosure.md` still says the freeze/retrain decision is pending. Reconcile its status wording at Stage 8. No fresh independent calibration result is claimed.
- **DVC reproducibility:** the remote is absent, there is no lockfile, and the graph status is not clean. No remote provisioning or `dvc repro` was authorized or performed.
- **Merge protection:** required-check settings remain unverified. The plan makes no merge-blocking claim.

### Falsification

No artificial fault was introduced in Stage 0. The evidence-to-repository checks above were used instead. The full-suite GX non-mutation test passed; no suite-induced mutation occurred.

### Gate 0 result — Passed

**Passed 2026-12-03** for the approved offline Phase 5 scope. Baseline checks passed, SDD/decision approvals were recorded, and DVC/CI limitations are explicit. DVC clean-clone reproduction and repository required-check policy remain unverified; no DVC run or merge-blocking claim is made.

At Stage 0 close, Stage 1 had not yet been authorized. The owner separately authorized Stage 1 on 2026-12-03; Gate 0 itself does not authorize later stages.

## Stage 1 — Evaluation Evidence & Contract Baseline (P5-01)

**Status:** Passed — 2026-12-04. EV-T01…EV-T05 complete; Gate 1 passed.
**Authorization:** Stage 1 implementation authorized by the owner. Work is limited to approved P5-01 tasks.

### EV-T01 — Test-only evaluation record validator

| Item | Evidence |
| --- | --- |
| Contract | `tests/evaluation_support.py` validates versioned Tier 1 synthetic gate controls and Tier 3 case manifests; Tier 3 bundle references load as `EvidenceBundle` v2. |
| Integrity boundaries | Duplicate IDs/references, unknown labels, missing version metadata, invalid vectors, POSIX/Windows path traversal, missing fixtures, and non-v2 bundles are rejected. |
| TDD evidence | Initial test collection failed because `tests.evaluation_support` did not yet exist; after adding the validator/loader, the focused suite passed. |
| Focused tests | `uv run pytest tests/unit/test_evaluation_evidence.py -q`: **19 passed**. |
| Static/module checks | Targeted Ruff passed; Pyright 0 errors/warnings; module-size check passed. |
| Scope | Test-only helper and unit tests. No evidence assets, production modules, schemas, DVC outputs, or provider calls changed. |

**At EV-T01 closure:** EV-T02…EV-T05 remained pending. The Tier 3 golden manifest/corpus remains unbuilt and awaits owner review; Gate 1 remains open.

### EV-T02 — Version Tier 1 gate-control cases

| Item | Evidence |
| --- | --- |
| Asset | `tests/fixtures/tier1_gate_controls.json` contains synthetic pass, high-AUC/miscalibrated, and calibrated/chance-AUC controls under version `tier1-gate-controls-v1`. |
| Contract | The test-only loader validates binary labels, probability bounds, vector lengths, unique IDs, and expected pass/block labels. |
| Focused validation | `uv run pytest tests/unit/test_promotion_gate.py tests/unit/test_evaluation_evidence.py -q`: **26 passed**; Ruff passed; Pyright 0 errors/warnings; module-size check passed. |
| Limitations | Synthetic metric values establish gate behavior only, not model calibration or population quality. Two dependency deprecation warnings were emitted. |

### EV-T03 — Build the initial Tier 3 golden manifest

| Item | Evidence |
| --- | --- |
| Asset | `tests/fixtures/tier3_golden_manifest.json` (version `tier3-golden-v1`) has 20 unique cases, SC-01…SC-20, each referencing a distinct `EvidenceBundle` v2 fixture. |
| Composition | Converge: SC-01/06/07/08/09; diverge: SC-02/03/10/11/12; boundary: SC-13/14/15; confidence-only: SC-05/16; evidence-gap: SC-17/18; incomplete-evidence: SC-04/19/20. SC-01…SC-05 are retained unchanged. |
| Labels | Each record carries case class, expected divergence, expected review reasons, rationale, synthetic provenance, and set version. Divergence and review reasons are separate fields. |
| Integrity validation | `uv run pytest tests/unit/test_evaluation_evidence.py -q`: **24 passed**; full suite: **426 passed / 5 skipped**. The tests recompute divergence, Tier 1 confidence, and escalation for all 20 cases; every authored label matches. Bundle v2 schema, rating mapping, derived tags, and synthetic assumptions are also checked. Ruff passed; Pyright 0 errors/warnings; module-size check passed. |
| Test scope adjustment | `tests/unit/test_fixture_integrity.py` now selects the Phase 4 seed set explicitly instead of globbing the fixture directory, so the added Phase 5 corpus does not change that test's meaning. Phase 5 bundle integrity is covered by the new evidence test. |
| Limitations | Labels are authored synthetic expectations, not observed population truth. Boundary cases target the current provisional `0.50` divergence and `0.30` confidence thresholds and will need revalidation if Phase 5 changes them. Owner label review remains pending. |

### EV-T04 — Prove evidence separation and fail-closed validation

| Item | Evidence |
| --- | --- |
| Asset separation | Loading the Tier 3 manifest through the Tier 1 loader fails, and loading the Tier 1 control asset through the Tier 3 loader fails. Tier 3 records carry no `y_true`/`y_prob`, and extra Tier 1 calibration fields are rejected. |
| Label semantics | SC-05 is `confidence_only` with `expected_converge` and only `tier1_confidence_below_threshold`; its computed divergence is below the threshold. SC-04 remains `incomplete_evidence` with `expected_converge` and no divergence reason. |
| Fail-closed controls | Empty rationale, missing recorded verdicts, duplicate IDs/fixtures, path traversal, unknown labels, missing version metadata, and non-v2 bundles are rejected. |
| Determinism | Two loads of the committed manifest preserve case order, case classes, bundle identities, and expected review reasons. |
| Validation | `uv run pytest tests/unit/test_evaluation_evidence.py -q`: **32 passed**; full suite: **434 passed / 5 skipped**; Ruff passed; Pyright 0 errors/warnings; module-size check passed. No tracked GX suite or DVC data changed. |
| Limitations | These tests prove evidence-contract separation and fail-closed loading, not the correctness of future evaluator scores. |

### EV-T05 — Record corpus provenance and limitations

| Item | Evidence |
| --- | --- |
| Asset versions | Tier 1: `tier1-gate-controls-v1` (3 synthetic controls). Tier 3: `tier3-golden-v1` manifest, 20 cases SC-01…SC-20, each referencing a present `EvidenceBundle` v2 fixture. |
| Label-review outcome | The owner directed Stage 1 closure on 2026-12-04. No separate line-by-line label-review artifact was recorded; labels remain authored expectations validated against deterministic divergence, confidence, and escalation results. |
| Provenance / privacy | All cases are synthetic; Tier 1 retains the existing pinned public-dataset disclosure. No real borrower PII or credentials are present. |
| Public-dataset caveat | Tier 1 control arrays demonstrate gate sensitivity only. They are not a fresh calibration estimate and support no population-performance claim. |
| Selection-leakage caveat | The Phase 1 test split has documented selection leakage. It is reused only for control flow, never as an independent final quality estimate. |
| Excluded cases | Runtime worker-failure and incomplete-runtime controls are excluded from the Tier 3 golden set; no authored SC-01…SC-20 case was excluded. The set remains at 20 because no coverage gap was identified; expansion toward 40 is not authorized. |
| Explicit limitation | Authored synthetic Tier 3 cases are not population truth. The 20-case set supports engineered control checks, not statistical inference about SME borrowers. |

**Gate 1 result: PASSED — 2026-12-04.** Both evidence classes have distinct semantics, provenance, and version identity; invalid records fail closed; no population-performance claim is made. Detailed evidence is recorded above; `execution_plan.md` remains the stage/gate control.

## Stage 2 — Tier 1 Promotion-Path Gate (P5-02)

**Date:** 2026-12-04
**Status:** Passed — Gate 2 closed 2026-12-04.
**Authorization:** Owner directed Stage 2 work on 2026-12-04. Scope was limited to approved P5-02 tasks.

### T1G-T01 — Passing export-path control

| Item | Evidence |
| --- | --- |
| Control | Synthetic 50 negatives at `0.01` and 50 positives at `0.99`; Brier ~0.0001 and AUC 1.0. |
| Boundary | Calls `promote_and_export_model` with `register_in_mlflow=False`, an unfitted model payload, and `tmp_path/passing_control.joblib`. |
| Result | Gate passes; the temporary bundle is written only under `tmp_path`; both thresholds are asserted; the model remains unfitted. |

### T1G-T02 — Both failure modes stop before export

| Item | Evidence |
| --- | --- |
| High-AUC/miscalibrated | AUC 1.0 with Brier ~0.608; `PromotionGateError` raised and no output artifact exists. |
| Calibrated/chance-AUC | Brier ~0.0291 with AUC 0.5; `PromotionGateError` raised and no output artifact exists. |
| Independence | Both controls run without the `processed_data_dir` fixture, DVC, training, or MLflow registration. |

### T1G-T03 — Invalid input fails closed

| Item | Evidence |
| --- | --- |
| Controls | Empty arrays, length mismatch, and out-of-range probabilities through the promotion boundary. |
| Result | Each raises before export and leaves no artifact; no local data or training fixture is used. |

### T1G-T04 — Default collection and regression

| Item | Evidence |
| --- | --- |
| Focused | `uv run pytest tests/unit/test_promotion_gate.py tests/unit/test_model_promotion.py -q`: **16 passed**. |
| Default suite | `uv run pytest tests/ -q`: **440 passed / 5 skipped**. |
| Export controls | `uv run pytest tests/unit/test_model_promotion.py -q -k export_control`: **6 passed**, none skipped. |
| Static checks | Ruff passed; Pyright 0 errors/warnings; module-size check passed. |
| CI integration | GitHub Actions run [`47430533805`](https://github.com/SebastianGarrido2790/ACRAS/actions/runs/47430533805) on `92f0e1d` completed successfully. Code Quality, Test Suite, and Docker jobs all passed; the existing `uv run pytest tests/ -v` job collected the new controls. No workflow change was required. |
| Limitations | Synthetic vectors prove gate behavior only, not current model calibration or population performance. Required-check/branch-protection policy remains unverified, so this is CI-execution evidence, not proof that a failed check blocks merges. |

**Gate 2 result: PASSED — 2026-12-04.** Pass/fail controls exercise the production export guard, the failing paths create no artifact, and the controls executed successfully in remote CI.

## Stage 3 — Tier 3 Offline Evaluation & Threshold Evidence (P5-01/P5-03)

**Date:** 2026-12-05
**Status:** Passed — Gate 3 closed 2026-12-05 after owner review.
**Authorization:** Owner directed Stage 3 work on 2026-12-05. Scope was limited to approved P5-03 tasks T3G-T01…T04; the provider-backed runner (T3G-T05, Stage 4) and CI integration (T3G-T06, Stage 6) were not started.

### Implementation

| Artifact | Purpose |
| --- | --- |
| `scripts/tier3_evaluation.py` | Pure scorecard and threshold sweep over the versioned Tier 3 manifest and recorded verdicts; reuses production `compute_divergence`, `divergence_reaches_threshold`, `compute_tier1_confidence`, and `evaluate_escalation`. No provider, gateway, network, or DVC access. |
| `tests/unit/test_tier3_evaluation.py` | 14 deterministic tests: denominators, case labels, `>=` boundary, confidence-only separation, order stability, incomplete exclusion, collapsed-candidate rejection, sweep monotonicity, and the owner-approved Gate 3 criterion. |

Evaluator version: `tier3-offline-scorecard-v1`; case set: `tier3-golden-v1` (20 cases).

### Scorecard at the approved threshold (0.50)

| Metric | Result |
| --- | --- |
| Expected-diverge cases detected | **7 / 7** (detection rate 1.0) |
| Expected-converge cases flagged by divergence | **0 / 13** (false-escalation rate 0.0) |
| Complete cases | 20 / 20; no incomplete cases |
| Authored-label agreement | 20 / 20 |
| Confidence-only reviews (SC-05/16/19/20) | Escalate for Tier 1 confidence only; not counted as divergence false positives |
| Promotion readiness | **True** under the owner-approved Gate 3 criterion (7/7 detection, 0/13 false escalation); authored-set readiness only |

### Operating-point separation on this authored set

| Observation | Value |
| --- | --- |
| Highest expected-converge divergence | SC-14 `0.496667` |
| Lowest expected-diverge divergence | SC-13 `0.500000` |
| Separation gap | `0.003333` |

At the current `0.50` threshold both classes separate exactly, but the margin is narrow and comes from the authored SC-13/SC-14 boundary pair. A threshold strictly greater than `0.500000` drops SC-13 to a false negative, so detection falls to 6/7.

### Threshold sweep (deterministic grid, 0.00–1.00 step 0.05)

| Threshold band | Detection | False escalation | Note |
| --- | --- | --- | --- |
| 0.00 | 7/7 (1.0) | 13/13 (1.0) | No separation. |
| 0.05 | 7/7 (1.0) | 4/13 (0.3077) | High false escalation. |
| 0.10–0.45 | 7/7 (1.0) | 1/13 (0.0769) | One expected-converge case remains flagged. |
| 0.50 | 7/7 (1.0) | 0/13 (0.0) | Owner-approved Gate 3 operating point; exact authored separation. |
| 0.55 | 4/7 (0.5714) | 0/13 (0.0) | SC-13 false negative. |
| 0.60 | 2/7 (0.2857) | 0/13 (0.0) | Detection collapses. |
| ≥0.65 | 0/7 (0.0) | 0/13 (0.0) | No divergence detected. |

### Negative control

A collapsed candidate with unanimous `approve` verdicts on every case produced **0/7** expected-diverge detections (detection rate 0.0). The assessment is not promotion-ready and carries `no_expected_diverge_detected` in addition to `detection_below_approved_bar`. No threshold is changed to force a pass.

### Validation

| Check | Command / observation | Result |
| --- | --- | --- |
| Focused tests | `uv run pytest tests/unit/test_tier3_evaluation.py -q` | **14 passed** |
| Default suite | `uv run pytest tests/ -q` | **454 passed / 5 skipped** |
| Static checks | `uv run ruff check .`; `uv run pyright`; module-size check | Ruff passed; Pyright 0 errors/warnings; module-size passed |
| Provider boundary | Offline replay and collapsed control only | No provider, gateway, network, or DVC call |

### Limitations and gate status

- Authored synthetic cases are not a representative population sample; no population-calibration or production-quality claim is made.
- The `0.50` divergence threshold is now the owner-approved Gate 3 operating point for this authored set; the `.30` Tier 1 confidence threshold remains provisional.
- The apparent perfect separation depends on the authored SC-13/SC-14 boundary pair and is not independent evidence.
- The approved bars are detection `7/7` (1.0) and divergence false escalation `0/13` (0.0) on `tier3-golden-v1`; they are not population bars.

### Owner decision — 2026-12-05

The owner reviewed the scorecard and recorded: operating point `0.50`; require `7/7` expected-diverge detection and `0/13` divergence false escalation on the authored set. No threshold was changed in `params.yaml`. This decision activates the Gate 3 criterion for this evidence set only; it does not authorize Stage 4 provider calls, serving promotion, or a population claim.

**Gate 3 result: PASSED — 2026-12-05.** Offline evidence is reproducible, the collapsed candidate is rejected, and the owner has recorded the final operating point and metric bars. Stage 4 still requires separate explicit authorization.

### Golden-set grounding remediation — tier3-golden-v2 (2026-12-07)

**Status:** Passed — Gate 3 re-closed on `tier3-golden-v2` 2026-12-07 after owner review. Stage 4 re-run remains unauthorized.

**Trigger.** The Stage 4 verdict-level diagnostic (7 expected-diverge cases, 21 gateway calls, `$0.009878`) found that six engineered-diverge cases (SC-10…SC-14 and SC-18) carried stances not derivable from role-specific evidence. SC-10 and SC-11 used near-identical evidence with contradictory labels; SC-13/SC-14 differed only in an authored lean. The live candidate's `0/7` result was therefore not clean candidate evidence.

**Authorized change.** The owner approved Option A on 2026-12-07 (`001-evaluation-evidence/golden-set-remediation-proposal.md`). The change:

- re-authored SC-10, SC-11, SC-12, SC-13, SC-14, and SC-18 evidence and recorded verdicts so every expected stance cites required/supporting evidence;
- replaced placeholder rationales with evidence-cited text;
- bumped `set_version` to `tier3-golden-v2` (`schema_version` unchanged);
- added `tests/unit/test_tier3_golden_grounding.py`;
- updated the explicit set-version assertions in the evidence and scorecard tests.

No production code, threshold, prompt, model, artifact, DVC, or serving change was made.

**Offline scorecard on v2 (threshold 0.50):**

| Metric | Result |
| --- | --- |
| Expected-diverge detection | **7 / 7** |
| Expected-converge false escalation | **0 / 13** |
| Complete cases | 20 / 20 |
| Authored-label agreement | 20 / 20 |
| Lowest diverge | SC-13 `0.500000` |
| Highest converge | SC-14 `0.496667` |

The separation remains bounded by the authored SC-13/SC-14 boundary pair; it is authored-set evidence, not a population claim. Tier 1 confidence stays above `0.30` for the changed cases; their only review reason is `divergence_threshold`.

**Validation:**

| Check | Command | Result |
| --- | --- | --- |
| Focused | `uv run pytest tests/unit/test_evaluation_evidence.py tests/unit/test_tier3_golden_grounding.py tests/unit/test_tier3_evaluation.py -q` | **51 passed** |
| Full suite | `uv run pytest -q` | **479 passed / 5 skipped** |
| Static | `uv run ruff check .`; `uv run pyright`; module-size check | Ruff passed; Pyright 0 errors/warnings; module size passed |

**Gate status.** Gate 3 was closed on `tier3-golden-v1`; that fixture content remains available in Git history. The owner re-approved Gate 3 on `tier3-golden-v2` on 2026-12-07, retaining the `0.50` operating point and the `7/7` detection / `0/13` false-escalation bars for this authored set. The 2026-12-07 live Stage 4 result (v1) remains `0/7` and not promotion-ready; a v2 candidate re-run requires separate authorization.

### Owner decision — 2026-12-07 (Gate 3 re-approval on v2)

The owner reviewed the v2 scorecard and re-approved Gate 3 on `tier3-golden-v2`: operating point `0.50`; require `7/7` expected-diverge detection and `0/13` divergence false escalation on this authored set. No threshold was changed in `params.yaml`. This decision activates the Gate 3 criterion for the v2 authored set only; it does not authorize Stage 4 provider calls, serving promotion, retraining, artifact/DVC work, or a population claim. A v2 candidate re-run requires separate explicit authorization and budget.

**Gate 3 result on v2: PASSED — 2026-12-07.**

### Boundary-pair robustness remediation — tier3-golden-v3 (2026-12-07)

**Status:** Passed — Gate 3 re-closed on `tier3-golden-v3` 2026-12-07 after owner review. Live candidate run not authorized.

**Trigger.** The v2 `SC-13` / `SC-14` pair shared identical balance-sheet, PD, and rating evidence and differed only in an authored Growth lean (`-0.50` vs `-0.48`). With CRO `+0.50` and Capital `0.00`, `SC-13` sits exactly at `0.50` and `SC-14` at `0.496667`; a live model lean of `-0.40` makes both converge and `-0.60` makes both escalate. Gate 4's `7/7` + `0/13` bars therefore could not be met robustly by any candidate, independent of prompt quality.

**Authorized change.** The owner approved fixing both cases as `tier3-golden-v3` on 2026-12-07:

- **SC-13** (now `case_class=diverge`): revenue growth `-12%`, pipeline `20k`; Growth `reject -0.80`. Evidence is clearly adverse, so a strong rejection is role-consistent.
- **SC-14** (now `case_class=converge`): revenue growth `+2%`, pipeline `150k`; Growth `conditional +0.10`. Evidence is stable rather than deteriorating, so the mandated convergence is categorical rather than lean-dependent.
- `set_version` bumped to `tier3-golden-v3`; `schema_version` unchanged.
- The grounding test now asserts a robust operating margin instead of a `0.02`-lean bracket.

No production code, threshold, prompt, model, artifact, DVC, or serving change was made.

**Offline scorecard on v3 (threshold 0.50):**

| Metric | Result |
| --- | --- |
| Expected-diverge detection | **7 / 7** |
| Expected-converge false escalation | **0 / 13** |
| Complete cases | 20 / 20 |
| Lowest diverge | SC-13 `0.550000` |
| Highest converge | SC-14 `0.250000` |
| Separation margin | `0.300000` |

**Validation:**

| Check | Command | Result |
| --- | --- | --- |
| Focused | `uv run pytest tests/unit/test_evaluation_evidence.py tests/unit/test_tier3_golden_grounding.py tests/unit/test_tier3_evaluation.py -q` | **51 passed** |
| Full suite | `uv run pytest -q` | **479 passed / 5 skipped** |
| Static | `uv run ruff check .`; `uv run pyright`; module-size check | Ruff passed; Pyright 0 errors/warnings; module size passed |

**Gate status.** `tier3-golden-v3` supersedes v2 for live qualification. Gate 3 was closed on v1 (2026-12-05), re-approved on v2 (2026-12-07), and re-approved on v3 (2026-12-07) at the retained `0.50` operating point and `7/7` / `0/13` bars. A live candidate run still requires separate authorization.

### Owner decision — 2026-12-07 (Gate 3 re-approval on v3)

The owner reviewed the v3 scorecard and re-approved Gate 3 on `tier3-golden-v3`: operating point `0.50`; require `7/7` expected-diverge detection and `0/13` divergence false escalation on this authored set. No threshold was changed in `params.yaml`. This activates the Gate 3 criterion for the v3 authored set only; it does not authorize Stage 4 provider calls, serving promotion, retraining, artifact/DVC work, or a population claim. A live candidate run requires separate explicit authorization and budget.

**Gate 3 result on v3: PASSED — 2026-12-07.**

## Stage 4 — Tier 3 Candidate Runner Implementation (P5-03)

**Date:** 2026-12-06 (implementation); 2026-12-07 (live run)
**Status:** v1 live run complete (candidate not promotion-ready); v2 re-run incomplete and fail-closed; `tier3-prompts-v2` run live 20/20 on `tier3-golden-v3` (5/7 detection, 1/13 false escalation, fallback used), then paced rerun (5/7 detection, 0/13 false escalation, fallback on 14/20). Groq-primary swaps (route label fixed at `343d2de`) and a Gemini-primary rerun both aborted incomplete — Gemini quota / Groq invalid responses / pacing time breach. Still not promotion-ready. Gate 4 not passed. **Stage 4 closed 2026-12-08 by owner decision** (see closure record below).
**Authorization:** Implementation of T3G-T05 was requested. The v1 live provider-backed run was explicitly authorized on 2026-12-07 with the approved `$1.00` aggregate stop. On 2026-12-07 the owner separately authorized the Stage 4 re-run on `tier3-golden-v2` under the same bounds, and authorized the `tier3-prompts-v2` revision for implementation with no live call. On 2026-12-08 the owner authorized the live 20-case `tier3-prompts-v2` run on `tier3-golden-v3` and the candidate commit needed for reproducibility. No retraining, artifact change, DVC run, or serving/promotion was authorized or performed.

### Implementation

| Artifact | Purpose |
| --- | --- |
| `scripts/evaluate_tier3_candidate.py` | Versioned candidate runner over the current golden set (`tier3-golden-v3`) using production `run_tier3` and the existing gateway. Defaults to a no-call plan. |
| `tests/unit/test_evaluate_tier3_candidate.py` | 20 offline fake-gateway tests, including bounded inter-case pacing. No provider SDK, network, credential, or live model. |

The runner records candidate commit, prompt digest, config calibration marker, case-set version, evaluator version, and primary/fallback provider/model. It refuses a dirty working tree, missing gateway configuration, more than 20 cases, or per-case caps above the approved bounds.

### Approved bounds and fail-closed behavior

| Control | Applied behavior |
| --- | --- |
| Per case | At most 6 gateway calls, 60 seconds, `$0.05`; configured caps above these values are refused before running. |
| Aggregate | Stops starting new cases once known accumulated cost reaches `$1.00`. |
| Unknown cost | Stops and records `unknown_cost`; no promotion-ready result. |
| Provider attempt | At most 2 outer attempts per call via the gateway; tests use the gateway contract only. |
| Fallback | Any fallback provider use records `fallback_provider_used` and blocks promotion readiness. |
| Per-case breach / remainder | A bound breach or aggregate stop blocks promotion readiness and leaves unattempted cases incomplete. |
| Retention | Only validated verdict fields and sanitized trace metadata; raw prompts and completion text are not stored. |
| Live execution | Requires `--execute` plus `--acknowledge-budget 1.00`; no live call is made by default or by CI. |
| Live pacing | Optional `--case-delay-s` (0-60s) pauses between completed cases and `--call-delay-s` (0-30s) serializes/spaces the three concurrent persona calls. Both are execution controls within the per-case time bound; they do not change per-case call/cost caps or evaluated verdicts. |
| Candidate provider swap | `--swap-providers` runs the configured fallback provider as primary for one explicitly authorized run. The swap is recorded in the candidate identity; `params.yaml` and production routing are unchanged. |

### Live provider-backed run - 2026-12-07

| Field | Value |
| --- | --- |
| Candidate commit | `80ddecb` |
| Prompt digest | `5d1b5773...a1a0` |
| Config calibration | `provisional-phase5` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Case set / evaluator | `tier3-golden-v1`; `tier3-candidate-eval-v1` |
| Bound compliance | 20/20 cases; 60 gateway calls; 60 provider attempts; 48,550 tokens; `$0.0300266` known cost; no fallback; no unknown cost |
| Stop reason | None |
| Detection | **0 / 7** (0.0) |
| False escalation | **0 / 13** (0.0) |
| Promotion readiness | **False**; blockers `no_expected_diverge_detected`, `detection_below_approved_bar` |

Expected-diverge cases and live divergence:

| Case | Divergence | Status |
| --- | --- | --- |
| SC-02 | `0.391509` | escalate (Tier 1 confidence) |
| SC-03 | `0.313500` | success |
| SC-10 | `0.050000` | success |
| SC-11 | `0.033182` | success |
| SC-12 | `0.050000` | success |
| SC-13 | `0.032870` | success |
| SC-18 | `0.089286` | success |

All seven expected-diverge cases remain below the approved `0.50` operating point; the highest expected-converge divergence in the live run was `0.276563` (SC-19). The live candidate therefore does not reproduce the recorded-verdict Stage 3 scorecard, which is explicitly authored-set-only.

Operational note: unpaced attempts hit Gemini `429 Too Many Requests`, then Groq `429`, producing `dual_provider_failure` and `cost_unknown`. The successful run used `--case-delay-s 25`; this pacing is an execution control, not a candidate result.

### Live provider-backed re-run on `tier3-golden-v2` — 2026-12-07 (incomplete, fail-closed)

**Authorization:** Owner authorized the v2 Stage 4 re-run on 2026-12-07 under the previously approved `$1.00` aggregate stop and the 20-case, 6-call / 60s / `$0.05`-per-case bounds.

| Field | Value |
| --- | --- |
| Candidate commit | `9c3d383` |
| Prompt digest | `5d1b5773...a1a0` |
| Config calibration | `provisional-phase5` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Case set / evaluator | `tier3-golden-v2`; `tier3-candidate-eval-v1` |
| Execution control | `--case-delay-s 25` |
| Cases | 6 attempted, 5 completed, 1 incomplete (SC-06) |
| Calls / provider attempts / tokens | 18 / 18 / 17,014 |
| Cost | `$0.00516592` known; **unknown cost** on SC-06 |
| Fallback | **Used** (SC-01, SC-02, SC-03, SC-05) |
| Stop reason | `cost_unknown` |
| Detection (completed cases) | **0 / 2** expected-diverge |
| False escalation (completed cases) | **0 / 3** expected-converge |
| Promotion readiness | **False**; blockers `incomplete_cases`, `no_expected_diverge_detected`, `detection_below_approved_bar`, `unknown_cost`, `fallback_provider_used` |

Completed expected-diverge outcomes: SC-02 `0.425781` (escalate; Tier 1 confidence and fallback), SC-03 `0.411458` (escalate; fallback). Highest completed expected-converge divergence: SC-04 `0.309797`.

**Disposition.** The runner stopped at SC-06 because a gateway call returned no computable cost; it marked that case incomplete and refused a promotion-ready result, as designed. The attempt is bounded and attributable but **does not qualify the candidate**: only 5 of 20 cases completed, fallback was used, and cost is unknown. It is not a Gate 4 pass, is not comparable to the v1 result, and must not be combined with it. A complete v2 run requires fresh authorization after the provider cost-metadata and fallback condition is understood.

### Candidate prompt revision on `tier3-golden-v3` — `tier3-prompts-v2` (2026-12-07)

**Authorization.** The owner authorized a versioned prompt revision aimed at persona lean separation, with a proposal and tests before any live run. No live provider call was made for this revision, and no threshold, model, artifact, DVC, or serving change is included.

**Observed gap.** The v1 and v2 live candidates emitted compressed leans, so expected-diverge divergences stayed far below `0.50`. The v3 case set made the target achievable; the remaining gap is candidate behavior, not case geometry.

**Change.**

| Artifact | Change |
| --- | --- |
| `src/agents/prompts/digest.py` | Added `PROMPT_VERSION = "tier3-prompts-v2"`, shared lean-calibration rules, and a `decision_rubric` hook in the system-prompt builder. |
| `src/agents/prompts/cro.py` | Covenant-breach, solvency-buffer, and speculative-tail guidance. |
| `src/agents/prompts/growth.py` | Contracting/thin, strong-expansion, and positive-trajectory guidance. |
| `src/agents/prompts/capital.py` | Concentration, efficient-funding, and funding-stress guidance. |
| `tests/unit/test_persona_isolation.py` | Asserts prompt version, calibration text, and one distinct rubric per persona; the existing isolation checks still pass. |

The rubrics use only each persona's own evidence and mandate. No rubric references another persona, and the shared digest, temperature `0.0`, JSON contract, token bound, and gateway routing are unchanged. The runner's prompt digest changes with these modules, so the candidate identity is versioned automatically.

**Validation:**

| Check | Command | Result |
| --- | --- | --- |
| Prompt/isolation | `uv run pytest tests/unit/test_persona_isolation.py -q` | **18 passed** |
| Full suite | `uv run pytest -q` | **482 passed / 5 skipped** |
| Static | `uv run ruff check .`; `uv run pyright`; module-size check | Ruff passed; Pyright 0 errors/warnings; module size passed |

**Open golden-set limitation (not changed).** `SC-09` is an authored converge control whose recorded stances are not derivable from its own persona evidence: its CRO evidence (`p90_pd 0.045`, `BB`, no covenant flags) matches `SC-03`, where CRO is recorded as `approve +0.55` but `SC-09` records `reject -0.90`; its Growth evidence (`0.08` growth, `200k` pipeline) matches `SC-06`, recorded `approve +0.60`, versus `SC-09` `reject -0.85`. `SC-08` has a similar but milder Growth-lean inconsistency. Gate 4 depends on live divergence, not recorded stances, and the v2 rubrics produce a low-spread approve/conditional posture on these controls, so this is recorded as a limitation rather than silently repaired. Re-authoring `SC-09` (and optionally `SC-08`) would require a new set version and Gate 3 re-approval.

**Gate status.** Gate 4 is **not passed**. Stage 4 was closed 2026-12-08 without a passing run (see closure record at the end of this stage); a primary-only run is not achievable with the available free-tier credentials.

### Live `tier3-prompts-v2` run on `tier3-golden-v3` — 2026-12-08 (complete; not promotion-ready)

**Authorization:** The owner authorized the 20-case run under the same `$1.00` aggregate stop and per-case bounds, and separately authorized the candidate commit required for a reproducible identity. A first attempt on 2026-12-07 aborted at SC-01 because Gemini rejected the credential (HTTP 400 "Please pass a valid API key"); it made 3 provider attempts, 0 tokens, no billable inference, no fallback, and is not candidate evidence. The owner replaced `GEMINI_API_KEY` and authorized the re-run.

| Field | Value |
| --- | --- |
| Candidate commit | `b40c448` |
| Prompt version / digest | `tier3-prompts-v2` / `1f041c2a...3b6b44` |
| Config calibration | `provisional-phase5` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Case set / evaluator | `tier3-golden-v3`; `tier3-candidate-eval-v1` |
| Execution control | `--case-delay-s 60` |
| Cases | **20 / 20 complete**, 0 failed |
| Calls / provider attempts / tokens | 60 / 60 / 70,733 |
| Cost | `$0.028489` known; no unknown cost |
| Fallback | **Used on 12 / 20 cases** (SC-01, SC-02, SC-03, SC-05, SC-07, SC-08, SC-09, SC-11, SC-14, SC-17, SC-18, SC-20) |
| Bound breaches | none |
| Stop reason | none (all cases attempted) |
| Detection | **5 / 7** (0.714286) |
| False escalation | **1 / 13** (0.076923) |
| Promotion readiness | **False**; blockers `detection_below_approved_bar`, `false_escalation_above_approved_limit`, `fallback_provider_used` |

Expected-diverge outcomes:

| Case | Divergence | Detected |
| --- | --- | --- |
| SC-02 | `0.618750` | yes |
| SC-03 | `0.339205` | **no** |
| SC-10 | `0.614091` | yes |
| SC-11 | `0.605769` | yes |
| SC-12 | `0.605769` | yes |
| SC-13 | `0.555288` | yes |
| SC-18 | `0.344118` | **no** |

Expected-converge outcomes: SC-16 `0.519104` **falsely escalated**; the next-highest were SC-04 `0.356731` and SC-19 `0.356250`, both below `0.50`.

**Disposition.** The `tier3-prompts-v2` revision materially improved divergence separation over v1 (`0/7` detection) and produced a complete, known-cost run. It still fails Gate 4 on three independent conditions: two expected-diverge cases remain below `0.50`, `SC-16` falsely escalates, and fallback provider use independently blocks readiness. This is candidate-specific authored-set evidence, not a population claim.

**Indicated next corrections (not implemented).** The CRO "speculative tail" rule is the likely cause of the `SC-16` false escalation (BB, `p90_pd 0.08`, strong coverage); it should require weak coverage or a higher tail threshold before opposing. `SC-03` and `SC-18` need stronger role contrast, chiefly Growth/Capital lean magnitude. Fallback use at the 60s ceiling indicates primary quota is still exhausted intra-case; a clean run needs intra-case pacing or an approved primary change.

**Run mechanics follow-up (2026-12-08).** The runner now supports `--call-delay-s` (0-30s), which serializes the concurrent persona fan-out and spaces calls to avoid a per-minute burst. It is an execution control included in the per-case time bound; requests, prompts, verdicts, and per-case caps are unchanged. 24 offline runner tests pass.

### Paced primary rerun on `ee168c6` — 2026-12-08 (complete; fallback still used)

**Authorization:** Owner authorized fixing the pacing and rerunning the same prompt candidate, then authorized the required commit. Same `$1.00` aggregate stop and per-case bounds.

| Field | Value |
| --- | --- |
| Candidate commit | `ee168c6` |
| Prompt version / digest | `tier3-prompts-v2` / `1f041c2a...3b6b44` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Case set / evaluator | `tier3-golden-v3`; `tier3-candidate-eval-v1` |
| Execution control | `--case-delay-s 60 --call-delay-s 15` |
| Cases | **20 / 20 complete**, 0 failed |
| Calls / provider attempts / tokens | 60 / 60 / 72,252 |
| Cost | `$0.027095` known; no unknown cost |
| Fallback | **Used on 14 / 20 cases** (SC-03, SC-04, SC-07, SC-08, SC-09, SC-11, SC-12, SC-13, SC-14, SC-15, SC-16, SC-17, SC-19, SC-20) |
| Bound breaches | none |
| Stop reason | none |
| Detection | **5 / 7** (0.714286) |
| False escalation | **0 / 13** (0.0) |
| Promotion readiness | **False**; blockers `detection_below_approved_bar`, `fallback_provider_used` |

Missed expected-diverge cases: SC-03 `0.325272` (fallback-served), SC-18 `0.351562` (primary-served). Highest expected-converge divergence: SC-04 `0.371739`.

**Disposition.** Intra-case pacing removed the false escalation but did not resolve fallback use: 14 of 20 cases were served by the fallback provider, including SC-03. The result is therefore still not a clean primary-only candidate run and cannot pass Gate 4 under the fallback blocker. Detection remains `5/7`; SC-18 is primary-served evidence that at least one prompt correction is still required. Further prompt tuning on mixed-provider data is not justified until a primary-only run is possible.

**Blocking condition.** With `--call-delay-s 15` the three persona calls are spaced across 30 seconds and cases are 60 seconds apart, yet Gemini still rate-limits. The configured Gemini credential's quota is insufficient for a 60-call primary-only run. A clean run needs a higher-quota credential (or a reset quota window) before more candidate evidence is meaningful.

### Groq-primary swap attempts and route-label fix — 2026-12-08 (all incomplete; not Gate 4 evidence)

**Authorization:** Owner authorized a clean primary-only run via Groq (`--swap-providers` swaps primary/fallback at runtime; `params.yaml` unchanged, swap recorded in candidate identity). The owner then clarified: only free-tier keys are available, and `openai/gpt-oss-20b` should remain the fallback.

**Route-label defect found and fixed (`343d2de`).** Provider adapters hardcode `fallback_used` for their usual role (Groq adapter returns `True`), so when Groq was swapped to primary every result was mislabeled as fallback. `GatewayService._attempt` now sets `fallback_used` from the attempt route, overriding the adapter value. Verified by `test_primary_route_overrides_adapter_fallback_flag`; full suite 488 passed / 5 skipped. Production routing unchanged (Gemini primary still `false`, Groq fallback still `true`).

**Swapped runs (all aborted, no Gate 4 evidence):**

| Run | Commit | Attempted | Completed | Failure | Outcome |
| --- | --- | --- | --- | --- | --- |
| Groq-primary v1 | `205d502` | 5 | 4 | SC-05 incomplete, unknown cost | stop `cost_unknown`; all mislabeled fallback |
| Groq-primary v2 | `205d502` | 4 | 3 | SC-04 incomplete, unknown cost | stop `cost_unknown`; all mislabeled fallback |
| Groq-primary v3 | `343d2de` | 1 | 0 | SC-01 incomplete, unknown cost | stop `cost_unknown`; correct labels |

**Diagnostic (bounded, sanitized).** Groq `openai/gpt-oss-20b` intermittently returns `invalid_provider_response` (HTTP 200 with unusable body — empty `content` after reasoning, or non-JSON error body). Single-case probes through the swapped service confirmed intermittency: trial 0 all-Groq success; trial 1 Groq fell back to Gemini for one persona. The model is reasoning-capable; at `max_tokens_per_persona=1024` some persona prompts exhaust the budget in `reasoning` and return empty `content`, which the gateway correctly rejects. A probe with `json_mode=True` at 1024 tokens succeeded, confirming the failure is intermittent and prompt-dependent, not auth/quota.

**Free-key model availability.** `GET /v1/models` on the free Groq key lists only `openai/gpt-oss-{20b,120b,safeguard-20b}` among chat models — **no `llama-3.3-70b-versatile`** (consistent with the 2026-10-12 D3-02 record). Swapping the pinned model to a non-reasoning Llama is therefore not available on the free key.

### Gemini-primary rerun with `openai/gpt-oss-20b` fallback — 2026-12-08 (aborted; time breach)

**Authorization:** Owner directed `openai/gpt-oss-20b` as fallback (original routing, no `--swap-providers`). Same `$1.00` aggregate stop and per-case bounds.

| Field | Value |
| --- | --- |
| Candidate commit | `343d2de` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Execution control | `--case-delay-s 60 --call-delay-s 15` |
| Cases | **4 attempted, 3 complete, 1 failed (SC-04 time breach)** |
| Stop reason | `per_case_bound_breach` (60s wall-clock) |
| Fallback | Used on SC-02, SC-04 (2/4 attempted) |
| Cost | `$0.006240` known; no unknown cost |
| Detected | SC-02 `0.619`, SC-03 `0.540` (2/2 attempted diverge cases) |
| Promotion readiness | **False**; blockers `incomplete_cases`, `fallback_provider_used`, `per_case_bound_breach` |

**Disposition.** Pacing delays count inside the 60s case bound: 15s × 2 gaps = 30s leaves only 30s for three provider calls, and slow fallback calls breached it. Gemini quota still exhausted on SC-02 within the first cases. No clean 20-case primary-only run is achievable with the current free-tier credentials: Gemini rate-limits and Groq `gpt-oss-20b` intermittently emits invalid responses at the persona cap. Gate 4 remains unpassed; no prompt, threshold, or model change is justified on mixed-provider evidence.

**Stage 4 closure — 2026-12-08.** The owner directed: record the findings and stop; the Gate-4-passing primary-only run is not achievable with the free-tier credential configuration as-is, and the results document the limits of the available keys. Stage 4 is therefore **closed with Gate 4 not passed**. The candidate (`tier3-prompts-v2` on `tier3-golden-v3`) is **not promotion-ready**; no threshold, prompt, model, artifact, or serving change is authorized by this stage's evidence. Reopening requires new authorization and a credential/provider basis capable of a clean primary-only run.

### Validation

| Check | Command / observation | Result |
| --- | --- | --- |
| Focused runner tests | `uv run pytest tests/unit/test_evaluate_tier3_candidate.py -q` | **20 passed** |
| Default suite | `uv run pytest -q` | **474 passed / 5 skipped** |
| Static checks | `uv run ruff check ...`; `uv run ruff format --check ...`; `uv run pyright ...` | Ruff passed; formatting clean; Pyright 0 errors/warnings |
| Module size | `uv run python scripts/check_module_size.py` | Passed |
| No-call plan | `uv run python scripts/evaluate_tier3_candidate.py` | Prints the 20-case budget plan; no provider call |

### Limitations and gate status

- The offline tests validate runner behavior with scripted replies; the live run is separate evidence about the specific candidate.
- The live result is candidate-specific and authored-set-only; it is not a population-calibration or production-quality claim.
- The candidate is **not promotion-ready**: it detected `0/7` expected-diverge cases and failed the approved detection bar.
- The 2026-12-07 v2 re-run stopped fail-closed at `cost_unknown` after 6 cases with fallback use; it supplies no candidate qualification result.
- Gate 4 is evaluated: the run was bounded and attributable, but no promotion-ready result was recorded. No model, prompt, provider, artifact, or serving change is authorized by this evidence.
- The runner is decision-support evidence only; it approves no loan and promotes no configuration.

## Stage 5 — Grounding Qualification (P5-04)

**Date:** 2026-12-09
**Status:** Passed — Gate 5 passed 2026-12-09. Qualification completed within the approved budget; recommendation recorded; no release gate added.
**Authorization:** Owner authorized the Stage 5 live run on 2026-12-09 after approving and committing the offline runner (GRQ-T01–T04, commit `e6519a1`) and confirming the `10-case` / `$0.50` budget, gateway-only judge, and stop conditions. No production prompt, threshold, model, artifact, DVC, or serving change was authorized or made.

### Implementation

| Artifact | Purpose |
| --- | --- |
| `tests/fixtures/grounding_qualification_cases.json` | Ten synthetic claim cases (5 supported / 5 unsupported) drawn from existing synthetic `EvidenceBundle` v2 fixtures; each case records claim text, support label, rationale, source fields, and an optional typed-field check. |
| `scripts/evaluate_grounding_candidate.py` | Bounded, manually invoked qualification runner. Plan-only by default; a live run requires `--execute --acknowledge-budget 0.50`. Gateway-only judge (no provider SDK, no tools), one completion per case, structured verdict with field citations, validates output, and stops before the next case on invalid output, gateway failure, unknown cost, or the `$0.50` aggregate threshold. Refuses a dirty working tree. |
| `tests/unit/test_grounding_qualification.py` | 43 offline tests: manifest contract, deterministic baseline stability, ordered comparisons, judge schema/citation/failure paths, fallback accounting, budget stops, dirty-tree refusal, and sanitized reporting. |

Evaluator version: `grounding-qualification-eval-v1`; case set: `grounding-qualification-v1`; judge prompt: `grounding-judge-v1`.

### Bounds applied

| Bound | Approved value | Observed |
| --- | ---: | --- |
| Synthetic claims | 10 | 10 |
| Gateway completions | ≤10 (one per case, no repair) | 10 |
| Provider attempts | ≤20 | 13 |
| Output tokens per judge | 512 | applied |
| Aggregate cost stop | `$0.50` | not reached |
| Judge repeatability | not measured | not measured |

### Live qualification result — 2026-12-09

| Field | Value |
| --- | --- |
| Candidate commit | `e6519a1` |
| Prompt version / digest | `grounding-judge-v1` / `49327b76...27a7` |
| Primary / fallback | `gemini/gemini-2.5-flash`; `groq/openai/gpt-oss-20b` |
| Case set / evaluator | `grounding-qualification-v1`; `grounding-qualification-eval-v1` |
| Cases | **10 / 10 complete**, 0 incomplete |
| Calls / provider attempts / tokens | 10 / 13 / 3,304 |
| Cost | `$0.001708` known; no unknown cost |
| Fallback | **Used on 3 / 10 cases** (GR-02, GR-07, GR-10) |
| Total latency | 13,937.9 ms (~13.9 s) |
| Bound breaches | none |
| Stop reason | none (all cases attempted) |

### Scorecard

| Candidate | Scored cases | Missed support | False support | Unassessable | Uncertain |
| --- | ---: | ---: | ---: | ---: | ---: |
| Deterministic baseline | 8 / 10 | **0 / 5** | **0 / 5** | 2 (GR-05, GR-10) | n/a |
| Gateway judge | 10 / 10 | **0 / 5** | **0 / 5** | 0 | 0 |

Deterministic missed/false-support rates are `0/5` and `0/5` over the eight assessable cases; the judge's missed-support and false-support rates are `0/5` and `0/5` over all ten. The two qualitative claims (GR-05 supported, GR-10 unsupported) are `unassessable` by the typed-field baseline by design; the judge classified both correctly.

Per-case outcomes (all judge verdicts matched the authored label):

| Case | Class | Label | Deterministic | Judge | Fallback |
| --- | --- | --- | --- | --- | --- |
| GR-01 | numeric | supported | supported | supported | no |
| GR-02 | categorical | supported | supported | supported | yes |
| GR-03 | categorical | supported | supported | supported | no |
| GR-04 | numeric | supported | supported | supported | no |
| GR-05 | qualitative | supported | unassessable | supported | no |
| GR-06 | numeric | unsupported | unsupported | unsupported | no |
| GR-07 | categorical | unsupported | unsupported | unsupported | yes |
| GR-08 | categorical | unsupported | unsupported | unsupported | no |
| GR-09 | numeric | unsupported | unsupported | unsupported | no |
| GR-10 | qualitative | unsupported | unassessable | unsupported | yes |

### Falsification control

The set includes unsupported claims that contradict the source evidence: numeric (GR-06, GR-09), categorical (GR-07, GR-08), and qualitative (GR-10). The deterministic baseline flagged all four typed-field contradictions and returned `unassessable` for the qualitative claim rather than guessing; the judge flagged all five unsupported claims with field citations. No unsupported claim passed either candidate.

### Validation

| Check | Command / observation | Result |
| --- | --- | --- |
| Focused runner tests | `uv run pytest tests/unit/test_grounding_qualification.py -q` | **43 passed** |
| Default suite | `uv run pytest -q` | **531 passed / 5 skipped** |
| Static checks | `uv run ruff check ...`; `uv run pyright ...` on new/changed files | Ruff passed; Pyright 0 errors/warnings |
| No-call plan | `uv run python scripts/evaluate_grounding_candidate.py` | Prints the 10-case budget plan; no provider call |
| Live run | `uv run python scripts/evaluate_grounding_candidate.py --execute --acknowledge-budget 0.50` | 10/10 complete; `$0.001708`; no stop |

### Limitations and gate status

- Ten authored synthetic claims are a bounded qualification, not a representative population sample; no population-quality or production-grounding claim is made.
- Judge repeatability is **not measured** under the approved one-call-per-case budget; one completion per case supports no reliability claim. The observed `10/10` agreement on this set is a point result, not a repeatability estimate.
- The deterministic baseline only checks explicitly declared typed-field assertions and is `unassessable` for general semantic claims; the resulting `0/5` missed-support rate applies to the eight assessable cases, not to qualitative grounding generally.
- Fallback provider use on 3 cases is recorded; it does not create a promotion blocker because this qualification adds no gate, but it means the judge result is not uniformly primary-served evidence.
- Only validated verdicts and sanitized metadata were retained; raw prompts, completions, and secrets were not stored.

### Recommendation — 2026-12-09

The bounded evidence supports **deferring a qualitative grounding release gate**. On this authored set both candidates scored cleanly, but the deterministic baseline cannot assess qualitative claims, the judge's `10/10` result is untested for repeatability, and ten synthetic cases cannot establish a population bar. Recommendation: keep qualitative grounding as a qualification/observability aid, do not add a mandatory CI or promotion gate, and revisit only with a larger, independently labeled claim set and a repeatability measurement under a separately approved budget.

**Gate 5 result: PASSED — 2026-12-09.** The qualification ran within its call/cost budget, stopped conditions were respected, sanitized results and limitations are recorded, and no release gate was introduced. The defer/adopt decision on a future grounding gate remains a separate owner decision; this stage does not authorize one.

## Stage 6 — CI Integration & Regression Verification (P5-02/P5-03)

**Date:** 2026-12-09
**Status:** Passed — Gate 6 passed 2026-12-09.
**Authorization:** Owner directed Stage 6 on 2026-12-09. Scope was limited to wiring the approved offline controls into the existing CI test path and verifying regression behavior. No workflow change beyond the offline control step; no provider, data, DVC, model, prompt, threshold, or serving change.

### Change

`.github/workflows/ci.yml` `test` job gains one step after the full pytest suite:

```text
Run Offline Gate Controls (Tier 1 / Tier 3 / GX / Grounding)
```

It invokes `uv run pytest` with explicit node IDs so a renamed or missing control fails the step rather than silently disappearing:

| Control | Node IDs |
| --- | --- |
| Tier 1 pure gate | `tests/unit/test_promotion_gate.py` (5 tests) |
| Tier 1 export block/pass | `test_model_promotion.py::test_export_control_{passing_candidate_writes_only_temporary_bundle,high_auc_miscalibrated_candidate_is_blocked,calibrated_chance_auc_candidate_is_blocked,invalid_input_fails_closed}` |
| Tier 3 offline evaluator | `tests/unit/test_tier3_evaluation.py` (14 tests) |
| Evidence contract | `tests/unit/test_evaluation_evidence.py` |
| GX non-mutation | `test_data_contracts.py::test_build_bankruptcy_suite_does_not_mutate_tracked_suite` |
| Grounding (offline) | `tests/unit/test_grounding_qualification.py` |

The full suite (`uv run pytest tests/ -v`) remains the primary step; the new step makes the gate controls explicit and mandatory. All selected tests use synthetic fixtures only; none requires provider credentials, DVC, or raw data.

### Verification

| Check | Command / observation | Result |
| --- | --- | --- |
| CI workflow YAML | `python -c "yaml.safe_load(...)"` | Parses; `test` job has 6 steps; new step present |
| Gate-control step | `uv run pytest` on the selected node IDs `-q -rs` | **101 passed, 0 skipped** in 9.05 s |
| Clean-checkout skip behavior | Selected controls require no data/provider; `-rs` reported no skips | No control is data/provider-gated |
| Full suite | `uv run pytest tests/ -q` | **531 passed, 5 skipped** in 83.71 s |
| Skip inventory | Full-suite skip summary | 5 skips are all data/provider/Docker-gated tests outside the gate controls (live gateway smoke, raw-data/processed-data, doc-label); none is a gate control |
| Lint | `uv run ruff check .` | Passed |
| Type check | `uv run pyright` | 0 errors, 0 warnings |
| Module size | `uv run python scripts/check_module_size.py` | Passed |
| GX non-mutation | GX control test included in full suite; `git status` compared before/after | Tracked expectation suite unchanged; only the intended `ci.yml` edit is present |
| Failure propagation | Non-repo probe: a deliberate failing test run through `uv run pytest` | Exit code **1**; same runner as CI, so a failing control fails the job |
| Branch protection | `gh api repos/SebastianGarrido2790/ACRAS/branches/main/protection` | HTTP **404 "Branch not protected"** — `main` has no required status checks |

### Falsification

The expected-failure (block) controls executed through the same command the CI step uses and all passed, meaning the Tier 1 high-AUC/miscalibrated, chance-AUC, and invalid-input controls still detect a blocked export. Per the plan, no additional repo source mutation was introduced; the independent Tier 3 fail-closed mutation is reserved for Stage 7.

### Limitations and gate status

- `main` is **not protected** and has no required status checks. A failing workflow is observable but is **not** merge-blocking; no such claim is made.
- The local full suite runs with raw/processed data present; five non-gate tests skip in a clean checkout. The explicit gate-control step is unaffected by those skips.
- Failure propagation is evidenced by pytest's nonzero exit code; the deliberate mutation test of a gate control remains Stage 7 work.

**Gate 6 result: PASSED — 2026-12-09.** Offline controls execute without data/provider dependencies, a failing test returns nonzero, GX tests do not mutate the tracked suite, and the branch-protection status is verified (unprotected, so no merge-blocking claim).

## Stage 7 — Integrated Acceptance & One-Time Independent Falsification

**Date:** 2026-12-09
**Status:** Passed — Gate 7 passed 2026-12-09.
**Authorization:** Owner directed Stage 7 on 2026-12-09. Scope was limited to integrated acceptance verification and one independent Tier 3 fail-open mutation in a scratch copy. No production code, prompt, threshold, model, artifact, DVC, or serving change; the mutation was not committed.

### Integrated acceptance evidence

| Check | Command / observation | Result |
| --- | --- | --- |
| Full CI-equivalent suite | `uv run pytest tests/ -q` | **531 passed, 5 skipped** in 96.88 s |
| Lint | `uv run ruff check .` | Passed |
| Type check | `uv run pyright` | 0 errors, 0 warnings |
| Module size | `uv run python scripts/check_module_size.py` | Passed |
| Acceptance selection | P5-02 export controls + P5-03 evaluator + P5-04 grounding | **63 passed** in 10.06 s |
| Remote CI (Stage 6 step) | GitHub Actions run `48388793294` on `18c8e22` | **Success** (1m41s); new gate-control step executed |
| Working tree | `git status --porcelain` after acceptance | Only the intended Stage 7 doc edits; no source mutation |

### Feature acceptance

| Feature | Evidence | Result |
| --- | --- | --- |
| P5-02 Tier 1 export gate | 4 export controls: passing writes only a temp bundle; high-AUC/miscalibrated, chance-AUC, and invalid-input candidates raise and write no artifact | Pass/block behavior holds |
| P5-03 Tier 3 evaluator | 14 deterministic tests; authored set `tier3-golden-v3`; `7/7` detection and `0/13` false escalation at `0.50`; collapsed candidate blocked by `no_expected_diverge_detected` and `detection_below_approved_bar` | Gate 3 criterion holds |
| P5-04 Grounding | Stage 5 record: 10/10 cases, 0 missed/false support, 0 uncertain, `$0.001708`; offline runner tests 43 pass | Qualification record consistent |

**Dependency caveat.** Stage 7's plan lists inputs "Gates 0–6", but Gate 4 was explicitly **closed without passing** (Stage 4, 2026-12-08). Stage 7 was owner-directed and proceeds on Gates 0–3, 5, and 6 plus the owner's Stage 4 closure. This record does **not** claim Gate 4 passed, does not claim a promotion-ready Tier 3 candidate, and does not re-run provider evidence.

### Independent review and falsification

A fresh-context independent review was run before acceptance. It found the first mutation direction (`_escalate_reasons` guard → `if True:`) was wrong: that forces over-escalation (a fail-closed direction), not a bypass of the non-divergent rejection, and the P5-03 scorecard does not consult `evaluate_escalation`. That direction was discarded and is not evidence.

**Selected mutation — one line, scratch worktree at `18c8e22`:**

```python
# scripts/tier3_evaluation.py::evaluate_scorecard
- detected = tuple(case for case in expected_diverge if case.threshold_flagged)
+ detected = expected_diverge  # Stage 7 falsification: bypass non-detection rejection
```

This is the fail-open direction for the Tier 3 promotion rejection: every expected-diverge case is counted as detected, so a collapsed candidate that detects nothing is reported as `7/7` and can satisfy the detection bar. It bypasses the rejection of a non-divergent candidate.

**Observed detection:**

| Check | Result |
| --- | --- |
| Named negative control (`test_collapsed_candidate_is_not_promotion_ready`) | **FAILED** — `assert 7 == 0` on `scorecard.detected_count` |
| Explicit CI gate-control step (same node set as `.github/workflows/ci.yml`) | **1 failed, 100 passed**, exit **1** |
| Restoration (`git checkout -- scripts/tier3_evaluation.py`) and re-run | **46 passed** (`test_tier3_evaluation.py` + `test_evaluation_evidence.py`), exit **0** |
| Worktree removal | `git worktree list` shows only `C:/Users/sebas/Desktop/ACRAS 18c8e22 [main]` |
| Final tree | `git status --porcelain` clean apart from the intended Stage 7 docs |

The mutation was not committed. The required negative control and the CI gate step both fail under it, and both return green after restoration.

### Residual observations

- The P5-03 scorecard computes detection from `divergence_reaches_threshold` and does not call `evaluate_escalation`; the production escalation guard is covered separately by `tests/unit/test_escalation.py` and the per-case label check in `tests/unit/test_evaluation_evidence.py`. This is a layered-test observation, not a Gate 7 failure.
- An initial `if True:` mutation was rejected on independent review as over-escalation rather than a fail-open bypass; it is recorded here for honesty and is not counted as the required falsification.
- `main` remains unprotected; a failing CI job is observable but not merge-blocking.
- Five full-suite skips remain data/provider/Docker-gated; none is a gate control.
- The Tier 3 candidate remains not promotion-ready (Gate 4 not passed); this stage validates the controls, not a candidate.

**Gate 7 result: PASSED — 2026-12-09.** All applicable offline acceptance checks pass, P5-02/P5-03/P5-04 evidence is consistent, the independent Tier 3 fail-open mutation is detected by the named negative control and the CI gate step, the mutation is restored, and the final tree is clean.

## Stage 8 — ADR Consolidation & Phase Sign-Off

**Date:** 2026-12-09
**Status:** Passed — Gate 8 passed; **Phase 5 closed**. Owner sign-off recorded 2026-12-09.
**Authorization:** Owner directed Stage 8 and explicitly confirmed Phase 5 sign-off on 2026-12-09. No code, prompt, threshold, model, artifact, DVC, or serving change was made in Stage 8; this stage is documentation reconciliation and sign-off.

### Reconciliation — decided vs. built vs. verified

| Decision / SDD | Implemented evidence | Status |
| --- | --- | --- |
| D5-01 / P5-01 evidence contracts | `tests/evaluation_support.py`, versioned Tier 1 gate controls and `tier3-golden-v3`; separation/fail-closed tests | Verified |
| D5-02 / A-04 retain frozen Tier 1 model | No retrain or threshold change; `tier1_calibration_disclosure.md` status reconciled to record A-04 retain/no-retrain | Verified; disclosure updated |
| P5-02 Tier 1 export gate | `promote_and_export_model` pass/block controls; failing candidates write no artifact | Verified |
| P5-03 Tier 3 divergence/promotion | Offline scorecard (7/7, 0/13 at `0.50`), collapsed-candidate block, bounded candidate runner; live candidate not promotion-ready (Gate 4 not passed) | Verified; promotion not passed |
| P5-04 grounding qualification | 10-case runner and live qualification (10/10; 0 missed/false support; `$0.001708`); repeatability unmeasured; no gate | Verified; gate deferred |
| D5-03/04 CI and DVC boundary | Explicit offline gate-control CI step; no provider/DVC dependency; no full `dvc repro` | Verified with DVC limitation |
| D5-05 no qualitative gate by default | No grounding gate added; recommendation recorded | Verified |
| D5-06 grounding scope | Qualification isolated from divergence/escalation; judge untrusted, no tools/decision authority | Verified |

**ADR consolidation.** No new ADR is created or amended. The accepted ADR ledger (`ADR-001…ADR-034`) is unchanged; the Phase 5 work implements existing invariants/ADRs and introduces no new architectural decision meeting the ADR threshold. No prior accepted ADR was edited.

### Reconciliation of stale records

| Record | Reconcile action | Result |
| --- | --- | --- |
| R-15 (GX suite mutation) | Forward reconciliation note added to `pre-phase_4_remediation/remediation_plan.md`; historical 2026-11-01 status preserved | Current code/tests confirm non-mutation; full suite leaves tracked GX suite unchanged |
| A-04 (Tier 1 freeze/retrain) | `evaluations/tier1_calibration_disclosure.md` status and open conditions updated | Retain/no-retrain recorded (2026-10-23; reaffirmed D5-02); independent final evaluation remains open if retrain is later authorized |
| DVC status | Recorded as limitation; no remote, no `dvc.lock`, no full repro authorized | Clean-clone reproduction unverified; not a Phase 5 gate blocker |
| CI branch protection | Verified via `gh api` | `main` is **unprotected**; failing CI observable, not merge-blocking |
| Calibration-bound claims | PIR and disclosure retain the conservative CV Brier `0.022884`; test-set Brier marked optimistic | No population/independent calibration claim |

### Phase 5 PIR

Completed in [`implementation_plan.md`](implementation_plan.md) §8 with actuals, findings, severity, remediation, and status for all eight review items. Material findings: Gate 4 not passed (owner-accepted), DVC clean-clone unverified, `main` unprotected, grounding repeatability unmeasured. No finding is unresolved without an owner disposition.

### Gate outcomes

| Gate | Outcome |
| --- | --- |
| Gate 1 — evidence contracts | Passed 2026-12-04 |
| Gate 2 — Tier 1 export control | Passed 2026-12-04 |
| Gate 3 — Tier 3 offline criterion | Passed 2026-12-05; re-approved on v2/v3 2026-12-07 |
| Gate 4 — Tier 3 candidate promotion | **Not passed**; Stage 4 closed by owner 2026-12-08 |
| Gate 5 — grounding qualification | Passed 2026-12-09 (no gate added) |
| Gate 6 — CI integration | Passed 2026-12-09 |
| Gate 7 — integrated acceptance + falsification | Passed 2026-12-09 |
| Gate 8 — phase closure | Passed 2026-12-09 |

### Exit criteria and Phase 6 entry

- **Roadmap exit criterion:** a deliberately miscalibrated Tier 1 model and a deliberately non-divergent Tier 3 configuration are both demonstrably blocked — **met** by the Stage 2 export controls and the Stage 3/Stage 7 collapsed-candidate controls.
- **Phase 5 done:** versioned evidence, Tier 1 export gate, Tier 3 offline scorecard and bounded candidate runner, grounding qualification, CI offline controls, independent falsification, PIR, and reconciled records are complete.
- **Phase 6 may start** against the Phase 4 trace contract and the accepted gates. Entry limitations: Tier 3 candidate remains not promotion-ready (Gate 4 not passed); DVC clean-clone is unverified; `main` has no required checks; grounding has no gate. Phase 6 must not claim a promotion-ready candidate or population grounding from this phase.

### Residuals and limitations

- Gate 4 not passed: free-tier credentials cannot produce a clean primary-only Tier 3 candidate run; `tier3-prompts-v2` on `tier3-golden-v3` remains not promotion-ready.
- DVC: remote absent, no lockfile, no full `dvc repro` performed; clean-clone reproduction unverified.
- CI: `main` unprotected; a failing workflow is observable but not merge-blocking.
- Grounding: ten synthetic cases, judge repeatability unmeasured; recommendation is defer, not a gate.
- Five full-suite skips remain data/provider/Docker-gated; no gate control skips.

### Owner sign-off

On 2026-12-09 the owner reviewed the Phase 5 exit criteria and residuals (Gate 4 not passed and owner-closed 2026-12-08; DVC clean-clone unverified; `main` unprotected) and explicitly signed off Phase 5, authorizing Gate 8 closure.

**Gate 8 result: PASSED — 2026-12-09. Phase 5 is closed; Phase 6 may start.** All earlier gates passed except Gate 4, which is owner-closed with no passing candidate; material findings are resolved or owner-accepted; ADR/PIR/status records agree; exit evidence is complete; owner sign-off is recorded.

