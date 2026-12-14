# Phase 6 — Dashboard & Audit Layer · Execution Plan

**Status:** Stage 8 ✅ Passed (2026-12-14) - `P6-01`/`P6-02` complete; all gates passed, PIR complete, ADR-035/ADR-036 consolidated. Phase 6 lifecycle `Signed Off` (owner approval 2026-12-14).
**Planning baseline:** 2026-12-11 (SDD packages approved; all Phase 6 decisions resolved — Batches 1–3).
**Phase Implementation Plan:** [`implementation_plan.md`](implementation_plan.md)

---

## 1. Purpose and Execution Discipline

This plan answers: *Given what has already been decided, exactly how do we implement and verify Phase 6 without losing control?*

It translates the approved decisions (`D6-01` through `D6-06`) and the two accepted feature SDDs into a sequential, gated implementation sequence. It does not introduce new decisions. If a stage reveals a material gap not covered by the approved decisions, execution stops and returns to the implementation plan through the change-management workflow.

**What this plan owns:** phase-level stage sequence, inter-stage gates, selective falsification, and phase sign-off.
**What feature SDDs own:** internal contracts, design details, task sequencing, and acceptance criteria under `001-e2e-audit-persistence/` and `002-risk-dashboard-api/`.

Authority hierarchy: `implementation_plan.md` decisions → this plan's stage gates → feature `spec.md` / `plan.md` / `tasks.md` for internal feature execution.

---

## 2. Execution Preconditions

Confirm before Stage 0 begins:

- [x] All Phase 6 decisions (`D6-01`…`D6-06`) have recorded approval/acknowledgement status in `implementation_plan.md`.
- [x] Phase 5 sign-off is on record (`stages_evidence.md` Gate 8, 2026-12-09).
- [x] Both SDD packages (`001-e2e-audit-persistence/`, `002-risk-dashboard-api/`) are `✅ APPROVED` with `spec.md`, `plan.md`, and `tasks.md` present.
- [x] `main` baseline `f2b24f6` confirmed: `531 passed, 5 skipped`; Ruff, Pyright, and module-size clean (HEAD `b384e57`, docs-only commits on top — no production code delta).
- [x] Required invariants (`INV-1`, `INV-2`, `INV-4`, `INV-6`, `INV-9`, `INV-10`) unchanged and verifiable from current source.
- [x] No production `GEMINI_API_KEY` or `GROQ_API_KEY` committed to any tracked file.
- [x] `D6-05a` live check authorization confirmed; spending cap (`≤ $0.05`) on record.---

## 3. Approved Feature Set & Stage Mapping

| Feature ID | Feature | SDD Location | Stage(s) | Dependencies | Status |
| --- | --- | --- | --- | --- | --- |
| `P6-01` | End-to-End Assessment Orchestrator & Immutable Audit Persistence | `001-e2e-audit-persistence/` | 1–4 | Phase 1–4 contracts (`Tier1ModelService`, `Tier2SimulationService`, `run_tier3`, `EvidenceBundle v2`) | In progress |
| `P6-02` | Assessment HTTP API, Risk Manager Dashboard & Escalation Surfacing | `002-risk-dashboard-api/` | 5-7 | `P6-01` orchestrator, `AuditStore`, `reconstruct_report` interfaces complete (Stage 4 gate) | In progress |

`P6-01` must fully pass Stage 4's gate before any `P6-02` work begins. Both features span more than one stage; each stage below maps to a coherent, independently verifiable deliverable within the feature.

---

## 4. Stage Index

| Stage | Name | Gate (one line) | Falsification |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification | Baseline suite passes; all required artifacts and approvals confirmed. | — | ✅ Passed 2026-12-11 |
| 1 | Dual-Block Contracts & Tier 2 `v2` Assembly Path | `v2` bundle preserves all required fields; existing `v1` Tier 2 tests pass unchanged. | Inject `v1`-only Tier 2 path; confirm `accounting_profile` is `None` on the assembled bundle (should be caught by validator). | ✅ Passed 2026-12-12 |
| 2 | `AuditRecord` Envelope & Report Reconstruction Contract | `reconstruct_report` rebuilds byte-identical `Tier3Report.markdown` from stored record alone; SHA-256 mismatch fails closed. | — | ✅ Passed 2026-12-12 |
| 3 | Append-Only SQLite `AuditStore` with Integrity Verification | Tampered `record_sha256` fails on read; `UPDATE`/`DELETE` aborted by DB triggers. | Tamper stored `audit_record_json`; confirm read raises integrity error. | ✅ Passed 2026-12-12 |
| 4 | End-to-End Orchestrator, Sample Profiles & CLI | End-to-end offline run persists a valid `AuditRecord`; CLI `assess`/`list`/`reconstruct` work without provider keys. | - | ✅ Passed 2026-12-13 |
| 5 | FastAPI App Factory, Dependency Group & Health | `create_app` builds with injected fakes; `Dockerfile` and `test_container.py` unchanged. | - | ✅ Passed 2026-12-13 |
| 6 | JSON API, HTML Views & Escalation Queue | `TestClient` suite green; escalation queue surfaces `escalate`/`incomplete`; INV-10 notice visible; no approval field emitted. | Inject XSS payload into `company_id`/`rationale`; confirm HTML rendering escapes it. |
| 7 | Execution Modes, Pacing Qualification & Governance Disclosures | Offline replay badge present; `live_gateway` fails to `incomplete` when keys absent; A-04/Gate 4 notices visible. | — |
| 8 | Phase Validation & ADR Consolidation | All stages passed; full suite green; PIR rows completed; phase exit criteria evidenced. | — |

