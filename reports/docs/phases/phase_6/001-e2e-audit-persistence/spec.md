# Feature Specification — 001 End-to-End Assessment & Audit Persistence

**Status:** ✅ APPROVED — owner approved 2026-12-11; implementation remains gated by the Phase 6 `execution_plan.md` and stage authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer
**Feature ID:** P6-01
**Authority:** [`../implementation_plan.md`](../implementation_plan.md) decisions **D6-01**, **D6-01a**, **D6-02**, **D6-03**, **D6-06** (approved/acknowledged 2026-12-10); PRD FR1–FR9; `invariants.md` (INV-1/2/4/6/9/10).
**Execution:** Phase 6 `execution_plan.md` (not yet drafted). This spec defines feature behavior only.

---

## 1. Context and Problem

No module connects Tier 1 scoring (`94` canonical features) to Tier 2 simulation (`11` accounting keys) and Tier 3 interpretation (`EvidenceBundle` v2). `run_simulation_pipeline` emits `v1`, drops `v2` fields, and its fallback ratio path fails when given `94` Tier 1 features. `Tier3Trace` records convergence and provider evidence but omits the input bundle, version pins, and timestamps, so `Tier3Report` cannot be reconstructed from it. No durable trace store exists.

Phase 6 must deliver the backend half of the audit layer: one validated structured-profile assessment that runs end to end, plus an immutable, tamper-evident record from which a completed report is provably reconstructible without re-running any tier.

## 2. Objective and Expected Outcome

A Risk Manager or automated caller submits one structured company profile; the system deterministically produces Tier 1 PD/rating, Tier 2 bands/ratios into a valid `EvidenceBundle` v2, and a Tier 3 outcome. Every run that reaches Tier 3 is persisted as an immutable `AuditRecord`; completed reports are reconstructible byte-for-byte from the stored record alone.

**Success means:** the Roadmap Phase 6 exit criterion is demonstrable — a completed report is fully reconstructible from stored trace data without re-running Tier 1, Tier 2, or Tier 3 — with no fabricated `94 ↔ 11` mapping and no durable secret or raw-prompt retention.

## 3. Scope

### In scope

- A structured dual-block assessment input: `94` canonical Tier 1 features + `11` accounting keys + optional Tier 3 fields + explicit provenance/synthetic assumptions.
- Tier 1 scoring via the existing service, with an in-process default and an optional HTTP adapter boundary.
- A v2-preserving Tier 2 assembly path that keeps existing `v1` behavior and tests intact.
- Tier 3 execution through the existing graph, report, and trace contracts without changing their semantics.
- Checked-in, self-contained SME sample profiles that work in clean checkouts and offline CI.
- An immutable `AuditRecord` envelope, an append-only audit store, integrity verification, and deterministic report reconstruction.
- A runnable assessment and reconstruction path (CLI/Python) independent of the dashboard.

### Out of scope

- Dashboard, HTML templates, API routing, and escalation-queue presentation (feature `002-risk-dashboard-api`; D6-03a/D6-04).
- Final `live_gateway` vs. `offline_replay` product behavior and governance banners (D6-05; `002`). This feature only records the execution mode and supports deterministic test seams.
- Tier 1 retraining, feature-policy change, threshold/calibration change, or serving bundle replacement.
- Tier 2 engine, simulation parameter, or ratio-formula change.
- Tier 3 prompt tuning, divergence/confidence/escalation logic changes, or Gate 4 re-runs.
- Production authentication, multi-tenancy, RBAC, external database, DVC remote, or retention/rotation policy.
- Human disposition writes or any post-run mutation (D6-03a read-only scope).

## 4. Actors and Responsibilities

| Actor | Responsibility |
| --- | --- |
| Caller (Risk Manager or CLI/API client) | Supplies a complete structured profile and requests an assessment; never supplies computed PD, bands, or verdicts as authority. |
| Assessment orchestrator | Validates input, invokes Tier 1 → Tier 2 v2 → Tier 3 in order, records the run, and returns the outcome. Holds no approval authority. |
| Tier 1 / Tier 2 deterministic services | Produce PD, rating, bands, and ratios. Accept no LLM output (INV-1). |
| Tier 3 layer | Produces persona verdicts, deterministic divergence/escalation, trace, and a report only for non-incomplete outcomes. |
| Audit store | Accepts append-only records, returns records by identity, and verifies integrity. Performs no update/delete. |
| Human reviewer | Reads outcomes and reports. Final credit authority remains human (INV-10). |

## 5. Functional Requirements

### 5.1 Structured profile input (D6-01; PRD FR1)

