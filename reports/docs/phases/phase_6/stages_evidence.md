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

---

## Stage 4 - End-to-End Orchestrator, Sample Profiles & CLI

**Date:** 2026-12-13
**Baseline:** Stage 3 at `f76f4cc`; changes below are uncommitted pending authorization.

### Delivered

| Artifact | Change |
| --- | --- |
| `src/assessment/orchestrator.py` | New `run_assessment(request, scorer, store, gateway, config)` - Tier 1 -> Tier 2 v2 -> `run_tier3`, builds `VersionManifest` and `AuditRecord`, appends via `AuditStore`, returns the `run_id`. Optional fixed `run_id`, `correlation_id`, and UTC `created_at` for deterministic tests/replays. |
| `src/assessment/profiles.py` | `SampleProfile`, `load_sample_profiles()`, and `build_request()`; every preset is validated against `AssessmentRequest` at load time. |
| `src/assessment/sample_profiles.json` | Two checked-in, self-contained synthetic profiles: `sme-manufacturing-stable` (no covenant observations) and `sme-retail-stressed` (covenant breach, negative growth, concentration). Each carries 94 canonical features, 11 accounting keys, all four Tier 3 fields, provenance, and synthetic-assumption text. |
| `src/assessment/cli.py` | `assess <preset_id|json_path>`, `list [--status]`, `reconstruct <run_id>`; `--db`/`--params` overrides; injectable scorer/gateway/params for hermetic tests. No dashboard import, no provider key requirement. |
| `src/assessment/tier1_client.py` | `Tier1Meta` is now a typed mapping carrying the bundle's `brier_score`/`roc_auc`; HTTP adapter reads them once from `/health` and fails closed if unavailable. |
| `src/tier2_simulation/service.py` | Additive `run_v2_simulation_pipeline_with_meta()` returning `(bundle, tier1_meta)`; `run_v2_simulation_pipeline()` behavior is unchanged. |
| `tests/unit/test_assessment_orchestrator.py` | 12 new tests: success/escalate/incomplete persistence, byte-identical reconstruction, manifest pins, duplicate-run rejection, non-UTC rejection, sample-profile contract and outcome coverage, CLI assess/list/reconstruct, JSON profile input, and unknown-preset failure. |
| `tests/unit/test_assessment_pipeline.py` | Test double annotated with the extended `Tier1Meta`; no behavioral test change. |

### Contract notes

