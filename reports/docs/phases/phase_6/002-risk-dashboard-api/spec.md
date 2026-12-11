# Feature Specification — 002 Assessment API, Risk Manager Dashboard & Escalation Surfacing

**Status:** DRAFT — owner review required; no implementation authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer
**Feature ID:** P6-02
**Authority:** [`../implementation_plan.md`](../implementation_plan.md) decisions **D6-03a** (Option 1), **D6-04** (Option A), **D6-05** (Option A), **D6-05a** (Option 3 — pacing default unresolved pending bounded check), **D6-06** (Record-only); [`../001-e2e-audit-persistence/spec.md`](../001-e2e-audit-persistence/spec.md); PRD FR1/FR8/FR9; `invariants.md` (INV-1/2/6/9/10).
**Execution:** Phase 6 `execution_plan.md` (not yet drafted). This spec defines feature behavior only.

---

## 1. Context and Problem

Feature `P6-01` provides headless end-to-end execution, immutable `AuditRecord` persistence, and deterministic report reconstruction, but ACRAS currently has no Assessment HTTP API, no Risk Manager web interface, and no visual surfacing of escalation states or governance disclosures.

Phase 6 must expose `P6-01` through a single unified FastAPI JSON API and lightweight server-rendered HTML dashboard (D6-04 Option A) that remains strictly presentation-only, keeps the lean Tier 1 serving container untouched (ADR-010/022), and honestly surfaces execution mode, escalation reasons, A-04 calibration limits, and Gate 4 status.

## 2. Objective and Expected Outcome

A Risk Manager or API client submits a structured company profile (via sample preset + editable accounting/Tier 3 fields, or full JSON payload) in an explicit execution mode (`live_gateway` or `offline_replay`), views the resulting risk report and attributed persona verdicts, filters escalated/incomplete runs in a read-only escalation queue, and inspects or verifies any reconstructed report from its stored trace record.

**Success means:** PRD FR1 ("via API and dashboard") and Roadmap escalation-state surfacing are met with zero business/scoring logic in the UI layer, zero auto-approval paths (INV-10), and fast offline `TestClient` verification in CI.

## 3. Scope

### In scope

- Unified FastAPI ASGI application serving both JSON REST endpoints and Jinja2 server-rendered HTML views.
- Structured profile submission via API and dashboard: preset selection (`P6-01` checked-in `94`-feature profiles) with editable `11` accounting keys, optional Tier 3 fields, and full JSON payload submission.
- Explicit execution-mode selection and labeling (`live_gateway` vs. `offline_replay`).
- Report view showing Tier 1 PD/rating, Tier 2 P10/P50/P90 bands and `7` financial ratios, provenance/synthetic assumptions, attributed CRO/Growth/Capital verdicts and `limitations`, divergence, Tier 1 confidence, and escalation outcome.
- Read-only escalation-state surfacing: queue filter (`escalate` / `incomplete`), status badges, `EscalationReason` codes, and INV-10 human-authority notice (D6-03a Option 1).
- Trace and reconstruction view: inspect `VersionManifest`, sanitized `ProviderAttemptEvent`s, bounds/cost, and trigger/verify deterministic report reconstruction from stored `AuditRecord` alone.
- Mandatory governance disclosures in UI and API responses: A-04 conservative CV Brier `0.022884` (vs. optimistic `0.020766`), Tier 3 `provisional-phase5` / `Gate 4 not passed`, and INV-10 decision-support-only notice.

### Out of scope

- Post-run human disposition writes, review forms, or `human_reviews` database tables (D6-03a Option 1 read-only scope).
- Separate Streamlit frontend or Node/SPA build toolchain (D6-04 Option A).
- Modifying `src/tier1_ml/` or `Dockerfile` (lean Tier 1 serving container stays isolated per ADR-010/022).
- Production authentication, RBAC/SSO, multi-tenancy, or core-banking writes.
- Tier 1/2/3 model, prompt, threshold, or convergence logic changes.

## 4. Actors and Responsibilities

| Actor | Responsibility |
| --- | --- |
| Risk Manager / Analyst (Browser) | Selects or submits a structured profile and execution mode, inspects reports, reviews escalated/incomplete files, and makes final credit decisions offline (INV-10). |
| API Client | Submits JSON requests and retrieves runs, traces, and reconstructed reports via REST endpoints. |
| Dashboard & API Layer (`P6-02`) | Validates HTTP inputs, delegates execution/storage/reconstruction to `P6-01`, escapes and renders HTML/JSON, and displays disclosures. Holds zero scoring or approval authority. |
| `P6-01` Assessment & Audit Core | Executes `Tier 1 → Tier 2 v2 → Tier 3`, persists `AuditRecord`s, and reconstructs `Tier3Report`s. |

