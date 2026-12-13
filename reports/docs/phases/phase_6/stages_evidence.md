# Phase 6 — Stage Evidence

**Phase:** 6 — Dashboard & Audit Layer
**Status:** Stage 3 passed 2026-12-12 — Stage 4 authorized on owner approval.
**Authority:** `execution_plan.md` controls the stage sequence and gates; this file records observed stage evidence and outcomes.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | ✅ Passed — 2026-12-11 | This record |
| 1 | Dual-Block Contracts & Tier 2 `v2` Assembly Path | ✅ Passed — 2026-12-12 | This record |
| 2 | `AuditRecord` Envelope & Report Reconstruction Contract | ✅ Passed — 2026-12-12 | This record |
| 3 | Append-Only SQLite `AuditStore` with Integrity Verification | ✅ Passed — 2026-12-12 | This record |
| 4 | End-to-End Orchestrator, Sample Profiles & CLI | Not started | — |
| 5 | FastAPI App Factory, Dependency Group & Health | Not started | — |
| 6 | JSON API, HTML Views & Escalation Queue | Not started | — |
| 7 | Execution Modes, Pacing Qualification & Governance Disclosures | Not started | — |
| 8 | Phase Validation, ADR Consolidation & Sign-Off | Not started | — |

---

## Stage 0 — Pre-Implementation Verification & Dependency Check

**Date:** 2026-12-11
**Baseline commit:** `b384e57` (HEAD; docs-only commits on top of Phase 5 planning baseline `f2b24f6` — zero production code delta)

### Preconditions (§2 of execution plan)

| Precondition | Result |
| --- | --- |
| All Phase 6 decisions (`D6-01`…`D6-06`) approved/acknowledged in `implementation_plan.md` | ✅ Confirmed |
| Phase 5 sign-off on record (`stages_evidence.md` Gate 8, 2026-12-09) | ✅ Confirmed |
| Both SDD packages approved with `spec.md`, `plan.md`, `tasks.md` present | ✅ Confirmed |
| `main` baseline `531 passed, 5 skipped`; Ruff/Pyright/module-size clean | ✅ Confirmed |
| Required invariants (`INV-1/2/4/6/9/10`) unchanged and verifiable | ✅ Confirmed |
| No `GEMINI_API_KEY` or `GROQ_API_KEY` committed to any tracked file | ✅ Confirmed — scan returned no matches |
| `D6-05a` spending cap (`≤ $0.05`) confirmed | ✅ Confirmed |

### Verification results

| Check | Result |
| --- | --- |
| `uv run pytest --tb=short -q` | 531 passed, 5 skipped, 71 warnings |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS — all files under 1,000 lines |
| `src/assessment/` exists | False — no Phase 6 production code |
| `src/dashboard/` exists | False — no Phase 6 production code |
| `artifacts/promoted_model_bundle.joblib` | Present — 818,437 bytes |
| `Tier1ModelService` load | OK — `xgboost` / `isotonic` / Brier `0.020766` / AUC `0.9595` |
| `Tier3Trace` fields (13) | Intact — matches Phase 4/5 closure; `EvidenceBundle` and version metadata absent (known gap, addressed by D6-02) |
| `build_report` signature | Intact — `(bundle, verdicts, escalation, *, divergence, divergence_threshold, tier1_confidence, tier1_confidence_proxy)` |
| `EvidenceBundle` v2 fields | All present — `accounting_profile`, `provenance`, `synthetic_assumptions`, and all 4 Tier 3 fields confirmed |
| `run_simulation_pipeline` | Intact — `(bundle, config) -> EvidenceBundle`; v1 behavior confirmed |
| `CANONICAL_FEATURES` count | 94 |
| `ACCOUNTING_PROFILE_KEYS` count | 11 |

### Notes for Stage 1

`EvidenceBundle` canonical import is from `src/tier2_simulation/service.py` (no separate `schemas.py` in that package). Stage 1 must import from there or from `src/agents/orchestration/` where it is also re-exported; confirm the canonical path before writing `src/assessment/models.py`.

### Gate

✅ **Passed.** `pytest` 531 passed / 5 skipped; Ruff/Pyright/module-size clean; all preconditions confirmed; no Phase 6 production code exists. Stage 1 authorized.

---

## Stage 1 — Dual-Block Contracts & Tier 2 `v2` Assembly Path

**Date:** 2026-12-12
**Baseline:** Stage 0 at `b384e57`; all changes below are uncommitted.

### Delivered