---

## 5. Feature-Level SDD Integration

The Phase Execution Plan controls stage order and inter-stage gates. Within each stage, the applicable feature SDD (`spec.md`, `plan.md`, `tasks.md`) controls internal design, task sequencing, and acceptance criteria.

```
Phase Execution Plan   →  stage gates, sequencing, falsification
Feature SDD            →  contracts, edge cases, task-level done criteria
```

Neither replaces the other. A task completing its SDD-level "done when" criteria is necessary but not sufficient to pass a stage gate — the gate is the phase-level observable condition defined here.

Feature SDD locations:
- `P6-01`: `reports/docs/phases/phase_6/001-e2e-audit-persistence/`
- `P6-02`: `reports/docs/phases/phase_6/002-risk-dashboard-api/`

---

## 6. Implementation Stages

---

### Stage 0 — Pre-Implementation Verification & Dependency Check

**Goal:** Establish a confirmed, clean baseline before any Phase 6 code is written.

**Actions:**
1. Run `uv run pytest`, `uv run ruff check .`, `uv run pyright`, and `python scripts/check_module_size.py` from `main` and record exact output.
2. Verify `531 passed, 5 skipped` (or document any delta with cause).
3. Confirm `artifacts/promoted_model_bundle.joblib` is present and `Tier1ModelService` loads cleanly.
4. Confirm `Tier3Trace`, `EvidenceBundle v2`, and `run_tier3` contracts match Phase 4/5 closure records.
5. Confirm `src/dashboard/`, `src/assessment/` directories do not exist (no stale partial work).
6. Confirm `Dockerfile` and `tests/integration/test_container.py` match the Phase 5 closed state.
7. Confirm no `GEMINI_API_KEY` or `GROQ_API_KEY` appears in any tracked file.
8. Confirm all preconditions in §2 are checked and recorded.

**Inputs / Dependencies:** `main` at `f2b24f6`; Phase 5 `stages_evidence.md`; approved SDDs.

**ADR Implements:** None.

**Gate:** `pytest` passes (`531+` passed, `5` skipped), Ruff/Pyright/module-size clean; all §2 preconditions confirmed in writing; no Phase 6 production code exists.

**Gate status: ✅ Passed 2026-12-11** — full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 1 — Dual-Block Contracts & Tier 2 `v2` Assembly Path

**Goal:** `AssessmentRequest` accepts the dual-block profile (`94` raw features + `11` accounting keys + optional Tier 3 fields); a `v2`-preserving Tier 2 assembly path (`run_v2_simulation_pipeline`) assembles a valid `EvidenceBundle v2` without altering existing `run_simulation_pipeline` behavior; `Tier1Scorer` protocol supports both in-process and optional HTTP adapter.

**Implements tasks:** `P6A-T01`.

**Actions:**
1. Add `src/assessment/models.py` — `AssessmentRequest` with field-count validators for `raw_features` (exactly `94` canonical keys) and `accounting_profile` (exactly `11` accounting keys), plus optional Tier 3 fields and `provenance`/`synthetic_assumptions`.
2. Add `src/assessment/tier1_client.py` — `Tier1Scorer` protocol, `InProcessTier1Scorer` (wraps `Tier1ModelService` directly), `HttpTier1Scorer` (HTTP POST to `ACRAS_TIER1_URL`).
3. Add `run_v2_simulation_pipeline` to `src/tier2_simulation/service.py` alongside (not replacing) `run_simulation_pipeline`; it accepts `AssessmentRequest`, scores Tier 1 via the scorer, assembles and returns a validated `EvidenceBundle v2` preserving `accounting_profile`, `provenance`, `synthetic_assumptions`, and all Tier 3 fields.
4. Add unit tests in `tests/unit/test_assessment_pipeline.py` covering: valid dual-block request, missing feature key rejection, non-finite value rejection, `v2` field completeness, and `InProcessTier1Scorer`/`HttpTier1Scorer` parity.

**Inputs / Dependencies:** Stage 0 gate passed; `Tier1ModelService`, `Tier2SimulationService`, `EvidenceBundle v2` schema from Phases 1–4.

**ADR Implements:** `D6-01` (dual-block `AssessmentRequest` contract), `D6-01a` (`Tier1Scorer` protocol with in-process default).