## 5. Functional Requirements

### 5.1 Assessment & Audit HTTP API (D6-04; PRD FR1)

- **P6-02-FR-01:** The API MUST accept `POST /api/v1/assessments` with a validated `AssessmentRequest` (dual-block `94` + `11` keys, optional Tier 3 fields, `provenance`, `execution_mode`) and return the persisted `run_id`, outcome status, `human_review_required`, `execution_mode`, reconstructed/assembled `Tier3Report` (or `null` when `incomplete`), and governance disclosures.
- **P6-02-FR-02:** The API MUST expose `GET /api/v1/presets` returning the checked-in `P6-01` sample profiles so clients/UI can load valid `94`-feature vectors without DVC data.
- **P6-02-FR-03:** The API MUST expose `GET /api/v1/runs` supporting status filtering (`all`, `escalate`, `incomplete`, `success`, or combined `needs_review` = `escalate` + `incomplete`) ordered newest-first by `created_at`.
- **P6-02-FR-04:** The API MUST expose `GET /api/v1/runs/{run_id}`, `GET /api/v1/runs/{run_id}/trace`, and `GET /api/v1/runs/{run_id}/reconstruct` returning the stored record metadata, full `AuditRecord` JSON, and deterministically reconstructed `Tier3Report` (with SHA-256 verification status), respectively.
- **P6-02-FR-05:** The API MUST expose `GET /health` reporting readiness of the audit store, Tier 1 scorer, and governance metadata without exposing secrets.

### 5.2 Dashboard Submission & Input Handling (D6-01; PRD FR1)

- **P6-02-FR-06:** The dashboard MUST provide a profile submission view where users select a checked-in sample preset (pre-populating the `94`-feature Tier 1 block), inspect or edit the `11` accounting amounts and optional Tier 3 fields (`covenant_flags`, `revenue_growth_rate`, `pipeline_value_estimate`, `concentration_flag`), or upload/paste a full dual-block JSON payload.
- **P6-02-FR-07:** When a user edits accounting or Tier 3 values in the UI, `provenance` and `synthetic_assumptions` MUST reflect the supplied/synthetic status explicitly; the UI MUST NEVER pad or derive `94` Tier 1 features from `11` accounting fields.
- **P6-02-FR-08:** Invalid inputs (missing keys, non-finite numbers, invalid `provenance`) MUST return HTTP `422` (API) or render an explicit validation error banner (HTML) without persisting an `AuditRecord`.

### 5.3 Report, Escalation-State & Trace Views (D6-03a; INV-9/10)

- **P6-02-FR-09:** The report detail view MUST render Tier 1 `pd` and `credit_rating`, Tier 2 `pd_band` (`p10`/`p50`/`p90`) and `7` `financial_ratios`, `provenance`/`synthetic_assumptions`, deterministic `divergence` vs. threshold, `tier1_confidence` vs. threshold, and all three attributed persona blocks (`CRO`, `Growth`, `Capital`) with `recommendation`, `lean`, `confidence`, verbatim `rationale`, and `limitations`.
- **P6-02-FR-10:** The escalation queue and run detail views MUST prominently surface `status` (`success`, `escalate`, `incomplete`), `human_review_required`, and exact `EscalationReason` codes. `incomplete` runs MUST display `"No report generated"` and failure reasons without synthesizing partial verdicts.
- **P6-02-FR-11:** No UI badge, label, or API field may present `success` as loan approval; every report and queue view MUST state that the system is decision support only and human review retains credit authority (INV-10).
- **P6-02-FR-12:** The trace/reconstruction view MUST display `VersionManifest`, `Tier3Bounds` (calls, tokens, elapsed time, cost or `cost_unknown`), sanitized `ProviderAttemptEvent`s, and a `"Verify & Reconstruct"` action invoking `P6-01` reconstruction from the stored `AuditRecord` alone.

### 5.4 Execution Modes & Governance Disclosures (D6-05, D6-05a)

