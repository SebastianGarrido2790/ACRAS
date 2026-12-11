# Tasks — 001 End-to-End Assessment & Audit Persistence

**Status:** ✅ APPROVED — owner approved 2026-12-11 with the specification and technical plan; execution remains gated by the Phase 6 `execution_plan.md` and stage authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer (`P6-01`)
**Authority:** [`spec.md`](spec.md) and [`plan.md`](plan.md).

---

## P6A-T01 — Dual-block contracts, Tier 1 scorer boundary, and Tier 2 `v2` assembly

- **Objective:** Implement `AssessmentRequest`, `Tier1Scorer` (in-process default + optional HTTP adapter), and `run_v2_simulation_pipeline` without altering `v1` Tier 2 behavior.
- **Requirements:** `P6-01-FR-01`…`11`.
- **Affected components:** `src/assessment/models.py`, `src/assessment/tier1_client.py`, `src/tier2_simulation/service.py`.
- **Done when:** Dual-block requests validate `94` + `11` keys; partial/non-finite inputs fail before scoring; `v2` bundles preserve `accounting_profile`, `provenance`, `synthetic_assumptions`, and Tier 3 fields; existing `v1` tests pass unchanged; `InProcessTier1Scorer` and `HttpTier1Scorer` match.

## P6A-T02 — `AuditRecord` envelope and deterministic report reconstruction

- **Objective:** Define `AuditRecord` and `VersionManifest`, plus `reconstruct_report(record)` that rebuilds `Tier3Report` from stored data alone and verifies `report_sha256`.
- **Requirements:** `P6-01-FR-17`…`21`, `P6-01-FR-26`…`28`.
- **Affected components:** `src/assessment/models.py`, `src/assessment/reconstruct.py`.
- **Done when:** Completed `success`/`escalate` records reconstruct byte-identical `Tier3Report.markdown` without calling Tier 1/2/3; `incomplete` reconstructs to `None`; `report_sha256` mismatch fails closed; zero secrets or raw prompts/completions appear.

## P6A-T03 — Append-only SQLite `AuditStore` with integrity verification

- **Objective:** Implement `AuditStore` (`sqlite3` WAL) with `audit_runs` table, `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, canonical-JSON `record_sha256` checks, and indexed retrieval.
- **Requirements:** `P6-01-FR-22`…`25`, `P6-01-FR-30`.
- **Affected components:** `src/assessment/audit_store.py`.
- **Done when:** Records append cleanly; duplicate `run_id` is rejected; `UPDATE`/`DELETE` attempts fail at the DB layer; tampered JSON or digest fails closed on read; `list_runs` filters by status and orders by `created_at`.

## P6A-T04 — End-to-end orchestrator, checked-in sample profiles, and CLI path

- **Objective:** Wire `run_assessment(...)`, ship self-contained `94`-feature SME sample profiles, and provide a UI-independent CLI (`assess`, `list`, `reconstruct`).
- **Requirements:** `P6-01-FR-12`…`16`, `P6-01-FR-29`.
- **Affected components:** `src/assessment/orchestrator.py`, `src/assessment/sample_profiles.json`, `src/assessment/cli.py`.
- **Done when:** Sample profiles execute end-to-end offline (no DVC data or provider keys) and persist valid `AuditRecord`s; CLI runs `assess`, `list`, and `reconstruct` without any dashboard dependency.

## P6A-T05 — Hermetic test suite, falsification checks, and static validation

- **Objective:** Add unit/integration tests covering all acceptance criteria, tamper/incomplete falsification, and Tier 1 HTTP parity; verify Ruff, Pyright, module-size, and coverage.
- **Requirements:** `P6-01-FR-01`…`30`; Acceptance Criteria 1–10.
- **Affected components:** `tests/unit/test_assessment_pipeline.py`, `tests/unit/test_audit_store.py`.
- **Done when:** All new and existing tests pass offline (`0` new skips); tamper and `incomplete` falsifications fail closed as expected; `ruff check .`, `pyright`, and `scripts/check_module_size.py` pass.

---

## Traceability

| Requirement Group | Task(s) |
| --- | --- |
| `P6-01-FR-01`…`11` | `P6A-T01`, `P6A-T05` |
| `P6-01-FR-12`…`16`, `P6-01-FR-29` | `P6A-T04`, `P6A-T05` |
| `P6-01-FR-17`…`21`, `P6-01-FR-26`…`28` | `P6A-T02`, `P6A-T05` |
| `P6-01-FR-22`…`25`, `P6-01-FR-30` | `P6A-T03`, `P6A-T05` |