**Falsification:** Before writing the full `run_v2_simulation_pipeline`, call `run_simulation_pipeline` with an `accounting_profile`-carrying request and confirm it drops `accounting_profile` on the assembled bundle (reproduces the known defect); then verify `run_v2_simulation_pipeline` does not.

**Gate:** All new tests pass; all pre-existing `src/tier2_simulation/` tests pass unchanged (zero regressions); Ruff/Pyright clean; `run_v2_simulation_pipeline` assembles a bundle where `accounting_profile is not None`.

**Gate status: ✅ Passed 2026-12-12** — `552 passed, 5 skipped`; full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 2 — `AuditRecord` Envelope & Report Reconstruction Contract

**Goal:** `AuditRecord` pairs `EvidenceBundle v2`, `Tier3Trace`, and `VersionManifest` into a frozen, schema-versioned envelope; `reconstruct_report(record)` rebuilds `Tier3Report` and byte-identical `markdown` from stored data alone and verifies `report_sha256`; `incomplete` records reconstruct to `report=None` without error.

**Implements tasks:** `P6A-T02`.

**Actions:**
1. Add `AuditRecord` and `VersionManifest` to `src/assessment/models.py` (`extra="forbid"`, `frozen=True`, `audit_schema_version="1.0"`), carrying `run_id`, `created_at` (UTC ISO), `execution_mode`, `bundle`, `trace`, `versions`, and `report_sha256`.
2. Add `src/assessment/reconstruct.py` — `reconstruct_report(record: AuditRecord) -> Tier3Report | None`: calls `build_report(record.bundle, ...)` from the stored structured fields, computes SHA-256 of resulting `markdown`, asserts it matches `record.report_sha256`, and returns `None` for `incomplete`.
3. `VersionManifest` captures: Tier 1 bundle metadata (including disclosed CV Brier `0.022884`), Tier 2 `SimulationConfig` snapshot, Tier 3 `PROMPT_VERSION`, prompt SHA-256 digest, `Tier3Config` calibration pin, threshold values, and primary/fallback provider+model pins.
4. Add unit tests: completed record reconstructs byte-identical `markdown`; `report_sha256` mismatch raises; `incomplete` returns `None`; no raw prompt/completion fields appear on `AuditRecord`; `VersionManifest` carries disclosed CV Brier.

**Inputs / Dependencies:** Stage 1 gate passed; `Tier3Trace`, `build_report` from Phase 4 `src/agents/orchestration/`; `EvidenceBundle v2`.

**ADR Implements:** `D6-02` (`AuditRecord` envelope and reconstruction contract).

**Gate:** Reconstruction tests pass with byte-identical `markdown`; SHA-256 mismatch fails closed; `incomplete` returns `None`; `Tier3Trace` schema unchanged (no new fields added to it); Ruff/Pyright clean.

**Gate status: ✅ Passed 2026-12-12** — `567 passed, 5 skipped`; full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 3 — Append-Only SQLite `AuditStore` with Integrity Verification