- **P6-01-FR-01:** The system MUST accept an assessment request containing `company_id`, `raw_features` with exactly the `94` canonical Tier 1 feature keys, `accounting_profile` with exactly the `11` required accounting keys, optional `covenant_flags`, `revenue_growth_rate`, `pipeline_value_estimate`, `concentration_flag`, and explicit `provenance`/`synthetic_assumptions`.
- **P6-01-FR-02:** The system MUST reject missing, unknown, duplicate, non-finite, or out-of-range inputs before any scoring occurs. Rejection MUST be a typed, machine-readable error, never a defaulted or coerced value.
- **P6-01-FR-03:** The system MUST NOT derive Tier 1 features from the `11` accounting keys or derive accounting keys from Tier 1 features. The two blocks remain structurally explicit (A-01 / ADR-023 / ADR-033).
- **P6-01-FR-04:** The system MUST reject an assessment that supplies only one block, or that relies on the existing `raw_features` ratio fallback for v2 execution.

### 5.2 Tier 1 invocation boundary (D6-01a)

- **P6-01-FR-05:** Tier 1 scoring MUST default to the existing in-process service behind a narrow scorer boundary, and MUST support an optional HTTP adapter targeting the standalone Tier 1 service when configured.
- **P6-01-FR-06:** The Tier 1 serving module, its container, and its dependency set MUST remain unchanged and lean (ADR-010 / ADR-022).
- **P6-01-FR-07:** Both the in-process and HTTP paths MUST be verified against the same Tier 1 contract so they cannot silently diverge.

### 5.3 Tier 2 v2 assembly (D6-01; PRD FR2–FR5; INV-1/2)

- **P6-01-FR-08:** Tier 2 MUST compute the PD band using the existing seeded Monte Carlo configuration and MUST compute financial ratios exclusively from the validated `accounting_profile`.
- **P6-01-FR-09:** The assembled `EvidenceBundle` MUST be `schema_version="v2"` and MUST preserve `accounting_profile`, `provenance`, `synthetic_assumptions`, and all supplied Tier 3 fields.
- **P6-01-FR-10:** The existing `v1` Tier 2 entry point and its tests MUST continue to behave unchanged; v2 assembly is an additional path, not a replacement.
- **P6-01-FR-11:** Tier 1 and Tier 2 results MUST be computed only by deterministic code and MUST NOT accept or incorporate any LLM output (INV-1).

### 5.4 Tier 3 execution (PRD FR6–FR8; INV-4/6/9/10)

- **P6-01-FR-12:** The orchestrator MUST invoke the existing Tier 3 graph with the validated v2 bundle, configured thresholds and bounds, and a correlation identity; it MUST NOT re-implement divergence, escalation, or report logic.
- **P6-01-FR-13:** Tier 3 outcomes MUST remain exactly `success`, `escalate`, or `incomplete` with existing machine-readable reasons. `escalate` and `incomplete` MUST require human review; no outcome or stored field may imply loan approval (INV-10).
- **P6-01-FR-14:** The orchestrator MUST accept an injected Tier 3 completer so offline tests can replay scripted persona verdicts through the real convergence, report, and persistence path; live execution MUST route only through the existing gateway (INV-6).

### 5.5 Sample profiles (D6-01)

- **P6-01-FR-15:** The system MUST ship a small set of checked-in, self-contained SME sample profiles, each carrying a valid `94`-feature Tier 1 vector, `11` accounting amounts, optional Tier 3 fields, and explicit provenance.
- **P6-01-FR-16:** Sample profiles and automated tests MUST NOT require DVC data, provider credentials, network access, or a pre-existing audit database.

### 5.6 AuditRecord envelope (D6-02; PRD FR9)

- **P6-01-FR-17:** Every run that produces a Tier 3 outcome MUST be persisted as an immutable, schema-versioned `AuditRecord` with `extra="forbid"` and frozen semantics.
- **P6-01-FR-18:** The record MUST contain: a unique `run_id`, a UTC `created_at`, the `execution_mode`, the validated `EvidenceBundle` v2, the unmodified `Tier3Trace`, a typed `VersionManifest`, and `report_sha256`.
- **P6-01-FR-19:** `VersionManifest` MUST pin: Tier 1 `model_family`, `calibration_method`, `model_version`, bundle `brier_score`/`roc_auc`, conservative CV Brier `0.022884` with its selection-optimistic caveat; the Tier 2 `SimulationConfig` snapshot; and Tier 3 `PROMPT_VERSION`, prompt digest, `calibration`, divergence threshold, Tier 1 confidence threshold and proxy, and primary/fallback provider and model identifiers.
- **P6-01-FR-20:** `report_sha256` MUST be the SHA-256 digest of the deterministic `Tier3Report.markdown` for `success` and `escalate`, and MUST be `None` for `incomplete`.
- **P6-01-FR-21:** The record MUST NOT contain raw LLM prompts, raw completion text, API keys, or other credentials.