| Artifact | Change |
| --- | --- |
| `src/assessment/__init__.py` | New package shell (Stage 1 scope only). |
| `src/assessment/models.py` | `AssessmentRequest`, `ExecutionMode`, provenance constants. Pre-coercion validators enforce exactly `94` canonical keys and exactly `11` accounting keys, finite numbers, no dropped duplicate, and explicit provenance. |
| `src/assessment/tier1_client.py` | `Tier1Scorer` protocol, `InProcessTier1Scorer`, `HttpTier1Scorer` (`ACRAS_TIER1_URL`, injectable synchronous client), `Tier1ScoringError`. |
| `src/tier2_simulation/service.py` | Added `run_v2_simulation_pipeline(request, scorer, config)`; `run_simulation_pipeline` (v1) unchanged. |
| `src/tier2_simulation/__init__.py` | Re-exports `run_v2_simulation_pipeline`. |
| `tests/unit/test_assessment_pipeline.py` | 21 new tests (dual-block validation, provenance, v2 preservation, v1 regression, scorer parity). |

### Contract notes (implementation decisions inside approved scope)

- `AssessmentRequest.provenance` must tag all four Tier 3 fields; `financial_ratios` and `p90_pd` may be supplied only as `derived` and otherwise default to `derived` during assembly.
- `execution_mode` is required on the request (no hidden default); dashboard behavior remains `P6-02` scope.
- Ratios come only from `accounting_profile`; `raw_features` is never a ratio source on the v2 path.
- HTTP parity uses the real FastAPI `TestClient` as the adapter's sync client, so both paths validate the same `InferenceRequest`/`InferenceResponse` contract.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest -q` | **552 passed, 5 skipped**, 113 warnings |
| Pre-existing skips | Unchanged at 5; new tests add 0 skips |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS — all files under 1,000 lines |
| `tests/unit/test_simulation.py` + `test_evidence_bundle_v2.py` | Passed unchanged |
| Coverage report | Not run at Stage 1 — deferred to `P6A-T05` |

### Falsification

- `run_simulation_pipeline` given a bundle carrying `accounting_profile` returns `schema_version="v1"` with `accounting_profile is None` (`test_v1_pipeline_still_drops_v2_fields`) — the known defect is reproduced.
- `run_v2_simulation_pipeline` returns a validated `EvidenceBundle` with `schema_version="v2"`, `accounting_profile` populated, and the four Tier 3 fields preserved (explicit values or `None`).

### Not yet verified (by design)

- `AuditRecord`, `VersionManifest`, reconstruction, storage, Tier 3 execution, sample profiles, and CLI — Stages 2–4.
- No end-to-end Tier 1 → Tier 2 → Tier 3 run yet; `tier1_meta` is carried by the scorer contract but not persisted.

### Gate

✅ **Passed.** All new tests pass; `v1` Tier 2 tests unchanged with zero regressions; Ruff/Pyright/module-size clean; the v2 assembly path yields `accounting_profile is not None`. Stage 2 authorized on owner approval.

---

## Stage 2 — `AuditRecord` Envelope & Report Reconstruction Contract

**Date:** 2026-12-12
**Baseline:** Stage 1 at `d4d8124`; changes below are uncommitted.

### Delivered

| Artifact | Change |
| --- | --- |
| `src/assessment/models.py` | Added `VersionManifest`, `Tier1VersionInfo`, `Tier3VersionInfo`, `AuditRecord`, and `compute_prompt_digest()`. CV Brier pinned to `0.022884` with the selection-optimistic caveat. |
| `src/assessment/reconstruct.py` | `reconstruct_report(record)`, `compute_report_sha256()`, `ReconstructionError`, `ReportIntegrityError`. |
| `src/assessment/__init__.py` | Package description updated for Stage 2 scope. |
| `tests/unit/test_audit_record.py` | 15 new tests (version pins, envelope constraints, byte-identical reconstruction, digest-mismatch and incomplete paths). |

### Contract notes