**Goal:** `AuditStore` persists `AuditRecord` envelopes to a WAL-mode SQLite database with an append-only `audit_runs` table, database-level `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, `record_sha256` verification on read, and indexed retrieval for the escalation queue.

**Implements tasks:** `P6A-T03`.

**Actions:**
1. Add `src/assessment/audit_store.py` — `AuditStore` class with `initialize()`, `save(record)`, `get(run_id)`, `list_runs(status_filter, limit, offset)`, and `verify_integrity(run_id)`. No `update()` or `delete()` methods.
2. Schema: `audit_runs` table (`run_id` TEXT PK, `correlation_id` TEXT, `company_id` TEXT, `created_at` TEXT, `status` TEXT, `human_review_required` INTEGER, `execution_mode` TEXT, `audit_record_json` TEXT, `record_sha256` TEXT); SQLite `BEFORE UPDATE` and `BEFORE DELETE` triggers that call `RAISE(ABORT, ...)`.
3. `save()` serializes the record to canonical JSON (sorted keys, no whitespace), computes SHA-256, inserts, and raises on duplicate `run_id`.
4. `get()` reads and verifies `record_sha256` before returning; raises `IntegrityError` on mismatch.
5. Configure SQLite path via `params.yaml` or env, defaulting to `artifacts/audit/acras_audit.db` (gitignored); all tests use `tmp_path`.
6. Add unit tests in `tests/unit/test_audit_store.py`: save + get round-trip; duplicate `run_id` rejected; `UPDATE` aborted by trigger; `DELETE` aborted by trigger; tampered JSON detected on read; `list_runs` filters and ordering.

**Inputs / Dependencies:** Stage 2 gate passed; `AuditRecord` from Stage 2.

**ADR Implements:** `D6-03` (SQLite WAL append-only audit storage and immutability policy).

**Falsification:** After inserting a record, directly mutate `audit_record_json` via raw `sqlite3` connection (bypassing `AuditStore`), then call `get(run_id)` and confirm it raises an integrity error. This validates that SHA-256 verification catches out-of-band tampering — the scenario that matters most for audit integrity.

**Gate:** All `AuditStore` tests pass with `tmp_path`; tamper falsification raises as expected; `UPDATE`/`DELETE` triggers abort; Ruff/Pyright clean; zero SQLite file created in the working tree during tests.

**Gate status: ✅ Passed 2026-12-12** — `590 passed, 2 skipped`; full evidence in [`stages_evidence.md`](stages_evidence.md). Stage 4 authorized on owner approval.

---

### Stage 4 — End-to-End Orchestrator, Sample Profiles & CLI

**Goal:** `run_assessment(request, scorer, store, gateway, config)` executes the full Tier 1→2 v2→3 pipeline, assembles and persists an `AuditRecord`, and returns the `run_id`. Self-contained `94`-feature sample profiles ship with the repo. A CLI (`assess`, `list`, `reconstruct`) runs end-to-end without provider keys or DVC data.

**Implements tasks:** `P6A-T04`, `P6A-T05`.

**Actions:**
1. Add `src/assessment/orchestrator.py` — `run_assessment(...)` calling `run_v2_simulation_pipeline`, `run_tier3`, assembling `AuditRecord`, persisting via `AuditStore`, and returning `run_id`. Wraps live calls through the gateway (INV-6) or accepts a scripted/mock gateway for offline replay.
2. Add `src/assessment/sample_profiles.json` — at least two self-contained SME sample profiles, each with valid `94` canonical features, `11` accounting keys, `4` Tier 3 fields, `provenance`, and `synthetic_assumptions`. Profiles are benchmark-aligned and do not use real borrower data.
3. Add `src/assessment/cli.py` — `assess <preset_id|json_path>`, `list [--status <filter>]`, `reconstruct <run_id>` subcommands using `AuditStore` at the configured path.
4. Complete `P6A-T05`: run full `pytest` (new + existing), Ruff, Pyright, and module-size checks. Confirm `0` new skips and `≥ 70%` coverage on new modules.

**Inputs / Dependencies:** Stages 1–3 gates passed; sample profiles must not require DVC remote or live provider keys for offline mode.

**ADR Implements:** None (implements approved `D6-01` / `D6-05` behavior; no new decisions).

**Gate:** Offline `run_assessment` with a sample profile produces a valid `AuditRecord` persisted to `tmp_path` SQLite; `reconstruct_report` returns byte-identical `markdown`; CLI `assess`/`list`/`reconstruct` exit `0` without provider keys; full `pytest` green (`0` new skips); Ruff/Pyright/module-size clean. `P6-01` is considered complete at this gate.

**Gate status: ✅ Passed 2026-12-13** — `599 passed, 5 skipped` (3 Docker-dependent container tests skipped because the daemon was not running, 1 opt-in live-provider smoke test, 1 pre-existing doc-label test; no new skips); new modules covered at `97%` (orchestrator), `93%` (profiles), `93%` (CLI), `88%` (Tier 1 client with Stage 1 tests). Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 5 — FastAPI App Factory, Dependency Group & Health

**Goal:** The dashboard FastAPI application factory (`create_app`) builds and injects dependencies cleanly; `jinja2` is added in a `dashboard` dependency group excluded from `--no-default-groups`; `GET /health` reports store and scorer readiness plus governance metadata; `Dockerfile` and `tests/integration/test_container.py` are unchanged.

**Implements tasks:** `P6B-T01`.

**Actions:**
1. Create `src/dashboard/` package — `app.py` (`create_app` factory), `dependencies.py` (injectable `AuditStore`, `Tier1Scorer`, optional gateway), `schemas.py` (API request/response types), `governance.py` (shared A-04 / Gate 4 / INV-10 disclosure context), and a `templates/` directory.
2. Add `jinja2` (and `python-multipart` if HTML form posts are used) to `[dependency-groups.dashboard]` in `pyproject.toml`. Confirm `Dockerfile` `--no-default-groups` build still excludes them.
3. `GET /health` returns store connectivity, scorer readiness, governance metadata (Tier 3 `calibration`, Gate 4 status, A-04 CV Brier `0.022884`, Phase 6 `run` count), and no secrets.
4. Add `P6B-T01` tests: `create_app` with injected fakes builds without error; `/health` returns expected fields; `jinja2` is absent from container image (run `tests/integration/test_container.py`).

**Inputs / Dependencies:** Stage 4 gate passed (`P6-01` complete); `P6-01` interfaces (`AuditStore`, `Tier1Scorer`, `reconstruct_report`) stable.

**ADR Implements:** `D6-04` (unified FastAPI + Jinja2 HTML UI framework and packaging boundary).

**Gate:** `create_app` builds with injected fakes; `GET /health` test passes; `Dockerfile` build succeeds and `test_container.py` asserts `jinja2` absent; Ruff/Pyright clean.

**Gate status: ✅ Passed 2026-12-13 (one environmental gap)** - `606 passed, 5 skipped` (same 5 pre-existing/environmental skips; 0 new); 7 Stage 5 tests pass; lean `--no-default-groups` resolution installed 36 packages and `import jinja2` raised `ModuleNotFoundError`; `Dockerfile` and `tests/integration/test_container.py` remain byte-unchanged. The Docker image was **not** rebuilt because the daemon was unavailable; container-level `jinja2` absence is evidenced by the frozen lean sync rather than a live image run. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 6 — JSON API, HTML Views & Escalation Queue

**Goal:** All assessment and audit API endpoints respond correctly (`201`/`422`/`404`/`503`/integrity); HTML views render profile submission, report details (with all required fields), and the escalation queue; XSS payloads in untrusted string fields render escaped; no approval field appears anywhere; INV-10 notice is visible.

**Implements tasks:** `P6B-T02`, `P6B-T03`, `P6B-T05`.

**Actions:**
1. Add `src/dashboard/api.py` — JSON REST endpoints: `POST /api/v1/assessments`, `GET /api/v1/presets`, `GET /api/v1/runs`, `GET /api/v1/runs/{run_id}`, `GET /api/v1/runs/{run_id}/trace`, `GET /api/v1/runs/{run_id}/reconstruct`. Map `incomplete` → `report: null`; map integrity/hash mismatch → `422` (owner decision 2026-12-13; supersedes this line's earlier `409`); map store errors → `503`; map unknown runs → `404`; submission without a configured runner → `503`.
2. Add `src/dashboard/views.py` and `templates/` — home/submission form, report detail (PD, P10/P50/P90 bands, ratios, persona verdicts + `limitations`, divergence, confidence, escalation reasons, INV-10 notice, A-04/Gate 4 disclosures), escalation queue (filter `escalate`/`incomplete`), trace inspector, and error pages.
3. Add security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Content-Security-Policy`); confirm Jinja2 auto-escaping is on for all templates; no `|safe` on untrusted fields.
4. Complete `P6B-T05` (input validation, logging hygiene) and `P6B-T06` API/view/security tests.