- `run_assessment` invokes the existing `run_tier3`; it does not re-implement divergence, escalation, confidence, or report rendering.
- Pre-Tier 3 failures propagate before any record is written; an `AuditRecord` exists only for a Tier 3 outcome (spec Q-1 interpretation).
- `report_sha256` is `compute_report_sha256(outcome.report.markdown)` for `success`/`escalate` and `None` for `incomplete`.
- `execution_mode` is taken from the validated request, never inferred by the orchestrator or CLI.
- The store must be initialized by the caller; `run_assessment` performs exactly one append. The CLI initializes the store before use.
- Sample profiles contain no real borrower records: feature vectors are synthetic, benchmark-aligned values derived from dataset medians and deliberate stress factors; all Tier 3-field assumptions are stated in `synthetic_assumptions`.
- `assess` defaults to `live_gateway` and routes through `GatewayService` (INV-6). With no provider keys, live calls fail closed to an `incomplete` record rather than fabricating a report. The Stage 7 offline-replay fixture module is not part of this stage.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest tests/unit/test_assessment_orchestrator.py -q` | **12 passed** |
| `uv run pytest -q` | **599 passed, 5 skipped**, 113 warnings (111.94 s) |
| Skip breakdown | 3 `test_container.py` Docker-daemon skips (daemon not running), 1 opt-in live-provider smoke test, 1 pre-existing doc-label test; **0 new skips from Stage 4** |
| Coverage (new paths) | `orchestrator.py` 97%, `profiles.py` 93%, `cli.py` 93%, `tier1_client.py` 88% (with Stage 1 tests), `tier2_simulation/service.py` 85% |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS - all files under 1,000 lines |
| `v1` Tier 2 behavior | Existing `test_simulation.py` and Stage 1 tests pass unchanged |
| Working-tree SQLite artifact | None - all tests use `tmp_path` |

### Falsification

- Reusing a `run_id` raises `DuplicateRunError` and leaves the original record readable.
- A non-UTC `created_at` is rejected before Tier 1 scoring; no record and no scorer call.
- A gateway `CONFIG_OR_AUTH_ERROR` across all personas yields `incomplete`, `human_review_required=True`, `report_sha256=None`, and reconstruction returns `None`.
- Divergent scripted verdicts yield `escalate` with `DIVERGENCE_THRESHOLD` and a report digest that reconstruction verifies.
- The success record's reconstructed Markdown hashes to the stored `report_sha256`; no outcome object exposes an approval field.
- The CLI returns exit code `1` for an unknown preset and `0` for assess/list/reconstruct paths.

### Not yet verified (by design)

- Live single-case execution requires provider keys and the promoted Tier 1 bundle; it was not exercised in Stage 4 (and D6-05a pacing remains unresolved).
- The CLI test harness injects a scripted completer; the repo-bundled offline-replay fixtures, mode badge, and `live_gateway`-without-keys UI behavior arrive in Stage 7 (`P6B-T04`).
- HTTP Tier 1 `/health` metadata failure paths are not directly unit-tested; the adapter fails closed with `Tier1ScoringError`.
- Stage 5's FastAPI app and dashboard wiring are not started; Stage 5 requires separate owner authorization.

### Gate

? **Passed.** Offline `run_assessment` persists a valid `AuditRecord` to `tmp_path`; reconstruction is byte-identical; CLI `assess`/`list`/`reconstruct` exit `0` without provider keys; sample profiles cover `success` and `escalate`; full suite green with `0` new skips; Ruff/Pyright/module-size clean. `P6-01` is complete at this gate.

---

## Stage 5 - FastAPI App Factory, Dependency Group & Health

**Date:** 2026-12-13
**Baseline:** Stage 4 at `02e381a`; changes below are uncommitted pending authorization.

### Delivered

| Artifact | Change |
| --- | --- |
| `src/dashboard/__init__.py` | New presentation-layer package; explicitly owns no scoring, simulation, divergence, prompt, threshold, or approval logic (`P6-02-FR-18`). |
| `src/dashboard/app.py` | `create_app(*, audit_store, scorer, settings, gateway_factory)` factory; lifespan initializes the store (init failure is logged as a category and surfaced by `/health`, not hidden); Jinja2 templates with global governance context; `/static` mount; `GET /health` returns `200` when ready and `503` when degraded. Module-level `app` is the sole ASGI entrypoint (`src.dashboard.app:app`). |
| `src/dashboard/dependencies.py` | `DashboardDependencies`, `build_dependencies`, `LazyTier1Scorer`, and `scorer_health`. Defaults are concrete; the Tier 1 scorer is built lazily so importing the app does not require the promoted bundle, and a load failure is cached as a non-secret category. |
| `src/dashboard/governance.py` | Single source for the A-04 CV Brier `0.022884`, selection-optimistic test `0.020766`, Tier 3 calibration, `Gate 4 not passed`, INV-10 notice, and execution-mode badges. Reuses the pinned constants from `src.assessment.models`. |
| `src/dashboard/schemas.py` | `HealthResponse` and `ComponentHealth` (`extra="forbid"`, frozen). No `approved` field exists. |
| `src/dashboard/templates/base.html`, `src/dashboard/static/styles.css` | Minimal escaped layout and governance footer; no inline script, no `|safe` on dynamic values. |
| `src/assessment/audit_store.py` | Additive read-only `count_runs()` used by `/health`; no mutation API added and append-only triggers untouched. |
| `pyproject.toml`, `uv.lock` | New `dashboard = ["jinja2>=3.1,<4"]` group; `dashboard` added to `[tool.uv] default-groups` so local `uv run` works. `Dockerfile` still installs with `--no-default-groups`. |
| `tests/unit/test_dashboard_app.py` | 7 tests: build with fakes, health payload/governance/no secrets, degraded store `503`, scorer load failure `503`, lazy default, dependency-group boundary, template governance context. |

### Contract notes

- `/health` reports `ready`, `audit_store.ready/detail`, `scorer.ready/detail`, `run_count`, and the full governance disclosure. Failure `detail` is an exception class name only; paths, payloads, provider keys, and prompts are never returned.
- `run_count` comes from the new `AuditStore.count_runs()`; the store is initialized by the app lifespan, so a default app starts without a pre-existing database.
- Store readiness fails closed: an unavailable database or schema yields `503` with `run_count=null` rather than a fabricated count.
- Injected test doubles without a `health()` method are treated as ready; this keeps Stage 5 hermetic and leaves actual scoring to later stages.
- `Dockerfile` and `tests/integration/test_container.py` are byte-unchanged (`git diff` empty).

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest tests/unit/test_dashboard_app.py -q` | **7 passed** |
| `uv run pytest tests/unit/test_dashboard_app.py --cov=src.dashboard --cov=src.assessment.audit_store` | `app.py` **96%**, `dependencies.py` **90%**, total **75.63%** |
| `uv run pytest -q` | **606 passed, 5 skipped**, 113 warnings (104.40 s) |
| Skip breakdown | Same 5 environmental/pre-existing skips as Stage 4 (3 Docker-daemon container tests, 1 opt-in live-provider smoke, 1 pre-existing doc-label); **0 new skips** |
| Lean dependency check | `uv sync --no-default-groups --frozen --no-install-project` installed **36 packages** into a temp venv; `import jinja2` raised `ModuleNotFoundError` |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS - all files under 1,000 lines |
| `git diff -- Dockerfile tests/integration/test_container.py` | Empty |
| Working-tree SQLite artifact | None - tests use `tmp_path` |

