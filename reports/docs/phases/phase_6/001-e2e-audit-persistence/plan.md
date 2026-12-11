# Technical Plan — 001 End-to-End Assessment & Audit Persistence

**Status:** ✅ APPROVED — owner approved 2026-12-11 with the specification; implementation remains gated by the Phase 6 `execution_plan.md` and stage authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer (`P6-01`)
**Inputs:** [`spec.md`](spec.md); [`../implementation_plan.md`](../implementation_plan.md) (`D6-01`, `D6-01a`, `D6-02`, `D6-03`, `D6-06`); `invariants.md`; `params.yaml`.

---

## 1. Objective and Scope

Implement the headless backend for Phase 6: validate a dual-block structured company profile, execute `Tier 1 → Tier 2 v2 → Tier 3`, persist an immutable `AuditRecord` in append-only SQLite, and deterministically reconstruct completed `Tier3Report`s from stored records alone.

No dashboard/HTML routes, `live_gateway` UI banners, Tier 1/2/3 model or threshold changes, or post-run human disposition writes belong here.

---

## 2. Design

### 2.1 Module Layout

| Artifact | Purpose |
| --- | --- |
| `src/tier2_simulation/service.py` | Add `run_v2_simulation_pipeline` (preserving `accounting_profile`, `provenance`, `synthetic_assumptions`, and Tier 3 fields into `EvidenceBundle` `v2`); leave `run_simulation_pipeline` (`v1`) unchanged. |
| `src/assessment/models.py` | `AssessmentRequest`, `ExecutionMode`, `VersionManifest`, `AuditRecord` (`extra="forbid"`, `frozen=True`), and `AssessmentResult`. |
| `src/assessment/tier1_client.py` | `Tier1Scorer` protocol, `InProcessTier1Scorer` (wraps `Tier1ModelService`), and `HttpTier1Scorer` (`httpx`, optional `ACRAS_TIER1_URL`). |
| `src/assessment/orchestrator.py` | `run_assessment(...)` validating input, running Tier 1 → Tier 2 `v2` → `run_tier3`, building `AuditRecord`, and persisting to `AuditStore`. |
| `src/assessment/audit_store.py` | Append-only `sqlite3` (WAL) store with `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, canonical-JSON SHA-256 integrity, and indexed queries. |
| `src/assessment/reconstruct.py` | `reconstruct_report(record)` calling `build_report(...)` from `record.bundle` + `record.trace` alone and verifying `report_sha256`. |
| `src/assessment/sample_profiles.json` | Checked-in, self-contained SME sample profiles (`94` canonical features + `11` accounting keys + Tier 3 fields + explicit provenance). |
| `src/assessment/cli.py` | Minimal CLI (`assess`, `list`, `reconstruct`) independent of any web UI. |

### 2.2 Key Contracts & Invariants

- **Dual-block input (`P6-01-FR-01`…`04`):** `AssessmentRequest` validates `raw_features` against `CANONICAL_FEATURES` (`94` keys, finite) and `accounting_profile` against `ACCOUNTING_PROFILE_KEYS` (`11` keys, finite) before any scoring. No `94 ↔ 11` derivation exists.
- **Tier 1 boundary (`P6-01-FR-05`…`07`):** `InProcessTier1Scorer` is default; `HttpTier1Scorer` calls `POST /predict` on `ACRAS_TIER1_URL`. `src/tier1_ml/` and `Dockerfile` remain untouched.
- **Audit envelope (`P6-01-FR-17`…`21`):** `AuditRecord` (`audit_schema_version="1.0"`) wraps `run_id`, `created_at` (UTC ISO-8601), `execution_mode`, `EvidenceBundle` (`v2`), unmodified `Tier3Trace`, `VersionManifest` (including A-04 conservative CV Brier `0.022884` + caveat and Gate 4 `provisional-phase5` status), and `report_sha256` (`None` when `incomplete`). No raw prompts, completions, or credentials are stored.
- **Append-only SQLite (`P6-01-FR-22`…`25`):** `audit_runs` table stores `run_id` (PK), `correlation_id`, `company_id`, `created_at`, `status`, `human_review_required`, `execution_mode`, `audit_record_json`, `record_sha256`. Triggers block `UPDATE`/`DELETE`; duplicate `run_id` fails closed; reads verify `record_sha256`.
- **Reconstruction (`P6-01-FR-26`…`29`):** `reconstruct_report(record)` returns `None` for `incomplete` and otherwise invokes `build_report` from `record.bundle` and `record.trace`, asserting `sha256(markdown) == record.report_sha256`.

---

## 3. Data and Control Flow

1. Caller submits `AssessmentRequest` (or loads a checked-in sample profile).
2. `AssessmentRequest` validates `94` Tier 1 keys, `11` accounting keys, finiteness, and `v2` provenance rules; invalid input raises a typed error before Tier 1 (no `AuditRecord` written, per Q-1).
3. `Tier1Scorer.score(company_id, raw_features)` returns `(pd, credit_rating, tier1_meta)`.
4. `run_v2_simulation_pipeline(...)` computes `pd_band` + `financial_ratios` from `accounting_profile` and returns `EvidenceBundle(schema_version="v2", ...)`.
5. `run_tier3(bundle, gateway, ...)` returns `Tier3Outcome(status, reasons, report, trace, human_review_required)`.
6. `AuditRecord` is assembled with `VersionManifest` and `report_sha256` (if `report is not None`), persisted to `AuditStore`, and returned.
7. Later, `AuditStore.get(run_id)` verifies `record_sha256`, and `reconstruct_report(record)` reproduces `Tier3Report` and verifies `report_sha256` with zero tier/provider calls.

---

## 4. Testing Strategy

- **Unit & Integration (`tests/unit/test_assessment_pipeline.py`, `tests/unit/test_audit_store.py`):**
  - Dual-block validation (reject 1-key `raw_features`, missing `accounting_profile`, `NaN`/`Inf`, missing `synthetic_assumptions`).
  - End-to-end `Tier 1 → Tier 2 v2 → Tier 3` with fake/scripted gateway covering `success`, `escalate`, and `incomplete`; existing `v1` Tier 2 tests unchanged.
  - `InProcessTier1Scorer` vs. `HttpTier1Scorer` parity using FastAPI `TestClient(create_app())`.
  - Append-only SQLite: duplicate `run_id` rejected, SQLite triggers block `UPDATE`/`DELETE`, tampered `audit_record_json` or `report_sha256` fails closed.
  - Reconstruction: `success`/`escalate` reconstructs byte-identical `Tier3Report.markdown` from stored `AuditRecord` alone; `incomplete` reconstructs to `None`.
  - Sample profiles: all checked-in profiles pass end-to-end offline with no DVC data or provider keys.
  - CLI smoke: `assess`, `list`, and `reconstruct` execute against `tmp_path` DB.

---

## 5. Security, Observability, and Recovery

- Parameterized SQLite queries only; no `UPDATE`/`DELETE` API.
- No secrets, API keys, or raw LLM prompts/completions in `AuditRecord` or logs.
- Default runtime DB path (`artifacts/audit/acras_audit.db`) is untracked/gitignored; tests use `tmp_path`.
- Recovery: failed pre-Tier 3 runs write no record; `AuditStore` write failures propagate without claiming auditability.

---

## 6. Traceability

| Requirement | Plan Section | Primary Evidence |
| --- | --- | --- |
| `P6-01-FR-01`…`04` | §2.1, §2.2 | Dual-block validation & rejection tests |
| `P6-01-FR-05`…`07` | §2.1, §2.2, §4 | In-process vs. HTTP `TestClient` parity test |
| `P6-01-FR-08`…`14` | §2.2, §3, §4 | End-to-end `v2` + `v1` regression tests |
| `P6-01-FR-15`…`16` | §2.1, §4 | Clean-checkout sample profile tests |
| `P6-01-FR-17`…`25` | §2.2, §4, §5 | `AuditRecord` + SQLite immutability/tamper tests |
| `P6-01-FR-26`…`30` | §2.2, §3, §4 | Byte-identical reconstruction + CLI tests |