**Inputs / Dependencies:** Stage 5 gate passed; `AuditStore.list_runs` with status filter from Stage 3.

**ADR Implements:** `D6-03a` (read-only escalation surfacing, Option 1 — zero post-run mutation endpoints).

**Falsification:** In a test, inject `<script>alert(1)</script>` into `company_id` and `<img src=x onerror=alert(1)>` into a scripted `Tier3Trace.persona_results[*].rationale`; render the report HTML via `TestClient`; assert neither payload executes (angle brackets escaped in rendered HTML). This directly validates the XSS boundary that D6-06 requires and that LLM-generated `rationale` text makes real.

**Gate:** `TestClient` API and HTML tests pass offline; XSS falsification payloads render escaped (confirmed by asserting `&lt;script&gt;` in response body); no approval field in any response; INV-10 notice present in report view; `list_runs` escalation filter returns correct subset; Ruff/Pyright/module-size clean.

**Gate status: ✅ Passed 2026-12-13** — `632 passed, 5 skipped` (0 new skips); dashboard coverage 95.9%; API/view/security tests pass offline; XSS falsification payloads render escaped; incomplete never synthesizes verdicts; escalation queue filters correctly; INV-10, A-04, and Gate 4 disclosures visible; no approval field; only submission mutates. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 7 — Execution Modes, Pacing Qualification & Governance Disclosures

**Goal:** `live_gateway` and `offline_replay` modes are explicitly isolated and badged; offline replay rejects unrecognized profiles and routes through real convergence/report/audit paths; `live_gateway` fails to `incomplete` when provider keys are absent; A-04 CV Brier, Gate 4 not-passed, and INV-10 notices are visible in every response and UI view; `D6-05a` pacing evidence is recorded.

**Implements tasks:** `P6B-T04`, `P6B-T07`.

**Actions:**
1. Add `src/dashboard/replay.py` — scripted verdict fixtures (`src/dashboard/data/replay_verdicts.json`) keyed by preset `profile_id`; `OfflineReplayGateway` replays recorded persona verdicts through the real `run_tier3` convergence, report, and audit persistence path; rejects profiles not in the fixture index.
2. Wire `execution_mode` to `run_assessment` and `AuditRecord`: `live_gateway` routes through `GatewayService` (INV-6); `offline_replay` uses `OfflineReplayGateway` and stamps `execution_mode="offline_replay"` on the record.

3. Display an `OFFLINE REPLAY — NOT LIVE LLM INFERENCE` banner on every rendered page and in every API response when `execution_mode="offline_replay"`.
4. Governance notices in every rendered report and API response: Tier 1 CV Brier `0.022884` (A-04), Tier 3 `provisional-phase5` / `Gate 4 not passed`, INV-10 decision-support notice.
5. Execute `D6-05a` bounded live check if `GEMINI_API_KEY` and `GROQ_API_KEY` are available: at most 2 single-case live assessments (`≤ 6` calls each, `≤ $0.05` aggregate); record latency, fallback, completion, and cost in `implementation_plan.md` §6 (`D6-05a`) and set `call_delay_s` default on evidence (or confirm `0.0` if keys unavailable).
6. Add `P6B-T04` replay and mode isolation tests; add `P6B-T07` evidence record. Complete `P6B-T06` replay/disclosure tests.