### Falsification

- A store whose readiness probe raises produces HTTP `503` with `audit_store.ready=false`, `detail="RuntimeError"`, `run_count=null`, while the scorer remains ready.
- A scorer factory that raises `FileNotFoundError` produces HTTP `503` with `scorer.ready=false`, `detail="FileNotFoundError"`; the app still boots and the store remains ready.
- `/health` contains none of `api_key`, `apikey`, `secret`, `password`, or `bearer`.
- `jinja2` is absent from `[project].dependencies` and from the frozen lean sync, so the lean Tier 1 image path cannot import it.
- Governance output pins `0.022884` / `0.020766`, states that the test Brier is selection-optimistic, reports `provisional-phase5` and `Gate 4 not passed`, and carries the INV-10 no-auto-approval notice.

### Not yet verified (by design)

- The Docker image was **not** rebuilt: the local Docker daemon was unavailable (`docker info` failed). `test_container.py` therefore ran as an environmental skip, as in Stage 4. Container-level `jinja2` absence is evidenced by the frozen `--no-default-groups` sync and the unchanged `Dockerfile`, not by a live image inspection.
- API routes, HTML views, replay fixtures, security headers, and pacing (`P6B-T02..T07`) are not implemented; Stage 6/7 remain gated.
- Live scorer loading against the promoted bundle is not exercised by `/health` tests (only lazy-failure behavior); it will be exercised by end-to-end views in Stage 6/7.
- `D6-05a` pacing evidence remains unresolved; the default remains `0.0`.

### Gate

✅ **Passed 2026-12-13 (one environmental gap).** `create_app` builds with injected fakes; `/health` reports dependency readiness, run count, and governance without secrets; `jinja2` is confined to the `dashboard` group and absent from the frozen lean sync; `Dockerfile` and `test_container.py` are unchanged; full suite green with `0` new skips; Ruff/Pyright/module-size clean. Docker image rebuild remains unverified because the daemon was unavailable.

---

## Stage 6 - JSON API, HTML Views & Escalation Queue

**Date:** 2026-12-13
**Baseline:** Stage 5 at `b9e0622`; changes below are uncommitted pending authorization.

### Owner decisions resolved before implementation

| Conflict / boundary | Decision |
| --- | --- |
| Integrity/hash mismatch status (`spec.md` `422` vs. execution plan Stage 6 action `409`) | **`422` per the approved feature spec.** Stage 6 action 1 was corrected to `422`; no approved feature behavior changed. |
| `POST /api/v1/assessments` default wiring | **Inject an assessment runner; default app returns typed `503`.** Live/replay mode wiring remains Stage 7 (`P6B-T04`/`T07`). |

### Delivered