### 5.7 Durable store and immutability (D6-03)

- **P6-01-FR-22:** `AuditRecord`s MUST persist in an append-only store with indexed lookup by `run_id`, `company_id`, `created_at`, and outcome status.
- **P6-01-FR-23:** The store MUST expose no update or delete capability for audit records, and the storage layer MUST reject mutation attempts.
- **P6-01-FR-24:** Each stored record MUST carry a canonical-JSON SHA-256 integrity digest; reads MUST verify it and MUST fail closed on mismatch or malformed data.
- **P6-01-FR-25:** Duplicate `run_id` insertion MUST fail closed rather than overwrite an existing record.

### 5.8 Reconstruction (D6-02; Roadmap exit criterion)

- **P6-01-FR-26:** Given only a stored `AuditRecord`, the system MUST reconstruct the exact `Tier3Report` and Markdown using the deterministic report builder over the stored bundle, stored trace inputs/outcome, and pinned thresholds, without calling Tier 1, Tier 2, Tier 3, or any provider.
- **P6-01-FR-27:** Reconstruction MUST verify the recomputed Markdown SHA-256 against `report_sha256` and MUST fail closed if it differs.
- **P6-01-FR-28:** An `incomplete` record MUST reconstruct to "no report" with its stored reasons and human-review flag; reconstruction MUST never synthesize a partial report.
- **P6-01-FR-29:** Reconstruction MUST be possible from a runnable CLI/Python path independent of the dashboard, preserving the Roadmap de-scope guard (D6-06).

### 5.9 Run retrieval

- **P6-01-FR-30:** The system MUST retrieve a stored record by `run_id` and list records filtered by outcome status and ordered by `created_at`, without mutating any record.

## 6. Contracts

```text
AssessmentRequest
  company_id: str (non-empty)
  raw_features: dict[str, float]          # exactly 94 canonical keys
  accounting_profile: dict[str, float]    # exactly 11 required keys
  covenant_flags: list[str] | None
  revenue_growth_rate: float | None
  pipeline_value_estimate: float | None
  concentration_flag: bool | None
  provenance: dict[str, observed|derived|synthetic]
  synthetic_assumptions: dict[str, str] | None
  execution_mode: live_gateway | offline_replay
```

```text
AuditRecord (frozen, extra=forbid, versioned)
  audit_schema_version: "1.0"
  run_id: str
  created_at: UTC ISO-8601 timestamp
  execution_mode: live_gateway | offline_replay
  bundle: EvidenceBundle (v2, validated)
  trace: Tier3Trace (unmodified)
  versions: VersionManifest
  report_sha256: str | None
```

Storage record (conceptual): `run_id`, indexed `correlation_id`, `company_id`, `created_at`, `status`, `human_review_required`, `execution_mode`, canonical `audit_record_json`, `record_sha256`.

## 7. Edge Cases

- A `1`-key or partial `raw_features` mapping is rejected, not padded or mapped to `94` features.
- A missing or partial `accounting_profile` is rejected; the v2 path never falls back to Tier 1 features.
- `None` Tier 3 fields remain `None`; they are never coerced to `0.0`, `[]`, or `False`.
- `synthetic` provenance without a matching assumption, or `derived` provenance outside the defined derivations, is rejected.
- Non-finite (`NaN`, `Inf`) or out-of-range values are rejected before scoring.
- Tier 3 `incomplete` persists with `report_sha256=None` and no report.
- `cost_unknown` and fallback-provider cases remain valid `escalate` outcomes with reports.
- A missing model artifact, malformed config, or invalid sample profile fails closed with a typed error; it is never reported as a completed assessment.
- Reconstruction of a tampered, truncated, or digest-mismatched record fails closed.
- Two runs may share a `company_id`; `run_id` remains unique.

## 8. Error Handling Behavior

| Condition | Required behavior |
| --- | --- |
| Invalid profile (keys, types, finiteness, provenance) | Reject before Tier 1; typed validation error; no audit record. |
| Tier 1 artifact/config unavailable | Fail closed; typed error; no fabricated PD or report. |
| Tier 2 simulation/config error | Fail closed; no v2 bundle persisted. |
| Tier 3 incomplete | Persist the record with no report and `report_sha256=None`; require human review. |
| Storage unavailable or write fails | Return failure; do not claim the run is auditable. |
| Duplicate `run_id` | Reject; preserve the existing record. |
| Record malformed or digest mismatch | Reject read/reconstruction; surface an integrity error. |
| Reconstructed Markdown hash mismatch | Reject reconstruction; never return unverified prose. |