**Inputs / Dependencies:** Stage 6 gate passed; `run_assessment` and `GatewayService` wired from Stages 4–5.

**ADR Implements:** `D6-05` (explicit dual execution mode and governance disclosures), `D6-05a` (pacing evidence recorded, default set or confirmed).

**Gate:** Offline replay badge present in all rendered views and API responses when `execution_mode="offline_replay"`; `live_gateway` without keys returns `incomplete` with `CONFIG_OR_AUTH_ERROR` reason; A-04/Gate 4/INV-10 notices appear in `TestClient` response assertions; `D6-05a` evidence row populated in `implementation_plan.md`; full `pytest` green; Ruff/Pyright/module-size clean.

**Gate status:** ✅ **Passed 2026-12-14.** Evidence in [`stages_evidence.md`](stages_evidence.md) §Stage 7. `D6-05a` recorded as Option 1 (`call_delay_s=0.0` retained) because provider keys were unavailable; the unmeasured live-pacing limitation is explicit.

---

### Stage 8 — Phase Validation, ADR Consolidation & Sign-Off

**Goal:** Close the loop — decided → built → verified → recorded — before Phase 7 is allowed to begin.

**Actions:**
1. Run full validation suite: `uv run pytest`, `uv run ruff check .`, `uv run pyright`, `python scripts/check_module_size.py`. Record exact counts, coverage percentage, and any skips.
2. Run `tests/integration/test_container.py` and confirm the lean Tier 1 Docker image still passes (zero `jinja2`/dashboard/Tier 3 deps).
3. Complete every row in `implementation_plan.md` §8 (Post-Implementation Review) with actual observed evidence; mark `Verified` only where integration/reconstruction evidence exists.
4. Evaluate ADR threshold for `D6-02` (`AuditRecord`), `D6-03` (SQLite), and `D6-04` (FastAPI+Jinja2) against the three gates (hard to reverse, surprising without context, real trade-off). Consolidate qualifying decisions as new ADRs into `reports/docs/architecture/system_design.md` §3.
5. Update `system_design.md` §2 Phase 6 status row with actual deliverables.
6. Resolve or formally accept any open PIR findings.
7. Document Phase 7 entry conditions.
8. Obtain owner sign-off.

**Inputs / Dependencies:** All Stages 0–7 gates passed.

**ADR Implements:** Any Phase 6 decisions meeting the three-gate ADR threshold (assessed here — not before).

**Gate:** All Phase 6 exit criteria evidenced (`implementation_plan.md` §1): (1) end-to-end structured profile → report + escalation state; (2) completed report reconstructs byte-identically from stored `AuditRecord` without re-running any tier; (3) `escalate`/`incomplete` never silently resolve or auto-approve; (4) full suite green (`≥ 70%` coverage), static checks clean, Tier 1 container test passes. PIR complete. Owner sign-off recorded.

**Stage 8 validation results (observed 2026-12-14):**

| Check | Result |
| --- | --- |
| `uv run pytest --cov=src` | **656 passed, 2 skipped, 90.24%** coverage (153.50 s); skips = opt-in live smoke + pre-existing doc-label |
| `uv run pytest tests/integration/test_container.py` | **3 passed** (Docker daemon available) |
| Lean image probes | `import jinja2` and `import dashboard` → `ModuleNotFoundError` inside `acras-tier1:stage7` |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings |
| `python scripts/check_module_size.py` | PASS |
| `git diff -- Dockerfile tests/integration/test_container.py` | Empty |

**ADR three-gate assessment:**

| Decision | Hard to reverse | Surprising without context | Real trade-off | Outcome |
| --- | --- | --- | --- | --- |
| `D6-02` `AuditRecord` envelope | Yes — persisted audit contract needs migration | Yes — reconstructs by re-running `build_report` and verifying SHA-256 instead of storing prose | Yes — mutate `Tier3Trace` or store markdown only were considered | **Qualifies → ADR-035** |
| `D6-03` SQLite store | Yes — migrating stored audit history is costly | Yes — stdlib `sqlite3` with abort triggers instead of an ORM/DB service | Yes — PostgreSQL and JSONL were materially viable | **Qualifies → ADR-036** |
| `D6-04` FastAPI + Jinja2 | No — presentation-only layer, cheaply swappable | Partly | Yes — Streamlit was viable | **Does not qualify**; recorded in the decision log and §4 note resolved |

**PIR:** all rows in `implementation_plan.md` §8 completed with observed evidence; `D6-05a` live-pacing limitation accepted by the owner (Low severity).

**Phase 7 entry conditions:**