| Artifact | Change |
| --- | --- |
| `src/dashboard/api.py` | Read-only JSON API: `POST /api/v1/assessments` (injected runner), `GET /api/v1/presets`, `/api/v1/runs` with `all`/`success`/`escalate`/`incomplete`/`needs_review` filters, `/api/v1/runs/{run_id}`, `/trace`, and `/reconstruct`. `incomplete` returns `report: null`; unknown runs `404`; integrity/reconstruction failures `422`; store/runner gaps `503`; duplicate run `409`. No response model has an approval field. |
| `src/dashboard/records.py` | Non-secret read projections shared by API and views; `needs_review` merges `escalate` + `incomplete`, newest-first with stable `run_id` tie-break. |
| `src/dashboard/views.py` | Home/submission view (preset load, 11 accounting edits, optional Tier 3 fields, full JSON path), read-only queue, report detail, trace/reconstruction page, and escaped error page. |
| `src/dashboard/templates/*.html` | Shared Base layout with persistent governance footer (A-04 Brier `0.022884`, optimistic `0.020766`, `provisional-phase5`, `Gate 4 not passed`, INV-10); report, queue, trace, error pages. No `|safe` anywhere. |
| `src/dashboard/static/app.js`, `styles.css` | Preset fill, provenance/synthetic tagging for Tier 3 edits, submission, and verify/reconstruct action. External script only (no inline script under CSP). |
| `src/dashboard/app.py` | Registers API/views, adds security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, CSP), typed exception handlers, and `orchestrator=` injection. |
| `src/dashboard/dependencies.py`, `schemas.py` | `AssessmentRunner` protocol, checked-in presets, and response models for presets, runs, report, trace, reconstruction, and typed errors. |
| `tests/unit/conftest.py` | Hermetic fixtures: `tmp_path` `AuditStore`, fake Tier 1 scorer, scripted gateway, real `run_assessment`, and app factory. |
| `tests/unit/test_dashboard_api.py`, `test_dashboard_views.py`, `test_dashboard_security.py` | API status/filter/reconstruction coverage; all required report fields; incomplete handling; XSS, headers, read-only route surface, secret hygiene, and no-approval-wording checks. |

### Contract notes

