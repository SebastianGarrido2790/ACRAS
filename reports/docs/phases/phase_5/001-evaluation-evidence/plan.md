# Technical Plan — 001 Evaluation Evidence

**Status:** APPROVED — owner approved 2026-12-02. Implementation remains blocked until the Phase 5 execution plan and Stage 0 gate are approved.
**Inputs:** `spec.md`; Phase 5 `implementation_plan.md` D5-01/D5-02/D5-03; Phase 5 `execution_plan.md`; PRD FR12/FR13; INV-2/3/4; ADR-011/014/016/018/027.

## 1. Objective and Scope

Create the minimal, versioned evidence records needed by the Tier 1 gate controls and Tier 3 evaluation. Keep observed outcome labels, synthetic gate controls, and authored persona expectations distinct.

This feature owns evidence and its validation contract only. The Tier 1 promotion guard is P5-02; the Tier 3 metric evaluator is P5-03. No model, provider, or serving changes belong here.

## 2. Design

### 2.1 Separate evidence assets

Maintain two independent records:

1. **Tier 1 gate controls:** small, deterministic arrays used only to prove the dual gate's pass/block behavior. Include a passing pair and a strong-AUC/miscalibrated pair. Label them `synthetic_gate_control`; do not publish their computed scores as model-quality results.
2. **Tier 3 golden set:** versioned `EvidenceBundle` v2 fixture references plus authored labels and rationale. Use 20 cases initially, retaining SC-01…SC-05 and adding cases to cover clear convergence, engineered divergence, boundary conditions, low-confidence-only escalation, evidence gaps, and incomplete-evidence scenarios with valid persona verdicts. Include at least one case per class; expand toward 40 only if the recorded coverage review identifies a missing case type.

The Tier 1 source data remains the existing pinned public dataset and its documented disclosure. It is not re-evaluated for a new calibration claim in P5-01. Synthetic arrays are sufficient for gate sensitivity; an independent Tier 1 quality evaluation is outside this feature.

### 2.2 Tier 3 case metadata

Keep evaluation labels outside `EvidenceBundle`; do not change schema v2 or weaken `extra="forbid"`. A small sidecar manifest references the existing bundle fixtures and carries:

- stable case ID and bundle-fixture path;
- case class (`converge`, `diverge`, `boundary`, `confidence_only`, `evidence_gap`, or `incomplete_evidence`);
- expected divergence label (`expected_diverge` / `expected_converge`) for each case; incomplete-evidence cases still carry three valid persona verdicts and remain in the relevant denominator;
- expected human-review reason(s), separately from divergence (for example, Tier 1 confidence-only review);
- short label rationale and source/provenance note;
- case-set version.

The reason label prevents a valid confidence-only HITL case from being counted as a false divergence escalation. Runtime worker-failure/incomplete controls remain separate from this golden set. Case labels remain author expectations, not observed production truth.

### 2.3 Shared evaluation-run metadata

Use a compact record when P5-03 emits a scorecard: evidence-set version, candidate/config version, evaluator version, per-case expected/observed results, aggregate metric denominators, and limitations. Persist the reviewed result with the Phase 5 stage evidence; do not add a tracking service or database.

### 2.4 Storage and boundaries

Recommended locations:

| Artifact | Location | Reason |
| --- | --- | --- |
| Tier 1 synthetic gate controls | `tests/fixtures/tier1_gate_controls.json` | Versioned with the test suite; no dataset download or model fit. |
| Tier 3 case manifest | `tests/fixtures/tier3_golden_manifest.json` | Small synthetic labels/rationales are reviewable in Git; payloads continue to use the existing SC bundle fixtures. |
| Test-only parsing/validation helper | `tests/evaluation_support.py` | Shared by fixture validation and later evaluator tests; not imported by production serving code. |
| Evidence validation tests | `tests/unit/test_evaluation_evidence.py` | Validate integrity, schema separation, and malformed records. |

No new dependency, DVC artifact, runtime configuration, EvidenceBundle field, or production package is required.