1. All Phase 6 gates passed and Phase 6 closed with owner sign-off (this Stage).
2. Phase 6 residuals carried forward explicitly: `D6-05a` live-pacing qualification (requires provider keys), dashboard/application containerization if desired, and Gate 4 still `not passed`.
3. Architecture target unchanged (`blueprint.md`); implementation state and ADR ledger (`system_design.md` §2/§3) current.
4. Test/static baseline at close: 656 passed, 2 skipped, 90.24% coverage; Ruff/Pyright/module-size clean.
5. Phase 7 starts only after separate owner authorization; end-to-end acceptance validation must re-verify against the Charter Definition of Done rather than relying on this phase's evidence.

**Gate status:** ✅ **Passed 2026-12-14 — owner signed off Phase 6.** All Phase 6 exit criteria are evidenced; full suite green; container boundary verified; PIR complete; ADR-035/ADR-036 consolidated. Lifecycle state is `Signed Off`.

---

## 7. Global Execution Controls & Change Handling

1. **Stop-the-Line:** Any unexpected test failure, regression, schema mismatch, or invariant violation stops execution immediately. Preserve evidence, diagnose root cause, fix, verify, then resume. Never continue past a broken gate.

2. **80% Rule:** If confidence in a mathematical formulation, schema contract, or library behavior is below 80%, stop and ask. Do not guess silently.

3. **Change Management:** If implementation surfaces a required change to an approved decision, invariant, `EvidenceBundle v2` schema, or phase scope:
   ```
   Original decision:
   New evidence:
   Proposed change:
   Impact on downstream stages:
   Recommendation:
   Owner decision:
   ```
   Halt the affected stage, record the proposal, update `implementation_plan.md`, obtain approval, then resume.

4. **Secret Hygiene:** Zero committed secrets at all times. `GEMINI_API_KEY`, `GROQ_API_KEY`, and all credentials live in environment only. `D6-05a` live check results contain only sanitized metadata (latency, fallback flag, completion status, cost).

5. **Scope Discipline:** No unrelated refactors, speculative features, or unrequested changes. Every line in the diff must map to an approved stage action.

6. **Stage Authorization:** No stage begins until its predecessor's gate is verified and recorded. Gates are observable conditions, not estimates or intentions.

---

## 8. Acceptance Evidence Checklist

To be completed at Stage 8 with actual evidence; not marked complete until observable proof exists.

| # | Acceptance Criterion | Evidence Required | Status |
| --- | --- | --- | --- |
| AC-1 | Structured dual-block profile (`94` features + `11` accounting keys) accepted by API and dashboard; partial/non-finite inputs rejected before scoring. | Passing `P6A-T01` and `P6B-T02` test assertions; validation error on bad input confirmed in `TestClient`. | ✅ Verified at Stage 8 — `test_assessment_pipeline.py` accepts 94+11 and rejects partial/non-finite/single-block; API validation exercised in `TestClient` |
| AC-2 | `run_v2_simulation_pipeline` produces `EvidenceBundle v2` with non-null `accounting_profile`, `provenance`, `synthetic_assumptions`, and all Tier 3 fields; existing `v1` Tier 2 tests pass unchanged. | Full `pytest` output showing pre-existing Tier 2 tests green and new v2 field assertions passing. | ✅ Verified at Stage 8 — `test_v2_pipeline_preserves_all_fields`/`..._none_tier3_fields` plus unchanged `v1` tests in the full suite |
| AC-3 | Completed `Tier3Report` + byte-identical `markdown` reconstruct from stored `AuditRecord` alone without re-running Tier 1, Tier 2, or Tier 3; `report_sha256` mismatch raises. | `P6A-T02` reconstruction test output; tamper falsification trace from Stage 3. | ✅ Verified at Stage 8 — `test_success_persists_and_reconstructs_byte_identical`; digest tamper fails closed |
| AC-4 | `AuditStore` rejects `UPDATE`/`DELETE`; tampered `record_sha256` raises `IntegrityError` on read; `incomplete` persists with `report_sha256=None`. | Falsification test output from Stage 3; `P6A-T03` trigger test assertions. | ✅ Verified at Stage 8 — trigger-abort, tampered JSON/digest/malformed/column-mismatch, and incomplete round-trip store tests all pass |
| AC-5 | CLI `assess`/`list`/`reconstruct` run end-to-end offline with sample profiles and no provider keys; sample profiles cover at least `success` and `escalate` cases. | Stage 4 gate record; CLI exit codes and output captured. | ✅ Evidenced at Stage 4 (tests inject a scripted completer; CLI operates without provider keys) |
| AC-6 | `Dockerfile` and `tests/integration/test_container.py` pass unchanged; `jinja2` absent from lean Tier 1 image. | `test_container.py` output at Stage 5 and Stage 8. | ✅ Verified at Stage 8 — `test_container.py` **3 passed**; `import jinja2` and `import dashboard` both raise `ModuleNotFoundError` inside `acras-tier1:stage7`; `git diff` on both files empty |
| AC-7 | JSON API returns correct status codes; escalation queue surfaces `escalate`/`incomplete`; INV-10 notice present; no approval field in any response. | `P6B-T02` and `P6B-T06` test assertions. | ✅ Evidenced at Stage 6; Stage 7 added mode dispatch and badges |
| AC-8 | XSS payloads in `company_id`, `covenant_flags`, `rationale`, `limitations` render HTML-escaped; no raw prompt/completion persisted anywhere. | Stage 6 falsification test output; `P6B-T05` assertions. | ✅ Evidenced at Stage 6 for `company_id`, `rationale`, `limitations`; `covenant_flags` is not rendered, templates use auto-escaping and contain no `|safe` |
| AC-9 | Offline replay badge present when `execution_mode="offline_replay"`; `live_gateway` without keys returns `incomplete`; replay rejects unrecognized profiles. | `P6B-T04` test assertions; Stage 7 gate record. | ✅ Evidenced at Stage 7 (`tests/unit/test_dashboard_replay.py`) |
| AC-10 | A-04 CV Brier `0.022884`, Gate 4 `not passed`, and INV-10 notices visible in rendered report and API response. | `P6B-T06` and `P6B-T07` test response body assertions. | ✅ Evidenced at Stage 6 (report/API) and completed at Stage 7 for every run-bearing view and response |
| AC-11 | Full `pytest` green (`≥ 70%` coverage on new modules), Ruff/Pyright/module-size clean, `0` new skips. | Stage 8 validation output. | ✅ Verified at Stage 8 — 656 passed, 2 skipped, **90.24%** coverage; Ruff all checks passed; Pyright 0 errors; module-size PASS; no new skips |
| AC-12 | `D6-05a` pacing evidence recorded in `implementation_plan.md` §6; `call_delay_s` default set or confirmed on evidence. | `D6-05a` evidence row in `implementation_plan.md`. | ✅ Resolved at Stage 7 — `0.0` retained; live check not run (keys unavailable), limitation recorded |