- `POST /api/v1/assessments` accepts the validated `AssessmentRequest`; the injected runner owns Tier 1 -> Tier 2 -> Tier 3 execution. The default build fails closed with `execution_not_configured` and writes no record.
- Pre-Tier 3 runner failures return typed `503` with no `AuditRecord`; the API does not infer or synthesize an outcome.
- Run summaries expose only `run_id`, `created_at`, `company_id`, status, review flag, execution mode, `report_sha256`, and reason codes.
- `needs_review` is a filter, not a stored status: it merges `escalate` and `incomplete` and never resolves either.
- `Dockerfile` and `tests/integration/test_container.py` remain byte-unchanged.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest tests/unit/test_dashboard_app.py tests/unit/test_dashboard_api.py tests/unit/test_dashboard_views.py tests/unit/test_dashboard_security.py -q` | **33 passed** |
| Dashboard coverage (`--cov=src.dashboard`) | `api.py` **95%**, `app.py` **92%**, `dependencies.py` **91%**, total **95.91%** |
| `uv run pytest -q` | **632 passed, 5 skipped**, 113 warnings (99.22 s) |
| Skip breakdown | Same 5 environmental/pre-existing skips (3 Docker-daemon container tests, 1 opt-in live-provider smoke, 1 pre-existing doc-label); **0 new skips** |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS - all files under 1,000 lines |
| `git diff -- Dockerfile tests/integration/test_container.py` | Empty |

### Falsification

- `<script>alert(1)</script>` in `company_id`/`limitations` and `<img src=x onerror=alert(1)>` in `rationale` render as escaped text; neither payload appears raw and neither tag is emitted.
- A stored record with a tampered `record_sha256` returns HTTP `422` `integrity_error` and never renders unverified prose.
- `POST /api/v1/assessments` without a configured runner returns `503` `execution_not_configured` and leaves `count_runs() == 0`.
- A request missing `accounting_profile` returns `422` and persists nothing.
- OpenAPI inspection shows exactly one mutation route: `POST /api/v1/assessments`.
- Queue filtering excludes `success`; `needs_review` returns `escalate` + `incomplete`; unknown filters return `400` in HTML and `422` in the API.
- No rendered page or API payload contains `api_key`, `apikey`, `bearer `, `password`, or `secret`; no approval wording or `approved` field appears.

### Not yet verified (by design)

- Live `live_gateway` execution, scripted `offline_replay` fixture lookup, mode rejection behavior, and per-page replay badges arrive in Stage 7 (`P6B-T04`); Stage 6's default submission path intentionally returns `503`.
- Docker image rebuild remains unverified because the local daemon was unavailable; `Dockerfile` is unchanged and lean-sync evidence is recorded at Stage 5.
- `D6-05a` pacing evidence remains unresolved; `call_delay_s` default remains `0.0`.

### Gate

✅ **Passed 2026-12-13.** API and HTML tests pass offline; XSS falsification payloads render escaped; `incomplete` never synthesizes verdicts; escalation queue filters correctly; INV-10 and A-04/Gate 4 disclosures are visible; no approval field exists; only submission mutates; full suite green with `0` new skips; Ruff/Pyright/module-size clean.


## Stage 7 - Execution Modes, Pacing Qualification & Governance Disclosures

**Date:** 2026-12-14
**Baseline:** Stage 6 at `261ce0b`; changes below are uncommitted pending authorization.

### Owner authorization and scope

| Item | Decision |
| --- | --- |
| Stage 7 implementation | **Authorized by owner (2026-12-14)** for `P6B-T04`, `P6B-T07`, and completion of `P6B-T06` replay/disclosure tests. |
| `D6-05a` pacing default | **Owner instruction: keep `call_delay_s=0.0`, record the limitation.** No provider keys are present, so the authorized 2-case live check could not run. |

### Delivered

| Artifact | Change |
| --- | --- |
| `src/dashboard/replay.py` | `OfflineReplayGateway` implementing the completer contract; `ReplayLibrary` for exact-preset matching; `load_replay_verdicts` fixture loader/validator; typed `ReplayProfileError` and `ReplayFixtureError`. Persona identified from the system prompt; provider `offline_replay`, model `scripted-preset`, zero usage, `cost_usd=0.0`. |
| `src/dashboard/data/replay_verdicts.json` | Checked-in CRO/Growth/Capital scripted verdicts for both sample presets (`sme-manufacturing-stable` converges `success`; `sme-retail-stressed` diverges to `escalate`). |
| `src/dashboard/dependencies.py` | `AssessmentExecutor` dispatches by `execution_mode`: replay validates the exact preset then replays; live routes through `LazyGateway` (`GatewayService`, INV-6). `GatewayNotConfiguredError` for missing pins; `PacedGatewayCompleter` with `0.0-5.0` bound. |
| `src/dashboard/api.py` | Submission dispatches through the executor; replay mismatch returns `422 replay_profile_rejected` before Tier 1; missing gateway config returns `503 execution_not_configured`. Run-bearing responses include `mode_badge`. |
| `src/dashboard/schemas.py` | Computed `mode_badge` on assessment, run summary, trace, and reconstruction payloads; reconstruction now exposes `execution_mode`. |
| `src/dashboard/views.py`, `templates/base.html`, `static/styles.css` | Page-level `OFFLINE REPLAY - NOT LIVE LLM INFERENCE` banner (`alert-replay`) on every view that shows replay content; per-row badges retained on home and queue. |
| `src/config/loader.py`, `params.yaml` | `Tier3Config.call_delay_s` bounded `0.0-5.0`, default `0.0`, commented with the `D6-05a` status. `graph.py` caps untouched. |
| `tests/unit/test_dashboard_replay.py` | 19 tests: preset coverage, fixture validation failures, replay through the real convergence/report/persistence path, preset-only rejection, mode isolation (replay never builds the live gateway), live-without-keys `incomplete`, live gateway dispatch, pacing bounds, and `LazyGateway` behavior. |
| `tests/unit/test_dashboard_api.py`, `test_dashboard_views.py`, `conftest.py` | Badge/`execution_mode` assertions on every run-bearing response; replay banner assertions; stale Stage 6 `503` test replaced with mode-dispatcher coverage; `build_app` accepts an injected `gateway_factory`. |

### Contract notes

- `offline_replay` accepts only an unmodified checked-in preset: the submitted request must equal `build_request(preset, offline_replay)` field-for-field, including `company_id`. Divergent edits return `422` and write no record (Q-2).
- Replay runs real Tier 1, Tier 2 `v2`, divergence, escalation, report building, and persistence; only the persona completions are scripted.
- `live_gateway` constructs `GatewayService` lazily on first call and reuses it for breaker continuity. Missing provider keys raise `CONFIG_OR_AUTH_ERROR` inside `complete`, so the run persists as `incomplete` with `report_sha256=None` and no network request is attempted.
- Pacing wraps only live traffic and sleeps between subsequent completions; `offline_replay` is never paced.
- `mode_badge` is derived from the recorded `execution_mode`, never from caller input.

### Verification results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest tests/unit/test_dashboard_api.py tests/unit/test_dashboard_views.py tests/unit/test_dashboard_app.py tests/unit/test_dashboard_security.py tests/unit/test_dashboard_replay.py -q` | **54 passed** |
| Dashboard coverage (`--cov=src/dashboard`) | `replay.py` **100%**, `dependencies.py` **95%**, `api.py` **91%**, `app.py` **92%**, total **96.49%** |
| `uv run pytest -q` | **653 passed, 5 skipped**, 113 warnings (98.25 s) |
| Skip breakdown | Same 5 environmental/pre-existing skips (3 Docker-daemon container tests, 1 opt-in live-provider smoke, 1 pre-existing doc-label); **0 new skips** |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS - all files under 1,000 lines |
| `git diff -- Dockerfile tests/integration/test_container.py` | Empty |