## 9. Non-Functional Requirements

- **Determinism:** identical inputs, config, and scripted verdicts produce identical bundle values, trace content (excluding wall-clock/identity fields), report, and Markdown hash.
- **Auditability:** every completed run exposes full input, calculation, version, and escalation lineage from the stored record alone.
- **Offline verification:** the full assessment and reconstruction test path runs with no network, provider keys, DVC data, or external database.
- **Security:** strict schema validation, parameterized storage access, no secrets or raw prompts/completions persisted, and integrity checks on every read.
- **Performance:** Tier 1 + Tier 2 in-process execution must remain within the existing latency discipline; reconstruction must not invoke simulation or models.
- **Boundaries:** no change to Tier 1 or Tier 2 deterministic semantics, `EvidenceBundle` v2 compatibility, provider/model pins, or Tier 3 convergence behavior.

## 10. Constraints and Traceability

- **D6-01 / D6-01a:** dual-block input, v2 preservation, in-process default with optional HTTP Tier 1 adapter.
- **D6-02:** `AuditRecord` envelope and deterministic reconstruction contract.
- **D6-03:** append-only SQLite storage with canonical JSON and SHA-256; path configured outside version control; temporary paths in tests.
- **D6-06:** hermetic offline verification, boundary sanitization, and a UI-independent assessment/reconstruction path.
- **INV-1/2/4/6/9/10:** deterministic tiers, single versioned bundle, deterministic divergence, gateway-only LLM calls, HITL routing, and no auto-approval.
- No new third-party database, ORM, or external service is introduced by this feature.

## 11. Acceptance Criteria

1. A valid dual-block profile executes Tier 1 → Tier 2 v2 → Tier 3 and yields a valid v2 bundle plus a typed Tier 3 outcome; existing `v1` Tier 2 tests remain unchanged and pass.
2. No `94 ↔ 11` derivation exists in code or fixtures; one-block or partial-block requests are rejected.
3. The persisted `AuditRecord` contains the complete v2 bundle, unmodified trace, version manifest, and integrity digest, with no secrets or raw prompts/completions.
4. A completed `success`/`escalate` report reconstructs byte-identically from the stored record alone with no tier or provider call, and the Markdown hash verifies.
5. An `incomplete` run persists with no report and reconstructs to no report with its reasons.
6. Tampering with or omitting a stored field is detected and fails closed; duplicate `run_id` insertion is rejected.
7. The audit store exposes no update/delete path; append-only behavior is demonstrated by test.
8. Checked-in sample profiles run in a clean checkout with no DVC remote, network, provider keys, or pre-existing database.
9. The CLI/Python assessment and reconstruction path works without the dashboard.
10. Ruff, Pyright, module-size check, and the full test suite pass; new code meets the project coverage floor.

## 12. Definition of Done

The dual-block assessment path, v2 Tier 2 assembly, immutable `AuditRecord` store, deterministic reconstruction, and sample profiles are implemented and verified. Reconstruction is demonstrated from stored data alone, tamper and incomplete paths are falsification-tested, existing `v1` guarantees remain intact, and the Post-Implementation Review rows for `D6-01`, `D6-01a`, `D6-02`, `D6-03`, and `D6-06` are completed with actual evidence.

## 13. Clarification Gate

- **Q-1 — Non-blocking scoping interpretation:** failures before a Tier 3 outcome exists (invalid input, Tier 1/Tier 2 failure) produce typed errors and no `AuditRecord`, because there is no trace to persist. Owner may instead require a separate failure record; that would be a scope change.
- **Q-2 — Deferred to `002`:** the user-facing `live_gateway` vs. `offline_replay` behavior, banners, and pacing default remain governed by D6-05/D6-05a. This feature records the mode and provides deterministic test seams only.
- **Q-3 — Not specified:** retention, rotation, export format, and backup policy beyond append-only storage are out of scope for Phase 6.
- No conflict with an invariant, accepted ADR, or approved decision was identified.

## 14. References

- [Phase 6 decisions](../implementation_plan.md)
- [PRD FR1–FR9](../../../grounding/prd.md)
- [Implementation Roadmap](../../../implementation_roadmap.md)
- [Standing Invariants](../../../../../invariants.md)
- [System Design & ADR Ledger](../../../architecture/system_design.md)
- [Tier 1 calibration disclosure](../../../evaluations/tier1_calibration_disclosure.md)
- [EvidenceBundle v2 contract](../../pre-phase_4_remediation/evidence_bundle_v2_contract.md)
- [Wave A Return (A-01/A-05)](../../pre-phase_4_remediation/wave_a_return.md)
- [Phase 5 stage evidence](../../phase_5/stages_evidence.md)