- `AuditRecord` is frozen and `extra="forbid"`, with `audit_schema_version="1.0"`, UTC-only `created_at`, a v2 bundle, the unmodified `Tier3Trace`, `VersionManifest`, and `report_sha256`.
- `report_sha256` must be present for `success`/`escalate` and absent for `incomplete`; both directions are enforced by validators.
- `compute_prompt_digest()` reuses the Phase 5 candidate runner's file-order recipe over `digest`, `cro`, `growth`, `capital`. The prompt modules themselves were not modified, so the digest still describes the evaluated prompt set.
- Reconstruction rebuilds via `build_report` from the stored bundle and trace values only; it imports no Tier 1/2/3 runner and makes no provider call.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest -q` | **567 passed, 5 skipped**, 113 warnings |
| New tests | 15 passed; total new skips remain 0 |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS — all files under 1,000 lines |
| `Tier3Trace` schema | Unchanged — no fields added |

### Falsification

- Byte-identical reconstruction verified for synthetic `success` and `escalate` records.
- A tampered `report_sha256` raises `ReportIntegrityError` (fails closed).
- An `incomplete` record reconstructs to `None`; setting a digest on it is rejected at record construction.

### Not yet verified (by design)

- Reconstruction has not yet been exercised against a real `run_tier3` outcome; Stage 4's end-to-end orchestrator will prove that path.
- Append-only storage, sample profiles, and the CLI remain Stages 3–4.

### Gate

✅ **Passed.** Byte-identical reconstruction; SHA-256 mismatch fails closed; `incomplete` returns `None`; `Tier3Trace` unchanged; Ruff/Pyright/module-size clean. Stage 3 authorized on owner approval.

---

## Stage 3 — Append-Only SQLite `AuditStore` with Integrity Verification

**Date:** 2026-12-12
**Baseline:** Stage 2 at `a1c162d`; code and tests committed in the Stage 3 commit groups.

### Delivered

| Artifact | Change |
| --- | --- |
| `src/assessment/audit_store.py` | New `AuditStore` with `initialize()`, `save()`, `get()`, `list_runs()`, and `verify_integrity()`. WAL-mode `audit_runs` table, indexed lookup, `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, canonical-JSON SHA-256, and verified reads. Default path `artifacts/audit/acras_audit.db`, overridable via `ACRAS_AUDIT_DB`. |
| `tests/unit/test_audit_store.py` | 20 new tests: schema/WAL/triggers, no mutation API, round-trip, incomplete-record persistence, duplicate rejection, missing record, canonical payload, tamper falsification (JSON, digest, malformed, non-canonical, indexed column), filtered/ordered listing, argument validation, and path configuration. |

### Contract notes

- The store exposes no `update()` or `delete()` method; the database triggers abort any direct mutation.
- `canonical_record_json()` serializes with sorted keys and no whitespace. `EvidenceBundle.p90_pd` is a computed field derived from `pd_band` and is excluded from the canonical form (it is recomputed on read); this keeps the stored envelope valid against `extra="forbid"` without persisting a redundant, independently tamperable value.
- Reads recompute the digest over the stored JSON, validate the `AuditRecord` envelope, re-canonicalize it, and re-check every indexed column before returning.
- A duplicate `run_id` raises `DuplicateRunError` and leaves the original record intact.
- `list_runs()` supports status filtering, pagination, and newest-first ordering by `created_at`.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest tests/unit/test_audit_store.py -q` | **20 passed** |
| `uv run pytest tests/unit/test_audit_store.py --cov=src.assessment.audit_store` | **100%** (95 statements, 0 missed) |
| `uv run pytest -q` | **590 passed, 2 skipped**, 113 warnings |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS — all files under 1,000 lines |
| Working-tree SQLite artifact | None — `artifacts/audit/` absent after the suite |

### Falsification

- `UPDATE` and `DELETE` statements abort with `sqlite3.IntegrityError` and the stored record remains readable.
- Tampered JSON, a tampered digest, malformed JSON with a recomputed digest, non-canonical JSON with a recomputed digest, and an indexed-column mismatch each raise `AuditIntegrityError` on read.
- A duplicate `run_id` is rejected without overwriting the first record.
- Tests use `tmp_path`; no database is created in the repository tree.

### Not yet verified (by design)

- Multi-process concurrent writers and lock-contention behavior are not exercised; the default SQLite timeout applies.
- The CLI and end-to-end orchestrator will consume the store in Stage 4.

### Gate

✅ **Passed.** All `AuditStore` tests pass against `tmp_path`; tamper cases fail closed; `UPDATE`/`DELETE` triggers abort; Ruff/Pyright/module-size clean; no SQLite file is created in the working tree. Stage 4 authorized on owner approval.

**Note on the full-suite run:** the first full-suite execution hit one transient failure in `tests/integration/test_container.py::test_live_container_service_scoring` because the container exceeded the test's 10-second health window during a cold start. The container was confirmed healthy at ~20 seconds, the isolated test then passed in 10.00 seconds, and the subsequent full-suite run was green (`590 passed, 2 skipped`). The failure is environmental and unrelated to Stage 3 code.