- **P6-02-FR-13:** Users and API callers MUST explicitly choose `execution_mode`: `live_gateway` (invokes `GatewayService`, failing closed if keys are missing or providers fail) or `offline_replay` (executes real Tier 1 + Tier 2 and replays scripted/preset persona verdicts through real convergence, report, and persistence).
- **P6-02-FR-14:** Every `offline_replay` response, report view, and queue row MUST display a prominent `OFFLINE REPLAY — NOT LIVE LLM INFERENCE` badge so replay is never mistaken for live model inference.
- **P6-02-FR-15:** Every dashboard page and assessment summary MUST display a persistent governance notice stating: Tier 1 conservative CV Brier `0.022884` (vs. optimistic test `0.020766`, A-04), Tier 3 `provisional-phase5` / `Gate 4 not passed`, and INV-10 no auto-approval.
- **P6-02-FR-16:** Live interactive Tier 3 pacing (`call_delay_s`, default `0.0` vs. paced) MUST be exposed as a bounded runtime configuration option without modifying `graph.py`'s `60s`/`6`-call/`$0.05` caps; its default value awaits the `D6-05a` bounded qualification result.

### 5.5 Packaging & Presentation Separation (D6-04, D6-06)

- **P6-02-FR-17:** All UI dependencies (`jinja2`, and `python-multipart` if HTML form POSTs are used) MUST live in a non-serving `pyproject.toml` dependency group excluded from the lean Tier 1 `Dockerfile` (`--no-default-groups`).
- **P6-02-FR-18:** The dashboard layer MUST contain zero ML scoring, simulation, divergence, or LLM prompt logic; it delegates exclusively to `P6-01`.

## 6. API & UI Surface Contracts

| Route | Method | Purpose | Output |
| --- | --- | --- | --- |
| `/` | `GET` | Risk Manager dashboard home (submission form + recent runs) | HTML |
| `/queue` | `GET` | Escalation & needs-review queue (`escalate` / `incomplete` filter) | HTML |
| `/runs/{run_id}` | `GET` | Full report, provenance, verdicts, and escalation detail | HTML |
| `/runs/{run_id}/trace` | `GET` | Trace, bounds, `VersionManifest`, and reconstruction verification | HTML |
| `/health` | `GET` | Readiness of audit store and Tier 1 scorer | JSON |
| `/api/v1/presets` | `GET` | Checked-in `94`-feature SME sample profiles | JSON |
| `/api/v1/assessments` | `POST` | Submit `AssessmentRequest` (`live_gateway` or `offline_replay`) | JSON (`201` / `422` / `503`) |
| `/api/v1/runs` | `GET` | List persisted runs (filter by `status`) | JSON |
| `/api/v1/runs/{run_id}` | `GET` | Retrieve run summary + governance metadata | JSON (`200` / `404` / `422`) |
| `/api/v1/runs/{run_id}/trace` | `GET` | Retrieve immutable `AuditRecord` JSON | JSON (`200` / `404` / `422`) |
| `/api/v1/runs/{run_id}/reconstruct` | `GET` | Reconstruct `Tier3Report` from stored trace & verify SHA-256 | JSON (`200` / `404` / `422`) |

## 7. Edge Cases

- Submitting a `live_gateway` request when `GEMINI_API_KEY`/`GROQ_API_KEY` are unset fails through `GatewayService` → `incomplete` (`GATEWAY_FAILURE` / `CONFIG_OR_AUTH_ERROR`) persisted with `report=None`, rather than silently falling back to `offline_replay`.
- Untrusted strings in `company_id`, `covenant_flags`, `synthetic_assumptions`, `rationale`, or `limitations` containing HTML/script tags (`<script>`, `<img>`) are auto-escaped in Jinja2 templates and never execute in the browser.
- Requesting an unknown `run_id` returns HTTP `404`; requesting a tampered/corrupted `AuditRecord` fails closed with HTTP `422`/`500` integrity error and never renders unverified prose.
- `offline_replay` without a matching preset/scripted verdict set rejects invalid input (`422`) rather than fabricating verdicts.

## 8. Error Handling Behavior

| Condition | API Behavior | Dashboard UI Behavior |
| --- | --- | --- |
| Invalid `AssessmentRequest` | `422` with structured validation detail; no record saved | Inline validation alert preserving user-entered form values |
| Pre-Tier 3 failure (missing Tier 1 artifact / Tier 2 error) | `503` / `500` typed error; no `AuditRecord` saved | Error banner; no fabricated PD or report |
| Tier 3 `incomplete` (gateway/bound/repair failure) | `201` with `status="incomplete"`, `report=null`, `human_review_required=true` | Prominent `INCOMPLETE — HUMAN REVIEW REQUIRED` banner + failure reasons |
| Unknown `run_id` | `404` JSON error | `404` not-found page |
| Stored record integrity/hash mismatch | `422` integrity error; never return unverified report | Integrity-failure alert; report hidden |