---

## 9. Summary Table & Stage Record

| Stage | Name | Primary Deliverable | ADRs Implemented | Gate | Status |
| --- | --- | --- | --- | --- | --- |
| 0 | Pre-Implementation Verification | Confirmed clean baseline; all preconditions checked | — | Baseline suite passes; no Phase 6 code exists | ✅ Passed 2026-12-11 |
| 1 | Dual-Block Contracts & Tier 2 `v2` Assembly Path | `AssessmentRequest`, `Tier1Scorer`, `run_v2_simulation_pipeline` | `D6-01`, `D6-01a` | `v2` fields preserved; `v1` tests unchanged | ✅ Passed 2026-12-12 |
| 2 | `AuditRecord` Envelope & Reconstruction Contract | `AuditRecord`, `VersionManifest`, `reconstruct_report` | `D6-02` | Byte-identical reconstruction; SHA-256 fails closed | ✅ Passed 2026-12-12 |
| 3 | Append-Only SQLite `AuditStore` | `AuditStore`, `audit_runs` table, DB triggers, SHA-256 verification | `D6-03` | Tamper falsification raises; triggers abort mutations | ✅ Passed 2026-12-12 |
| 4 | End-to-End Orchestrator, Sample Profiles & CLI | `run_assessment`, sample profiles, `assess`/`list`/`reconstruct` CLI | - | Offline end-to-end green; `P6-01` complete | ✅ Passed 2026-12-13 |
| 5 | FastAPI App Factory, Dependency Group & Health | `create_app`, `dashboard` dep group, `GET /health`, governance context | `D6-04` | App builds with fakes; container test unchanged | ✅ Passed 2026-12-13 |
| 6 | JSON API, HTML Views & Escalation Queue | API endpoints, HTML views, security headers, XSS controls | `D6-03a` | XSS falsification escaped; INV-10 visible; no approval field | ✅ Passed 2026-12-13 |
| 7 | Execution Modes, Pacing & Governance Disclosures | Offline replay, `live_gateway`, mode badges, A-04/Gate 4 notices, `D6-05a` evidence | `D6-05`, `D6-05a` | Offline badge present; `live` without keys → `incomplete`; disclosures visible | ✅ Passed 2026-12-14 |
| 8 | Phase Validation & ADR Consolidation | PIR complete, ADRs consolidated, Phase 7 entry conditions, owner sign-off | ADR-035, ADR-036 | Phase exit criteria evidenced; full suite green; sign-off recorded | ✅ Passed 2026-12-14 (signed off) |

---

## References

- [Phase 6 Implementation Plan](implementation_plan.md)
- [Phase 6 Stage Evidence](stages_evidence.md)
- [P6-01 Feature SDD](001-e2e-audit-persistence/)
- [P6-02 Feature SDD](002-risk-dashboard-api/)
- [Standing Invariants](../../../../invariants.md)
- [System Design & ADR Ledger](../../architecture/system_design.md)
- [Architecture Blueprint](../../architecture/blueprint.md)
- [Phase 5 Stage Evidence](../phase_5/stages_evidence.md)
- [Tier 1 Calibration Disclosure](../../evaluations/tier1_calibration_disclosure.md)