### Falsification

- Editing one accounting amount in an otherwise valid preset returns `422 replay_profile_rejected` and leaves `count_runs() == 0`.
- Changing only `company_id` is rejected the same way: replay never relabels a preset.
- `offline_replay` with a `gateway_factory` that raises `AssertionError` still returns `201`, proving replay never constructs the live gateway.
- `live_gateway` with `GEMINI_API_KEY`, `GOOGLE_API_KEY`, and `GROQ_API_KEY` unset returns `201 incomplete`, `report: null`, and provider events whose `error_category` is `config_or_auth_error`.
- `live_gateway` with an injected always-failing gateway yields `incomplete` and records provider `test`, proving live mode ignores replay fixtures.
- Malformed harness fixtures (non-object payload, missing verdict fields, persona/key mismatch) raise `ReplayFixtureError`; a preset without verdicts raises `ReplayProfileError`.
- `call_delay_s=5.1` is rejected by both `Tier3Config` validation and `PacedGatewayCompleter`.

### Not yet verified (by design)

- The authorized `D6-05a` 2-case live qualification was **not run** because no provider keys are available in this environment. Live latency, fallback rate, and completion under free-tier load remain unmeasured; `call_delay_s` stays `0.0`.
- A real `live_gateway` success path (actual Gemini/Groq response) is not exercised in CI; only the key-less fail-closed path and an injected live gateway are.
- Docker image rebuild/`test_container.py` remains blocked by the unavailable local daemon; `Dockerfile` is unchanged.

### Gate

✅ **Passed 2026-12-14.** Offline replay badge is present in every replay-bearing view and every run-bearing API response; `live_gateway` without keys returns `201 incomplete` with `config_or_auth_error` provider evidence; A-04 (`0.022884`), `Gate 4 not passed`, and INV-10 notices are asserted across views and API payloads; `D6-05a` evidence is recorded in `implementation_plan.md` §6 with the default retained at `0.0`; full suite green with `0` new skips; Ruff/Pyright/module-size clean.

---

## Stage 8 - Phase Validation, ADR Consolidation & Sign-Off

**Date:** 2026-12-14
**Baseline:** Stage 7 at `3f8da5a`. Stage 8 is validation/documentation work; no production code changed.

### Owner authorization and scope

| Item | Decision |
| --- | --- |
| Stage 8 execution | **Authorized by owner (2026-12-14)** for full validation, PIR completion, ADR three-gate assessment, `system_design.md` updates, Phase 7 entry conditions, and sign-off request. |
| `D6-05a` residual | Carried forward as an accepted Low-severity limitation (no provider keys); no default change. |
| Phase 6 sign-off | **Owner signed off Phase 6 on 2026-12-14** after reviewing the Stage 8 validation, PIR, and ADR assessment. |

### Validation results (observed)