## 9. Non-Functional Requirements

- **Security:** Jinja2 auto-escaping enabled unconditionally; strict Pydantic request validation (`extra="forbid"`); no secrets, API keys, or raw LLM prompts/completions in HTML, JSON responses, or logs.
- **Offline CI:** Full API + HTML + XSS + reconstruction + escalation-queue suite runs via FastAPI `TestClient` with `tmp_path` SQLite and fake/replay completers (`0` network calls, `0` DVC dependencies).
- **Modularity:** All source files remain under the `1,000`-line ceiling; UI templates and route handlers hold zero business logic.
- **De-scope resilience:** `P6-01` CLI/Python paths remain runnable even if HTML views are bypassed.

## 10. Constraints and Traceability

- **D6-03a (Option 1):** Read-only escalation surfacing; zero post-run mutation endpoints.
- **D6-04 (Option A):** Unified FastAPI + Jinja2 HTML app; `Dockerfile` (`src/tier1_ml/app.py`) untouched.
- **D6-05 / D6-05a:** Explicit `live_gateway` vs. `offline_replay`, mandatory A-04 & Gate 4 notices, configurable live pacing pending bounded check.
- **D6-06:** Hermetic `TestClient` CI verification, XSS escaping, tamper fail-closed, no auto-approval (INV-10).

## 11. Acceptance Criteria

1. `POST /api/v1/assessments` and the HTML submission form accept a valid dual-block profile (preset + editable fields or JSON) and persist an `AuditRecord` via `P6-01`.
2. `GET /api/v1/runs/{run_id}/reconstruct` and `/runs/{run_id}/trace` reconstruct and verify a completed report from the stored record alone without re-running any tier.
3. `GET /queue` and `GET /api/v1/runs?status=escalate` surface `escalate` and `incomplete` runs with exact `EscalationReason` codes and INV-10 notice; `incomplete` shows no report.
4. `offline_replay` runs display the `OFFLINE REPLAY — NOT LIVE LLM INFERENCE` badge; `live_gateway` without keys fails closed without silent replay fallback.
5. Persistent governance disclosures display A-04 CV Brier `0.022884` and Gate 4 `not passed` / `provisional-phase5`.
6. HTML responses escape injected `<script>` payloads in `company_id` and persona `rationale`; tampered trace reconstruction returns an integrity error.
7. Existing `Dockerfile` and `tests/integration/test_container.py` remain untouched and lean; Ruff, Pyright, module-size check, and full `pytest` suite pass.

## 12. Definition of Done

The FastAPI + Jinja2 assessment and audit surface (`P6-02`) is implemented over `P6-01`, all routes and HTML views pass hermetic `TestClient` acceptance and security/XSS tests, `D6-05a` pacing qualification is resolved or conservatively defaulted, lean Tier 1 packaging is preserved, and `implementation_plan.md` PIR rows for `D6-03a`, `D6-04`, `D6-05`, `D6-05a`, and `D6-06` are completed with observed evidence.

## 13. Clarification Gate

- **Q-1 — `D6-05a` Live pacing default (Unresolved pending authorized 2-case check):** Batch 2 authorized a bounded 2-case live check (`≤ 6` gateway calls, `≤ $0.05`) to compare `call_delay_s=0` vs. serialized pacing on current free-tier keys. Until that check runs, this spec requires `call_delay_s` to be configurable with a `0.0` default (`P6-02-FR-16`).
- **Q-2 — `offline_replay` verdict source:** In `offline_replay` mode, should the UI/API only replay scripted verdicts bundled with the checked-in sample presets (or caller-supplied test fixture verdicts in API tests), rejecting arbitrary unscripted edits in `offline_replay`? *Recommended:* yes — preset-bundled scripted verdicts for UI `offline_replay` (plus injectable completer in tests) so replay never fabricates verdicts for arbitrary custom inputs.

## 14. References

- [Phase 6 decisions](../implementation_plan.md)
- [P6-01 specification](../001-e2e-audit-persistence/spec.md)
- [PRD FR1, FR8–FR10](../../../grounding/prd.md)
- [User Stories](../../../grounding/user_story.md)
- [Standing Invariants](../../../../../invariants.md)
- [System Design & ADR Ledger](../../../architecture/system_design.md)
- [Tier 1 calibration disclosure](../../../evaluations/tier1_calibration_disclosure.md)
- [Phase 5 stage evidence](../../phase_5/stages_evidence.md)