## 3. Data and Control Flow

1. Load the Tier 1 control record or Tier 3 manifest.
2. Validate required fields, allowed labels, unique IDs, referenced fixture existence, and `EvidenceBundle` v2 validity.
3. Validate that Tier 1 synthetic controls are never routed into a quality-reporting path.
4. Pass the validated Tier 3 case and its expected labels to P5-03; evaluation outputs include the manifest version and label rationale reference.
5. Record the approved set/version and limitations in phase evidence.

## 4. Affected Components

- Add `tests/fixtures/tier1_gate_controls.json`.
- Add `tests/fixtures/tier3_golden_manifest.json`.
- Add `tests/evaluation_support.py`.
- Add `tests/unit/test_evaluation_evidence.py`.
- Reuse `tests/fixtures/sc_01…sc_05_bundle.json`; no bundle-schema edits.
- Record corpus review/version in the Phase 5 execution plan's Stage 1 record when implementation begins.

These paths are proposed implementation boundaries, not new architectural components. The SDD does not authorize changes outside them.

## 5. Testing Strategy

- **Valid controls:** both Tier 1 control records load; all referenced Tier 3 fixtures load as `EvidenceBundle` v2.
- **Integrity:** case IDs unique; expected labels valid; manifest references exist; case-set version present.
- **Label semantics:** divergence expectation is distinct from expected human-review reasons; SC-05 is not counted as a divergence false positive solely because low confidence routes it to review; incomplete-evidence cases with valid verdicts remain classifiable.
- **Separation:** Tier 1 gate controls cannot be interpreted as observed calibration data; Tier 3 fixture labels cannot be used as `y_true` for Brier.
- **Failure controls:** missing label, duplicate ID, unknown bundle path, unsupported schema version, malformed manifest, or invalid bundle fails closed.
- **Reproducibility:** same versioned inputs yield identical parsed case order and metadata.
- **Hygiene:** no real PII or credentials; the GX suite and raw dataset remain unchanged by tests.

## 6. Security, Observability, and Recovery

- All case text and labels are test data, not runtime authority.
- Evaluation metadata is logged/reported without prompts, credentials, or real borrower information.
- No external service is accessed by P5-01.
- Files are version-controlled, human-reviewable fixtures. Recovery is a localized Git change; no data migration or production rollback is needed.

## 7. Risks and Traceability

| Risk | Control |
| --- | --- |
| Authored labels reflect one author's assumptions | Keep label rationale, classify cases as engineered, and report the set's limits. |
| Persona review escalation conflated with divergence | Store expected review reasons separately; score false divergence escalation by its own reason code. |
| A synthetic gate control is misread as a calibration estimate | Label the asset as a gate control and assert no quality-reporting use. |
| Set grows without a coverage need | Begin at 20; expand toward 40 only with a recorded coverage gap. |
| Existing test split is used as an independent result | Preserve the selection-leakage disclosure; do not issue a fresh empirical claim in this feature. |

| Requirement | Plan section | Primary evidence |
| --- | --- | --- |
| P5-EV-01/02 | §2.1, §3, §5 | Separate labels/assets; separation tests |
| P5-EV-03/04/07 | §2.2/2.3, §5 | Manifest validation and version trace |
| P5-EV-05 | §3, §5 | Offline deterministic fixture tests |
| P5-EV-06 | §6 | Synthetic/public-data scan |

## 8. Decisions and Approval

- **Recommended:** use test-only JSON assets plus a shared test-support validator; no production evaluator or new storage service.
- **Approved scope:** start with 20 Tier 3 cases, retain SC-01…SC-05, include converge/diverge/boundary/incomplete coverage, and expand toward 40 only when the coverage review demonstrates a gap.
- **No new ADR proposed.** These choices reuse the existing fixture, Git, DVC, and evidence-bundle boundaries.

**Approval:** Owner approved 2026-12-02. Tasks are approved for the P5-01 scope but do not begin until the Phase 5 execution plan and Stage 0 gate are approved.