| Check | Result |
| --- | --- |
| `uv run pytest --cov=src --cov-report=term` | **656 passed, 2 skipped, 90.24%** coverage (153.50 s, 113 warnings) |
| Skip breakdown | Opt-in live-provider smoke + pre-existing doc-label test; **0 new skips** |
| `uv run pytest tests/integration/test_container.py -q -rs` | **3 passed** (12 s); Docker daemon was available at Stage 8, so the three tests that skipped in earlier stages ran for real |
| Lean image dependency probes | `docker run --rm acras-tier1:stage7 python -c "import jinja2"` and `... "import dashboard"` both raise `ModuleNotFoundError` |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `python scripts/check_module_size.py` | PASS — all files under 1,000 lines |
| `git diff -- Dockerfile tests/integration/test_container.py` | Empty |
| Focused phase-exit re-verification | `test_assessment_orchestrator.py`, `test_audit_store.py`, `test_audit_record.py`, `test_dashboard_api.py`, `test_dashboard_security.py`, `test_dashboard_replay.py` → **84 passed** |
| First full-suite attempt | 1 failure: `test_simulation_perf.py::test_tier2_in_memory_service_latency_gate`, caused by resource contention while the Docker image was being exercised. It passed in isolation (`3 passed`) and in the clean full rerun; recorded rather than hidden. |

### Deliverables

| Artifact | Change |
| --- | --- |
| `implementation_plan.md` §8 | Every PIR row completed with observed test/validation evidence; no row marked `Verified` without integration/reconstruction evidence. `D6-05a` row records the accepted Low-severity pacing limitation. |
| `implementation_plan.md` §9 | Closure checklist updated; lifecycle state advanced `Not Started` → **`Verified`**, with sign-off still pending. |
| `system_design.md` §2 | Phase 6 row updated to actual deliverables and residuals. |
| `system_design.md` §3 | **ADR-035** (immutable `AuditRecord` + deterministic re-reconstruction, D6-02) and **ADR-036** (append-only SQLite `AuditStore`, D6-03) added. |
| `system_design.md` §4 | Dashboard-framework note resolved (D6-04, not ADR-worthy); divergence threshold note reconciled to Phase 5's provisional `0.50`; Phase 7 residual pointer added. |
| `execution_plan.md` | Stage 8 results, ADR assessment, Phase 7 entry conditions, gate status, AC-1/2/3/4/6/11 evidence, and stage-table row updated. |

### ADR three-gate assessment

| Decision | Hard to reverse | Surprising | Real trade-off | Outcome |
| --- | --- | --- | --- | --- |
| `D6-02` `AuditRecord` | Yes | Yes | Yes (`Tier3Trace` mutation vs. store-markdown-only) | Qualifies → **ADR-035** |
| `D6-03` SQLite store | Yes | Yes | Yes (PostgreSQL vs. JSONL) | Qualifies → **ADR-036** |
| `D6-04` FastAPI + Jinja2 | No — presentation-only, cheaply reversible | Partly | Yes | Does **not** qualify; recorded in the decision log |

### Phase exit criteria (from `implementation_plan.md` §1)

| Criterion | Evidence |
| --- | --- |
| End-to-end structured profile → report + escalation state | Orchestrator + CLI tests; `test_sample_profiles_cover_success_and_escalate` |
| Byte-identical reconstruction from stored `AuditRecord` without re-running tiers | `test_success_persists_and_reconstructs_byte_identical`; digest tamper fails closed |
| `escalate`/`incomplete` never silently resolve or auto-approve | Escalation/queue tests; `test_no_approval_wording_on_report_view`; no approval field in any payload |
| Full suite green (`≥ 70%`), static checks clean, Tier 1 container passes | 656 passed / 2 skipped / 90.24%; Ruff, Pyright, module-size clean; container 3 passed |

### Not verified / residuals (honest)

- `D6-05a` live provider pacing remains unmeasured (no keys); `call_delay_s` stays `0.0`.
- A real `live_gateway` success path is not exercised in CI; only fail-closed and injected-gateway paths.
- Dashboard/application containerization was not built in Phase 6 (deferred to Phase 7 if requested).
- Gate 4 remains `not passed` (Phase 5 residual, disclosed in the UI).

### Gate

✅ **Passed 2026-12-14 — owner signed off Phase 6.** All Stage 0–7 gates passed; Stage 8 validation, PIR, ADR consolidation, and Phase 7 entry conditions are complete and evidenced. Phase 6 lifecycle is `Signed Off`.
