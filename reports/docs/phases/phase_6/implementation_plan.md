# Phase 6 — Dashboard & Audit Layer · Implementation Plan & Decisions

**Status:** Draft for owner review — **all Phase 6 decisions are resolved: Batch 1 (`D6-01`, `D6-01a`, `D6-02`, `D6-03`, `D6-03a`) and Batch 2 (`D6-04`, `D6-05`, `D6-05a`) are ✅ Approved, and Batch 3 (`D6-06`) is ✅ Acknowledged (record-only)**. Candidate feature dispositions (`P6-01`, `P6-02`) are ✅ Accepted; no Phase 6 code, schema, configuration, or container change is authorized by this document beyond the SDD drafting scope stated in §7 and the bounded `D6-05a` live check.
**Planning baseline:** 2026-12-10 (commit `f2b24f6` on `main`; Phase 5 closed with owner sign-off 2026-12-09).

---

## Purpose

This living decision-control document answers: **"Before jumping into any code, what must we decide about Phase 6, and why?"**

It bridges approved project intent (`reports/docs/grounding/prd.md`, `reports/docs/implementation_roadmap.md`), the verified current state of the repository at Phase 5 close, standing invariants (`invariants.md`), and accepted ADRs (`reports/docs/architecture/system_design.md` §3) into the minimum set of architectural and implementation decisions required to build Phase 6 cleanly.

Every decision below is strictly rooted in a verified gap, architectural boundary, or requirement tension. It is intentionally not a generic UI design essay or a speculative feature catalog. Nested sub-decisions are defined only where a primary decision has genuine internal branching that is not already settled by existing standards.

---

## 1. Phase Context

| Item | Phase 6 Record |
| --- | --- |
| **Phase ID & Name** | Phase 6 — Dashboard & Audit Layer |
| **Phase Objective** | Deliver a usable Risk Manager input/view interface with escalation-state surfacing and persistent, machine-readable trace logging so any completed report is fully auditable and reconstructible after the fact. |
| **Applicable Requirements** | PRD FR1 (accept structured company profile via API and dashboard); FR2–FR8 (end-to-end execution across Tier 1 → Tier 2 → Tier 3 → deterministic divergence/HITL escalation); FR9 (machine-readable trace per report); NFRs (turnaround `< 2 min` typical / `< 15 min` ceiling, cost `< $0.15`/report, end-to-end auditability without pipeline re-run, reproducibility). User Stories: Ana (fast report + transparent inputs/calculations), Rodrigo (disagreement/escalation visibility + logged model versions and calibration disclosures), Marcela (clear, actionable reasons on decline/downgrade/escalation). |
| **Relevant Invariants** | **INV-1** (Tiers 1–2 never take LLM input), **INV-2** (single versioned `EvidenceBundle` channel), **INV-4** (deterministic divergence), **INV-5** (uniform low temperature), **INV-6** (all LLM calls via gateway circuit breaker), **INV-8** (CRO / Growth / Capital roles), **INV-9** (divergence or low confidence routes to HITL), **INV-10** (system is decision-support only; never auto-approves credit). |
| **Applicable Existing ADRs** | ADR-001, ADR-002, ADR-004, ADR-005, ADR-006, ADR-008, ADR-009, ADR-010, ADR-011, ADR-014, ADR-016, ADR-021, ADR-022, ADR-023, ADR-027, ADR-028–033, ADR-034. |
| **Relevant Constraints** | Solo-builder bandwidth; synthetic/public data only (no real borrower PII); no production multi-tenant auth or live core-banking writes (PRD out-of-scope); lean Tier 1 serving container preserved (ADR-010 / ADR-022); no claiming a promotion-ready Tier 3 candidate or independent Tier 1 population calibration (`phase_5/stages_evidence.md`, `tier1_calibration_disclosure.md`); Roadmap de-scope lever permits cutting interface polish before eval rigor or acceptance criteria. |
| **Phase Entry Conditions** | Phase 5 signed off 2026-12-09 (`stages_evidence.md` Gate 8); `Tier3Trace` and `Tier3Report` contracts available (`src/agents/orchestration/`); open decisions in §5 approved by owner before SDD drafting and implementation. |
| **Phase Exit Criteria** | (1) Structured company profile submitted via API/dashboard executes end-to-end and surfaces report + escalation state; (2) completed report is fully reconstructible from stored trace logs alone, without re-running Tier 1, Tier 2, or Tier 3 (`implementation_roadmap.md`); (3) `escalate` and `incomplete` cases never silently resolve or auto-approve; (4) hermetic CI tests, static checks, and PIR pass. |
| **Upstream Dependencies** | Phase 1 (`Tier1ModelService`, `artifacts/promoted_model_bundle.joblib`), Phase 2 (`Tier2SimulationService`, `PDBand`, ratios), Phase 3 (`GatewayService`, events, breakers), Phase 4 (`run_tier3`, `Tier3Report`, `Tier3Trace`, `EvidenceBundle` v2), Phase 5 (approved `0.50` divergence operating point and documented residuals). |
| **Downstream Dependents** | Phase 7 — Integration & Documentation Close-Out (end-to-end acceptance scenarios, as-built architecture record, finalized runbook). |

---

## 2. Current State Audit

Evidence below comes from direct read-only inspection of source modules, configuration, tests, fixtures, and Phase 4/5 closure records as of commit `f2b24f6`. No tests were executed or files altered during this audit.

### 2.1 Existing Modules, Contracts, and Infrastructure

| Area | Verified Current State | Implication for Phase 6 |
| --- | --- | --- |
| **Tier 1 ML Serving** (`src/tier1_ml/`) | `app.py` exposes `GET /health` (reads `model_family`, `calibration_method`, `brier_score`, `roc_auc`; returns `503` if bundle missing) and `POST /predict` (`InferenceRequest` → `InferenceResponse`, hardcoded `model_version="v1"`). `service.py` loads `artifacts/promoted_model_bundle.joblib` (present on disk: `818,437` bytes). `schemas.py` enforces all `94` `CANONICAL_FEATURES`, rejects `DROPPED_DUPLICATE_FEATURE` and non-finite inputs. | Tier 1 works standalone, but `/predict` takes `94` dataset ratio features (`raw_features`) and `service.py` is not wired into any downstream Tier 2/3 flow. `/health` exposes bundle `brier_score` (`0.020766`, optimistic) without surfacing the A-04 conservative 5-fold CV Brier (`0.022884`). |
| **Tier 2 Simulation & Ratios** (`src/tier2_simulation/`) | `engine.py` & `benchmark.py` implement seeded Vasicek simulation (`n_iterations=10,000`, `seed=42`). `ratios.py` requires the exact `11` `ACCOUNTING_PROFILE_KEYS` (`validate_accounting_profile`) and computes `7` finite ratios with zero-division clamps. **`service.py` defect:** `run_simulation_pipeline(bundle, config)` falls back to `compute_financial_ratios(dict(bundle.raw_features))` when `accounting_profile` is `None` (raising `ValueError` on `94` Tier 1 features) and constructs `EvidenceBundle(..., schema_version="v1", persona_verdicts=None)`, **dropping** `accounting_profile`, `provenance`, `synthetic_assumptions`, and Tier 3 fields (`covenant_flags`, `revenue_growth_rate`, `pipeline_value_estimate`, `concentration_flag`). | End-to-end Tier 1 → Tier 2 → Tier 3 execution **cannot work today** through `run_simulation_pipeline` without an explicit `v2`-preserving assembly path that keeps existing `v1` Tier 2 tests intact. |
| **Tier 3 Orchestration, Report & Trace** (`src/agents/`) | `graph.py` exposes `run_tier3(bundle, gateway, config, correlation_id, *, rating_thresholds, clock) -> Tier3Outcome`. `report.py` builds `Tier3Report` + deterministic `markdown` (refuses `incomplete`, quotes `rationale` verbatim, lists `limitations`, enforces INV-10 notice). **`trace.py` reconstruction gap:** `Tier3Trace` records `correlation_id`, `persona_results`, `provider_events`, `divergence_inputs`, `divergence`, `divergence_threshold`, `tier1_confidence_proxy`, `tier1_confidence`, `status`, `reasons`, `human_review_required`, `cost_unknown`, `bounds` — and **omits** `EvidenceBundle` inputs (`company_id`, `raw_features`, `accounting_profile`, `pd`, `credit_rating`, `pd_band`, `financial_ratios`, `provenance`, `synthetic_assumptions`, Tier 3 fields), model/prompt/config version pins, and run timestamps. | **`Tier3Trace` alone cannot reconstruct a completed `Tier3Report`** (`build_report(bundle, ...)` requires `bundle`) or satisfy full input-to-output auditability. Phase 6 needs an outer versioned audit envelope (or trace wrapper) without breaking `Tier3Trace`'s deterministic unit-test contract. |
| **LLM Gateway & Logging** (`src/gateway/`, `src/utils/logger.py`) | `GatewayService` routes `gemini-2.5-flash` (primary, `15s`) → `groq` `openai/gpt-oss-20b` (fallback, `20s`) with `pybreaker==1.4.1`, redacted `ProviderEvent` logs, and `params.yaml` `cost_rates`. `src/utils/logger.py` writes plain formatted text to `logs/logs.log` (with stale `"PULSE"` fallback name). | No structured queryable trace store exists. Gateway redaction and non-retention of raw prompts/completions in `Tier3Trace` must be preserved in durable persistence. |
| **Packaging, Entrypoints & UI** | `Dockerfile` builds the lean Tier 1 serving image (`--no-default-groups`, `uvicorn src.tier1_ml.app:app`, non-root `acras`); `tests/integration/test_container.py` asserts `mlflow`, `dvc`, `great_expectations` are absent. `pyproject.toml` has `fastapi`, `uvicorn`, `httpx`, `langgraph==1.2.19` (`tier3` group); no `streamlit`, `jinja2`, or database ORM is installed. `main.py`, `src/pipelines/inference/__init__.py`, `docker-compose.yaml`, and `launch_app.bat` are empty/placeholder files. | No end-to-end API, dashboard, or persistent trace store exists anywhere in `src/`. Any Phase 6 UI/Tier 3 dependencies must stay outside the lean Tier 1 container boundary (ADR-010 / ADR-022). |
| **Fixtures & Local Data** | `tests/fixtures/sc_01..sc_20_bundle.json` are pre-authored `v2` bundles carrying `raw_features: {"leverage": ...}` (`1` key, not `94` `CANONICAL_FEATURES`). `data/raw/data.csv` (`11.45 MB`) and `data/processed/*.parquet` exist locally, but `dvc.lock` and `../acras_dvc_remote` are absent (`phase_5/stages_evidence.md`). | Existing `SC-*` bundles cannot run through live `Tier1ModelService` (`94` features required). Any Phase 6 end-to-end CI test or clean-checkout demo must ship self-contained `94`-feature profiles rather than assuming DVC data presence. |
| **Phase 5 Residuals & CI** | Baseline at Phase 5 close: `531 passed, 5 skipped`; `101` offline CI gate controls; Ruff, Pyright, module-size check (`< 1,000` lines/file) clean. **Gate 4 NOT passed:** live `tier3-prompts-v2` on `tier3-golden-v3` reached `5/7` detection, `0/13` false escalation paced, fallback on `14/20` (`$0.027095`); free-tier Gemini quota rate-limits bursts and Groq `gpt-oss-20b` intermittently returns empty content after reasoning at `1024` tokens. Qualitative grounding gate deferred. `main` is unprotected. | Phase 6 UI/reports must explicitly disclose Gate 4 (`not passed`), `provisional-phase5` thresholds, and A-04 (`CV Brier 0.022884` vs optimistic `0.020766`). Live single-case interactive reliability on free-tier keys is unverified. |

### 2.2 Documentation & Implementation Inconsistencies Found

| Inconsistency | Evidence | Required Handling in Phase 6 / Phase 7 |
| --- | --- | --- |
| **Deployment guide vs. actual `Dockerfile`** | `Dockerfile` copies no source and runs `python --version`, whereas `Dockerfile` copies `params.yaml`, `src/`, `artifacts/` and runs `src.tier1_ml.app:app`. | Treat `Dockerfile` + `tests/integration/test_container.py` as truth; preserve the lean Tier 1 image and update deployment docs during close-out. |
| **`README.md` status & architecture diagram** | `README.md` still shows Phase 5/6 as `*Pending*`, lists `Pydantic-AI` badge (`pydantic-ai` is absent from `pyproject.toml`), and retains redundant `Data Scientist Agent` / `Financial Analyst Agent` diagram boxes removed in Phase 4 (`blueprint.md` §3–4). | Do not copy stale README structure into Phase 6 code or specs; reconcile README in Phase 7 close-out. |
| **A-01 / `Tier2SimulationService` v2 mismatch** | `wave_a_return.md` A-01/A-05 locked `accounting_profile` for `v2` ratio derivation, yet `src/tier2_simulation/service.py` only emits `v1` and falls back to `raw_features`. | Fix via an explicit `v2`-preserving orchestration path in `P6-01` while keeping existing `v1` Tier 2 tests valid. |

---

## 3. Phase Scope and Requirement Assessment

### 3.1 In-Scope Capabilities (Bounded)

1. **End-to-End Assessment Service (`Tier 1 → Tier 2 v2 → Tier 3`):** Accept a validated structured company profile, score PD and credit rating via Tier 1, compute Monte Carlo P10/P50/P90 bands and `7` deterministic financial ratios into an immutable `EvidenceBundle` v2, and invoke `run_tier3` (or explicit offline replay mode).
2. **Durable, Immutable Audit Persistence & Reconstruction:** Persist each run's complete input bundle, `Tier3Trace`, version/calibration manifest, and integrity digest so completed reports (`Tier3Report` + exact `markdown`) reconstruct deterministically from stored trace records alone (`incomplete` runs persist without a report).
3. **API & Risk Manager Dashboard Interface:** Provide HTTP API endpoints and a Risk Manager web interface to submit profiles (preset + editable accounting/Tier 3 inputs or JSON), view reports with input/calculation provenance, inspect stored traces and reconstructed reports, and surface escalation states (`escalate` / `incomplete` queue, reasons, INV-10 notice, and Phase 5 / A-04 governance disclosures).

### 3.2 Out of Scope (Unless Separately Approved)

- Tier 1 model retraining, feature-policy changes, or threshold calibration changes (Brier `0.030`, AUC `0.850`, divergence `0.50`, confidence `0.30` stay untouched).
- Tier 3 prompt tuning or Gate 4 candidate re-runs (Gate 4 remains closed not passed unless separately authorized).
- Free-text document scraping / RAG ingestion, production multi-tenant authentication, RBAC/SSO, core-banking integrations, portfolio-level stress testing, or automated loan approval (INV-10).
- Distributed observability platforms (OpenTelemetry, Prometheus, Grafana), external cloud DB provisioning, or DVC remote provisioning.
- Qualitative LLM-as-judge grounding gates (deferred by Phase 5 Stage 5).

### 3.3 Requirement Qualifications & Unstated Assumptions

1. **Structured Input Mismatch (PRD FR1 vs. ADR-023 & A-01):** PRD FR1 assumes a user enters a single company profile, whereas Tier 1 requires `94` Taiwan Economic Journal dataset features and Tier 2 requires `11` accounting line items with no valid deterministic bridge between them (`wave_a_return.md` A-01). **Resolution:** Phase 6 must keep both input blocks structurally explicit (supported in the UI via vetted benchmark-aligned presets + editable accounting/Tier 3 fields + full JSON upload/API), never inventing a `94 ↔ 11` derivation.
2. **Trace Reconstruction Prerequisite (Roadmap Exit vs. `Tier3Trace`):** The Roadmap exit criterion states *"completed report fully reconstructible from stored trace logs alone"*, while Phase 4's `Tier3Trace` lacks the `EvidenceBundle` and version metadata. **Resolution:** Persist an immutable `AuditRecord` envelope pairing `EvidenceBundle` v2, `Tier3Trace`, and `VersionManifest` (D6-02).
3. **Decision Support vs. Approval (INV-10):** A `"success"` Tier 3 status means convergence checks passed and a report is ready for human review — **never** that a loan is approved. Every UI status badge, API payload, and optional human review control must preserve this distinction.
4. **Offline Portability:** Because DVC remote `../acras_dvc_remote` is absent in clean checkouts and CI has no provider secrets, all Phase 6 presets and automated tests must use self-contained checked-in synthetic/sample profiles and mock/offline replay modes alongside live gateway execution.
5. **De-Scope Guardrail:** Consistent with the Roadmap's explicit schedule de-scope lever, `P6-01` (end-to-end persistence and reconstruction) must be decoupled from UI presentation (`P6-02`) so that even under schedule pressure, auditability and trace reconstruction remain complete.

---

## 4. Candidate Feature Register

Two cohesive, non-overlapping candidate features cover all Phase 6 scope without splitting small tasks (such as escalation rendering or DB schema helpers) into separate specs. These remain **planning hypotheses** until owner approval.

| Candidate ID / SDD Folder | Candidate Feature | Requirement / Need | Current-State Evidence & Dependencies | Primary Acceptance Evidence | SDD Depth & Disposition |
| --- | --- | --- | --- | --- | --- |
| **`P6-01`** / `001-e2e-audit-persistence` | End-to-End Tier 1→2→3 Assessment Orchestrator & Immutable Trace Reconstruction Store | PRD FR1–FR9; Roadmap Phase 6 Exit Criterion; INV-1/2/6/9/10; ADR-031/032/033 | `run_simulation_pipeline` emits `v1` and drops `v2` fields; no Tier 1→2→3 wiring exists; `Tier3Trace` omits bundle/version inputs; zero durable trace store exists. **Decisions:** D6-01, D6-01a, D6-02, D6-03, D6-06. | Deterministic end-to-end execution produces valid `v2` bundle + `Tier3Outcome`; immutable `AuditRecord` persists to SQLite with SHA-256 integrity; `Tier3Report` + byte-identical `markdown` reconstruct solely from stored `AuditRecord` without pipeline re-run; `incomplete` persists `report=None`; zero secrets/raw completions saved. | **✅ Accepted (dependent decisions resolved).** One concise SDD (`spec.md` → `plan.md` → `tasks.md`). |
| **`P6-02`** / `002-risk-dashboard-api` | Assessment HTTP API, Risk Manager Dashboard & Escalation-State Surfacing | PRD FR1/FR8; User Stories (Ana, Rodrigo, Marcela); Roadmap input/view & escalation surfacing; `system_design.md` §4 | No Phase 6 API, web UI, or escalation queue exists; `Tier 1` container must stay lean (ADR-010/022). **Decisions:** D6-03a, D6-04, D6-05, D6-05a, D6-06. **Depends on:** `P6-01`. | API & UI submit structured company profiles in explicit `live` or `offline_replay` mode; render PD, P10/P50/P90, ratios, provenance, persona verdicts/`limitations`, divergence, confidence, A-04/Gate 4 disclosures, and `escalate`/`incomplete` queue; view/verify reconstructed report from stored trace; HTML escaping & validation fail closed; `TestClient` suite green offline. | **✅ Accepted (dependent decisions resolved).** One concise SDD (`spec.md` → `plan.md` → `tasks.md`); escalation surfacing merged here, not a 3rd spec. |

---

## 5. Decision Log Summary

| ID | Title | Scope / Impact | Approval Required | Status |
| --- | --- | --- | --- | --- |
| **D6-01** | End-to-End Pipeline Wiring & Structured Profile Input Contract | Fixes `Tier 1 → Tier 2 v2 → Tier 3` seam and `94` vs `11`-field profile entry without fake mapping | **Yes** | **✅ Approved  (Option A)** |
| ↳ **D6-01a** | Tier 1 Invocation Boundary from Phase 6 Orchestrator | In-process `Tier1ModelService` default vs. strict HTTP microservice hop; preserves lean Tier 1 image | **Yes** (nested under D6-01) | **✅ Approved  (Option A)** |
| **D6-02** | Reconstructible `AuditRecord` Envelope & Reconstruction Contract | Bridges `Tier3Trace` gap so completed reports reconstruct deterministically from stored trace logs | **Yes** | **✅ Approved  (Option A)** |
| **D6-03** | Durable Audit Storage Backend & Immutability Policy | SQLite (WAL + canonical JSON + SHA-256) vs. flat JSON files vs. external Postgres | **Yes** | **✅ Approved  (Option A)** |
| ↳ **D6-03a** | Escalation Surfacing Scope (Read-Only vs. Separate Human Disposition Log) | Whether UI only surfaces `escalate`/`incomplete` states or also logs a separate human review note | **Yes** (nested under D6-03) | **✅ Approved  (Option 1)** |
| **D6-04** | Assessment API & Dashboard Framework + Packaging Boundary | Resolves `system_design.md` §4 (`FastAPI + HTML` vs. `FastAPI + Streamlit`) and container split | **Yes** | **✅ Approved  (Option A)** |
| **D6-05** | Execution Modes (`Live` vs. `Offline Replay`) & Governance Disclosures | Explicit mode separation + mandatory A-04 CV Brier and Gate 4 not-passed banners | **Yes** | **✅ Approved  (Option A)** |
| ↳ **D6-05a** | Live Single-Case Execution Pacing | Bounded 2-case live check (`≤ 6` gateway calls, `≤ $0.05`) on free-tier keys; `call_delay_s` default | **Yes** (nested under D6-05) | **✅ Resolved 2026-12-14 — Option 1 (default `0.0`) retained; check not run (keys unavailable), limitation recorded** |
| **D6-06** | Hermetic Verification Boundary, Security Controls & De-Scope Trigger | Offline CI checks, XSS/tamper/no-auto-approve assertions, and Roadmap UI de-scope rule | **No** — only one viable option exists under the applicable constraints | **✅ Acknowledged (Record-only)** |

### Recommended Approval Batches

| Batch | Decisions | Why This Order |
| --- | --- | --- |
| **Batch 1 — Core Pipeline & Audit Persistence** ✅ **Approved** | **D6-01**, **D6-01a**, **D6-02**, **D6-03**, **D6-03a** | Locks the backend end-to-end contract, `v2` repair, trace reconstruction envelope, and SQLite storage model (`P6-01`) before specifying API routes or UI surfaces. |
| **Batch 2 — Interface, Execution Modes & Live Qualification** ✅ **Approved** | **D6-04**, **D6-05**, **D6-05a** | Resolves the API/UI framework (`P6-02`), mode isolation, required disclosures, and authorizes the tiny bounded live check (`D6-05a`) to settle interactive pacing empirically. |
| **Batch 3 — Record-Only Governance & Verification** ✅ **Acknowledged** | **D6-06** | Acknowledges hermetic CI verification, input/output security rules, and the Roadmap de-scope boundary. |

---

## 6. Decisions

### D6-01 — End-to-End Assessment Pipeline & Structured Profile Input Contract

#### Question
How should Phase 6 wire `Tier 1 → Tier 2 → Tier 3` end-to-end and accept a usable structured company profile (PRD FR1) without violating ADR-023 (`94` canonical features), ADR-033 (`11` accounting keys), or A-01 (prohibition on mapping between them)?

#### Context
Currently, no module in `src/` connects `Tier1ModelService` (`94` `CANONICAL_FEATURES`) to `Tier2SimulationService` (`11` `ACCOUNTING_PROFILE_KEYS`) and `run_tier3` (`EvidenceBundle` v2). In `src/tier2_simulation/service.py`, `run_simulation_pipeline` emits `schema_version="v1"`, drops `v2` fields (`accounting_profile`, `provenance`, `synthetic_assumptions`, and the four Tier 3 fields), and fails if passed `94` raw features without `accounting_profile`. Additionally, existing `SC-01`…`SC-20` fixtures carry `raw_features: {"leverage": ...}` (`1` key), and clean CI checkouts lack `../acras_dvc_remote`.

#### Governing Requirements / Invariants
PRD FR1–FR6; INV-1, INV-2; ADR-001, ADR-002, ADR-016, ADR-023, ADR-027, ADR-031, ADR-032, ADR-033; Wave A A-01 / A-05.

#### Options
- **Option A — Explicit Tier 1→2→3 Assessment Service over a Structured Dual-Block Request (`raw_features` + `accounting_profile` + optional Tier 3 fields), paired with Checked-In SME Benchmark-Aligned Presets:**
  - Define an `AssessmentRequest` contract accepting `company_id`, `raw_features` (`94` canonical keys), `accounting_profile` (`11` keys), optional Tier 3 fields (`covenant_flags`, `revenue_growth_rate`, `pipeline_value_estimate`, `concentration_flag`), and explicit `provenance`/`synthetic_assumptions`.
  - Add a `v2`-preserving Tier 2 entry point (keeping existing `run_simulation_pipeline` `v1` behavior backward-compatible for all existing Tier 2 tests) that assembles a validated `EvidenceBundle` v2 and feeds `run_tier3`.
  - Ship a small set of checked-in, self-contained synthetic/sample SME presets (each containing a valid `94`-feature Tier 1 vector + `11` accounting amounts + `4` Tier 3 fields with explicit `provenance`) so users select a base profile and edit accounting/commercial terms in the dashboard without hand-typing `94` benchmark ratios or requiring DVC data on disk (while also accepting full `94`-feature JSON via API/upload).
- **Option B — Derive the `94` Tier 1 features from the `11` accounting inputs (or derive the `11` accounting inputs from the `94` features).**
  - *Eliminated by A-01 (`wave_a_return.md` §5.1):* The `94` benchmark features include dataset-specific variables (e.g., `" Total assets to GNP price"`, `" Revenue per person"`) with no valid deterministic derivation from `11` accounting totals, and altering Tier 1 inputs breaks ADR-023/027 training-serving parity.
- **Option C — Skip live Tier 1/Tier 2 execution in Phase 6 and only submit pre-computed `EvidenceBundle` v2 JSON files directly to `run_tier3`.**
  - Fails PRD FR1/FR2/FR3/FR5 ("accept a structured company profile as input via API and dashboard", score PD via Tier 1, expand via Tier 2).

#### Trade-offs
Option A is marginally more work than Option C because it repairs the `v2` pipeline seam and builds curated `94`-feature presets, but it is the **only** viable path that satisfies PRD FR1–FR5 end-to-end, preserves A-01/ADR-023 honesty, and runs cleanly without DVC remote dependencies.

#### Recommendation
**Option A.** Preserve `run_simulation_pipeline`'s `v1` tests untouched (or add an explicit `v2` assembler helper alongside it) so zero existing Tier 2 guarantees regress.

#### Approval
**Human approval required** (cross-tier orchestration contract and product input surface).

#### Decision Status
**✅ Approved** — Batch 1.

#### Consequences
`src/` gains a dedicated end-to-end assessment orchestrator (`Tier 1 → Tier 2 v2 → Tier 3`), a `v2`-preserving Tier 2 assembly path, and checked-in self-contained `94`-feature sample profiles usable in clean checkouts and CI.

---

#### D6-01a — Nested Decision: Tier 1 Invocation Boundary from the Assessment Orchestrator

- **Parent Decision:** `D6-01` (inherits INV-1, INV-2, ADR-010/022 lean Tier 1 serving boundary, ADR-031 latency discipline).
- **Traceability & Materiality:** Independently material because ADR-031 fixed in-memory coupling between Tier 1 output and Tier 2, whereas ADR-022 / `Dockerfile` packaged Tier 1 as a standalone FastAPI container (`src/tier1_ml/app.py`).
- **Question:** When the Phase 6 Assessment Orchestrator executes Tier 1 scoring, should it call `Tier1ModelService` directly in-process by default (behind a small protocol that can optionally target an HTTP `TIER1_URL`), or require an HTTP hop to the separate Tier 1 FastAPI service on every run?
- **Options:**
  - **Option A — In-process `Tier1ModelService` default behind a `Tier1Scorer` protocol (with optional HTTP client adapter if `ACRAS_TIER1_URL` is configured).** Runs cleanly in a single process locally and in `TestClient` CI without launching a second port, preserves sub-5ms Tier 1+2 latency, and leaves `src/tier1_ml/app.py` and `Dockerfile` unchanged as an independent lean container.
  - **Option B — Mandatory HTTP POST to `src/tier1_ml/app.py` (`/predict`) for every Phase 6 assessment.** Exercises the Tier 1 network boundary on every click, but forces two-process/two-container orchestration for local usage and test harnesses and adds localhost HTTP overhead/failure modes.
- **Trade-offs:** Option A minimizes local operational friction and test complexity while leaving the door open for multi-container deployment via `ACRAS_TIER1_URL`; Option B exercises the Tier 1 HTTP endpoint natively at the cost of always running two processes.
- **Recommendation:** **Option A.** Add a small integration test verifying the optional HTTP adapter against `src.tier1_ml.app` `TestClient` so both paths stay verified without requiring two live servers.
- **Approval:** **Human approval required** (service boundary and deployment topology).
- **Decision Status:** **✅ Approved** — Batch 1.
- **Consequences:** `src/tier1_ml/` and `Dockerfile` remain untouched and lean (zero MLflow, zero Tier 3/UI deps). Local/CI Phase 6 execution works in a single process.

---

### D6-02 — Reconstructible `AuditRecord` Envelope & Report Reconstruction Contract

#### Question
What data contract must be persisted per run so any completed `Tier3Report` (including exact `markdown`) and all inputs, calculations, versions, and escalation decisions are deterministically reconstructible from stored trace logs alone without re-running the pipeline?

#### Context
Our audit confirmed `src/agents/orchestration/trace.py::Tier3Trace` does not store `EvidenceBundle` inputs (`company_id`, `raw_features`, `accounting_profile`, `pd`, `credit_rating`, `pd_band`, `financial_ratios`, `provenance`, `synthetic_assumptions`, Tier 3 fields), model/config/prompt versions, or run timestamps. `build_report(...)` in `src/agents/orchestration/report.py` cannot execute from `Tier3Trace` alone. Meanwhile, mutating `Tier3Trace` with wall-clock timestamps or Tier 1/2 payloads would churn Phase 4's verified frozen schema and determinism assertions.

#### Governing Requirements / Invariants
PRD FR9 & Auditability NFR; Roadmap Phase 6 Exit Criterion; INV-1, INV-2; `system_design.md` ADR-002/014/016/027; `tier1_calibration_disclosure.md`.

#### Options
- **Option A — Introduce an immutable, schema-versioned `AuditRecord` Pydantic envelope (`extra="forbid", frozen=True`, `audit_schema_version="1.0"`) wrapping:**
  1. `run_id` + UTC ISO timestamp `created_at` + execution mode (`live` | `offline_replay`);
  2. `bundle`: validated `EvidenceBundle` (v2);
  3. `trace`: unmodified `Tier3Trace` (from `src/agents/orchestration/trace.py`);
  4. `versions`: typed `VersionManifest` capturing Tier 1 (`model_family`, `calibration_method`, `model_version`, bundle `brier_score`/`roc_auc`, disclosed CV Brier `0.022884` & selection-optimistic caveat), Tier 2 (`SimulationConfig` snapshot), and Tier 3 (`PROMPT_VERSION`, prompt SHA-256 digest, `Tier3Config.calibration`, `divergence_threshold`, `tier1_confidence_threshold`, `tier1_confidence_proxy`, `primary`/`fallback` provider & model pins);
  5. `report_sha256`: SHA-256 digest of the deterministic `Tier3Report.markdown` when `status != "incomplete"` (`None` when `incomplete`), **without** storing a second unverified prose copy as the truth source — reconstruction calls deterministic `build_report(record.bundle, record.trace.divergence_inputs, EscalationResult(...), ...)` from `record` alone and verifies the SHA-256 matches!
- **Option B — Extend `Tier3Trace` directly to embed `EvidenceBundle`, timestamps, and version metadata.**
  - Modifies Phase 4's verified `Tier3Trace` contract, mixes deterministic Phase 4 trace unit tests with wall-clock timestamps, and couples Tier 3's internal trace model to Tier 1/2 version metadata.
- **Option C — Store only rendered `Tier3Report.markdown` alongside `Tier3Trace`.**
  - Fails auditability and reconstruction rigor: loses `accounting_profile`, `raw_features`, `financial_ratios`, `pd_band`, and `provenance`, and merely reads back static prose instead of proving structural reconstruction from trace + evidence data.

#### Trade-offs
Option A keeps `EvidenceBundle` v2 and `Tier3Trace` 100% untouched, makes reconstruction **provable** (re-running `build_report` from stored structured `bundle` + `trace` and checking `report_sha256` detects both missing inputs and tampering), and preserves zero retention of raw LLM prompts, raw completion text, or API credentials.

#### Recommendation
**Option A.**

#### Approval
**Human approval required** (canonical audit contract).

#### Decision Status
**✅ Approved** — Batch 1.

#### Consequences
Phase 4 `Tier3Trace` and `EvidenceBundle` v2 stay backward-compatible; every persisted run carries complete input, calculation, version, and provider-event lineage, and `incomplete` runs cleanly persist with `report_sha256=None` (`report=None`).

---

### D6-03 — Durable Audit Storage Backend & Immutability Policy

#### Question
What storage mechanism should persist `AuditRecord` envelopes (and optional review metadata) for Phase 6, balancing zero-infrastructure simplicity, indexed queryability, concurrency safety, and audit integrity?

#### Context
Currently, no durable trace persistence exists (`Tier3Trace` is in-memory; `logs/logs.log` is a flat rotating log). ACRAS targets single-instance demo/portfolio deployment with no external managed database or multi-tenant infrastructure (`blueprint.md` §7, `scoping_doc.md` §9).

#### Governing Requirements / Invariants
PRD FR9 & NFR Auditability; Roadmap Phase 6; `blueprint.md` §7 (single-instance, minimal dependencies); INV-2, INV-9, INV-10.

#### Options
- **Option A — Python stdlib `sqlite3` (WAL mode) with an append-only `audit_runs` table (`run_id` PK, indexed `correlation_id`, `company_id`, `created_at`, `status`, `human_review_required`, `execution_mode`, canonical JSON `audit_record_json`, `record_sha256`) and strict immutability guardrails (no `UPDATE`/`DELETE` methods on `audit_runs`, SQLite `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, SHA-256 verification on read).**
- **Option B — Append-only JSON files (`<run_id>.json`) or `.jsonl` log files on disk.**
- **Option C — External PostgreSQL service in Docker Compose + ORM/migrations.**

#### Trade-offs
- Option C introduces an external DB container, credential/port management, and migration tooling unwarranted for single-instance demo scale.
- Option B requires zero DB engine, but filtering/sorting the escalation queue (`status IN ('escalate', 'incomplete')`, pagination by `created_at`/`company_id`) degrades to full directory/file scans and introduces manual file-locking edge cases on Windows.
- Option A uses **zero new dependencies** (`sqlite3` is in Python 3.12 stdlib), guarantees ACID writes and indexed queue queries, enforces database-level append-only immutability on `audit_runs` via triggers + SHA-256 verification, and still lets API/CLI export the exact canonical `AuditRecord` JSON per run.

#### Recommendation
**Option A.** Configure the SQLite path in `params.yaml` (or environment/app setting defaulting to an untracked runtime path such as `artifacts/audit/acras_audit.db` gitignored, with `tmp_path` used in all tests).

#### Approval
**Human approval required** (durable storage model and runtime artifact path).

#### Decision Status
**✅ Approved** — Batch 1.

#### Consequences
Zero third-party DB dependency; fast escalation-queue queries; verifiable tamper detection on trace reconstruction; easy single-file backup/inspection.

---

#### D6-03a — Nested Decision: Escalation Surfacing Scope (Read-Only View vs. Separate Human Disposition Log)

- **Parent Decision:** `D6-03` (inherits immutable `audit_runs`, INV-9 mandatory HITL routing, INV-10 no auto-approval, PRD no production auth).
- **Traceability & Materiality:** Independently material because it decides whether the Phase 6 UI/API has **any** write state after an assessment completes, or strictly reads immutable `AuditRecord`s.
- **Question:** Should Phase 6 surface escalation state purely read-only (`status`, `reasons`, `human_review_required` banners + escalation filter queue), or also let a Risk Manager record an optional human disposition note (`approved_by_human` / `declined_by_human` / `needs_more_info` + rationale) stored in a separate append-only table?
- **Options:**
  - **Option 1 — Read-only escalation surfacing only:** Dashboard provides an Escalation Queue filter (`escalate` / `incomplete`), prominent status badges, exact `EscalationReason` codes, and an explicit INV-10 human-authority notice, with zero post-run write endpoints.
  - **Option 2 — Immutable AI `audit_runs` + separate append-only `human_reviews` table (unauthenticated demo reviewer name, explicit decision + note, timestamp).** Allows Rodrigo/Ana to log a human review disposition on flagged files while keeping `audit_runs` untouched and clearly labeling the disposition as human-entered (never AI approval).
- **Trade-offs:** Option 1 is strictly minimal, matches the Roadmap phrasing (*"escalation-state surfacing"*), avoids unauthenticated write endpoints, and leaves zero ambiguity about auth scope. Option 2 visually completes the HITL workflow loop in a live demo, at the cost of one extra table/endpoint and unauthenticated reviewer-name attribution (requiring an explicit "demo-only, no production auth" notice).
- **Recommendation:** **Option 1** as the lean Phase 6 default (preserving minimal scope and avoiding unauthenticated review writes), unless the owner explicitly prefers Option 2 for interactive demo walkthroughs.
- **Approval:** **Human approval required** (UI/API write surface).
- **Decision Status:** **✅ Approved** — Batch 1.
- **Consequences:** Under Option 1, the database has one immutable `audit_runs` table and zero post-run mutation paths; under Option 2, `human_reviews` is strictly append-only and isolated from `audit_runs`.

---

### D6-04 — Assessment API & Dashboard Framework and Packaging Boundary

#### Question
Which framework should implement the Phase 6 Assessment API and Risk Manager Dashboard (resolving `system_design.md` §4's deferred Streamlit vs. FastAPI+HTML choice), and how must it respect the lean Tier 1 serving image (ADR-010 / ADR-022)?

#### Context
`system_design.md` §4 explicitly deferred *Streamlit vs. lightweight FastAPI+HTML* to Phase 6. PRD FR1 requires structured profile submission *"via API and dashboard"*. Currently `pyproject.toml` already includes `fastapi>=0.115,<1` and `uvicorn[standard]>=0.30,<1`, while `streamlit` and `jinja2` are not installed. `Dockerfile` builds the lean Tier 1 service (`--no-default-groups`, verified by `tests/integration/test_container.py`).

#### Governing Requirements / Invariants
PRD FR1; `system_design.md` §4, ADR-010, ADR-022; `blueprint.md` §4 (Dashboard = presentation only, no decision authority) & §7; Roadmap de-scope lever.

#### Options
- **Option A — Unified FastAPI JSON API + Lightweight Server-Rendered HTML UI (`Jinja2` templates + clean semantic CSS / minimal progressive JS):**
  - One ASGI app exposes both the JSON REST API (`POST /api/v1/assessments`, `GET /api/v1/runs`, `GET /api/v1/runs/{run_id}`, `GET /api/v1/runs/{run_id}/trace`, `GET /api/v1/runs/{run_id}/reconstruct`) and clean HTML views (Profile Submission, Report & Persona Verdict View, Escalation Queue, Trace & Reconstruction Inspector).
  - Adds only `jinja2` (plus `python-multipart` if HTML form posts are used instead of JSON fetch) in a `[dependency-groups] dashboard` or `tier3` group; zero heavyweight JS toolchain or second UI server.
  - Tested end-to-end (JSON + HTML + reconstruction + XSS escaping) in milliseconds with FastAPI `TestClient`.
- **Option B — FastAPI JSON API Backend + Separate Streamlit Dashboard Frontend:**
  - FastAPI serves the JSON API; a separate `streamlit` app consumes the API (or shared service) to render interactive widgets, metrics, and charts.
  - Adds `streamlit` (+ transitive dependencies) into a separate `[dependency-groups] dashboard` group, requires running two processes (`uvicorn` + `streamlit run`) locally/in `docker-compose.yaml`, and uses `streamlit.testing.v1.AppTest` separately from FastAPI `TestClient`.
- **Option C — Streamlit-only app with no Assessment/Audit REST API.**
  - *Rejected:* fails PRD FR1 ("via API and dashboard") for end-to-end assessment and audit endpoints.

#### Packaging Boundary (Fixed across Options A & B under ADR-010 / ADR-022)
The existing `Dockerfile` (lean Tier 1 ML service, `--no-default-groups`) **must remain untouched** so `tests/integration/test_container.py` continues proving zero MLflow/training/Tier 3 bloat. Phase 6 runs via `uv run` (or an optional separate compose target / `Dockerfile.app` only if containerizing the dashboard is requested in Phase 7).

#### Trade-offs
Option A has the lowest dependency footprint, single-process operation (`main.py` / `uvicorn`), native API + UI co-location, fast `TestClient` CI tests, and trivial degradation if UI polish is cut under the Roadmap de-scope lever. Option B delivers faster chart/layout richness out of the box if Streamlit's interactive component style is specifically wanted, at the cost of two processes and a heavier dependency tree.

#### Recommendation
**Option A (Unified FastAPI JSON API + Jinja2 HTML UI)** for minimal complexity, deterministic CI testability, and single-process simplicity. Choose Option B only if the owner specifically prefers Streamlit UI aesthetics over single-process footprint.

#### Approval
**Human approval required** (deferred architectural decision in `system_design.md` §4 and minor dependency addition).

#### Decision Status
**✅ Approved** — Batch 2.

#### Consequences
`pyproject.toml` adds only the approved UI dependency in a non-serving dependency group (excluded from `--no-default-groups` Tier 1 Docker build); `Tier 1` container stays unchanged; dashboard layer holds zero business/scoring logic.

---

### D6-05 — Execution Modes & Gate 4 / Calibration Governance Disclosures

#### Question
How should the API and dashboard handle live LLM execution vs. offline/credential-free runs, and how must Phase 5's unpassed Gate 4 and Tier 1's A-04 calibration limitation be represented?

#### Context
Phase 5 closed with **Gate 4 not passed** (`tier3-prompts-v2` on `tier3-golden-v3` achieved `5/7` detection paced, fallback on `14/20`; free-tier Gemini quota rate-limits bursts and Groq `openai/gpt-oss-20b` intermittently returns empty content at `1024` tokens). Tier 3 config carries `calibration: "provisional-phase5"`. Tier 1 retains its frozen model under A-04 (`CV Brier 0.022884` conservative vs `0.020766` test optimistic). Furthermore, reviewers and CI often run without `GEMINI_API_KEY` or `GROQ_API_KEY`.

#### Governing Requirements / Invariants
PRD FR1/FR8/FR10; INV-6, INV-9, INV-10; `phase_5/stages_evidence.md` Gate 8 entry conditions; `tier1_calibration_disclosure.md` (A-04).

#### Options
- **Option A — Explicit Dual Execution Mode (`live_gateway` vs. `offline_replay`) + Mandatory Governance Disclosures:**
  - Every run records `execution_mode` explicitly (`live_gateway`: executes real `GatewayService` calls when keys exist, failing closed with `incomplete` / `CONFIG_OR_AUTH_ERROR` or provider outage if unavailable; `offline_replay`: executes real deterministic Tier 1 + Tier 2 calculations and replays recorded/scripted persona verdicts through real convergence, report, and audit persistence, **explicitly badged** `OFFLINE REPLAY — NOT LIVE LLM INFERENCE` in UI and `AuditRecord`).
  - Both UI and `AuditRecord.versions` prominently display: (1) Tier 1 conservative CV Brier `0.022884` alongside bundle metrics (A-04), (2) Tier 3 `provisional-phase5` / `Gate 4 not passed` status, and (3) INV-10 *"Decision support only — no loan auto-approval"*.
- **Option B — Live-gateway-only execution.**
  - Blocks interactive demonstration and E2E UI verification whenever free-tier API keys are absent or rate-limited.
- **Option C — Offline-only replay dashboard.**
  - Fails live end-to-end underwriting assessment (PRD FR1–FR8, User Story turnaround).

#### Trade-offs
Option A enables reliable offline demonstration/testing without ever disguising deterministic replay as live LLM inference, while honestly surfacing Phase 5 governance boundaries to Rodrigo/Ana.

#### Recommendation
**Option A.**

#### Approval
**Human approval required** (operational modes and governance disclosures).

#### Decision Status
**✅ Approved** — Batch 2.

#### Consequences
Offline mode never masquerades as live inference; `live_gateway` routes strictly through `GatewayService` (INV-6); every report and `AuditRecord` preserves honest A-04 and Gate 4 provenance.

---

#### D6-05a — Nested Decision: Live Single-Case Execution Pacing (Unresolved Pending Bounded Qualification)

- **Parent Decision:** `D6-05` (inherits INV-6, `Tier3Config` `60s` / `$0.05` / `6`-call per-case bounds, `params.yaml` gateway pins).
- **Traceability & Materiality:** Independently material because Phase 4 Stage 0 verified `run_tier3` executes the three persona calls concurrently (`graph.invoke`), whereas Phase 5 Stage 4 (`stages_evidence.md`) showed `3`-call bursts triggered Gemini `429` → Groq `gpt-oss-20b` intermittent empty-content failures during 20-case sweeps, and `--call-delay-s 15` consumed `30s` of the `60s` case bound. Single isolated interactive requests (`1` case = `3` calls) have not been measured since the `343d2de` route-label fix.
- **Question:** For an interactive single-case `live_gateway` assessment in Phase 6, should Tier 3 execute with default concurrent fan-out (`call_delay_s=0`) or light serialized pacing (`call_delay_s > 0`, e.g., `2–5s`)?
- **Options:**
  - **Option 1 — Keep default concurrent fan-out (`graph.invoke`, `call_delay_s=0`) unchanged.** Lowest latency when Gemini accepts 3 concurrent calls; risks triggering fallback if free-tier RPM/concurrency limits trip.
  - **Option 2 — Serialize interactive live calls with a small configurable delay (e.g., `call_delay_s=3–5s` via a gateway wrapper, leaving `graph.py` bounds intact).** Reduces burst pressure inside the `60s` ceiling; adds `6–10s` latency.
  - **Option 3 — Unresolved pending a bounded single-case qualification test:** Run **at most 2 single-case live assessments** (1 concurrent, 1 serialized with e.g. `3s` gap; `≤ 6` gateway calls per case, `≤ $0.05` aggregate hard stop, sanitized metadata only) against current `GEMINI_API_KEY` / `GROQ_API_KEY`, observe latency, fallback rate, and completion (`success`/`escalate` vs `incomplete`), then select Option 1 or Option 2 on evidence.
- **Trade-offs:** Choosing Option 1 or Option 2 without testing guesses whether a single `3`-call request hits free-tier burst throttling. Option 3 costs pennies (`< $0.01` expected) and replaces guesswork with current measured evidence before setting the UI default.
- **Recommendation:** **Option 3 (Unresolved pending bounded 2-case live check).** Authorize the 2-case / `$0.05` check in Batch 2; if live keys are unavailable at test time, default conservatively to Option 1 (no `graph.py` change) with an optional configurable `call_delay_s` setting in `Tier3Config` or UI runtime config.
- **Approval:** **Human approval required** (authorizing bounded live provider check and final pacing default).
- **Decision Status:** **✅ Approved (Option 3)** — Batch 2: the bounded 2-case / `≤ $0.05` live check is authorized; the final pacing default (Option 1 vs. Option 2) remains **Unresolved pending that evidence**.
- **Consequences:** No unauthorized live provider calls occur before Batch 2 approval; `run_tier3`'s `60s` / `6`-call / `$0.05` bounds remain unchanged.

#### D6-05a — Observed Evidence (Stage 7, 2026-12-14)

| Check | Result |
| --- | --- |
| Authorized 2-case live check | **Not run — `GEMINI_API_KEY`, `GOOGLE_API_KEY`, and `GROQ_API_KEY` are unset in the execution environment.** No live provider call or spend occurred; `≤ $0.05` cap unused. |
| `Tier3Config.call_delay_s` | Bounded `0.0–5.0`, **default `0.0` retained** per the approved "keys unavailable" instruction. `params.yaml` sets `0.0`. |
| Pacing mechanism | `PacedGatewayCompleter` sleeps only *between* subsequent live completions; `graph.py` `60s` / `6`-call / `$0.05` caps untouched. `offline_replay` is never paced. |
| Observed pacing behavior | Wrapper test asserts delays `[1.5, 1.5]` across 3 calls; out-of-range delay (`> 5.0`) is rejected at both config and wrapper boundaries. |
| Limitation | Live interactive latency, fallback rate, and completion under free-tier load remain **unmeasured**. The conservative concurrent default stands; no evidence supports changing it. |

**Resolution:** `D6-05a` is **Resolved on 2026-12-14 as Option 1 (no pacing) with the limitation recorded** — the bounded check could not run without provider keys. Re-running the check requires owner-provided keys and would be the only basis for a non-zero default.

---

### D6-06 — Hermetic Verification Boundary, Security Controls & De-Scope Trigger

#### Question
How must Phase 6 enforce security boundaries, hermetic CI test coverage, and the Roadmap schedule de-scope lever?

#### Context
Untrusted inputs enter via the Phase 6 API and HTML/UI forms (`company_id`, numeric features, `covenant_flags`, rendered persona `rationale` and `limitations`). CI executes without provider API keys, DVC remote, or production auth, and enforces Ruff, Pyright, `< 1,000`-line module size, and `≥ 70%` coverage (`pyproject.toml`).

#### Governing Requirements / Invariants
INV-1, INV-2, INV-6, INV-9, INV-10; `blueprint.md` §§8–10 (untrusted inputs, zero secrets in logs/artifacts, bounded execution, testing gates); `implementation_roadmap.md` de-scope lever; `pyproject.toml` quality gates.

#### Options
- **Option A — Enforce hermetic offline verification + strict boundary sanitization + decoupled UI de-scope:**
  - All unit/integration tests use checked-in sample `94`-feature profiles, temporary SQLite (`tmp_path`), fake/scripted gateways, and FastAPI `TestClient` (`0` skips in CI).
  - Security/integrity controls: HTML auto-escaping (mitigating stored/reflected XSS from `company_id`, `covenant_flags`, or LLM `rationale`/`limitations`), strict Pydantic validation (`extra="forbid"`, finite checks), parameterized SQLite queries only, SHA-256 verification on trace read, zero raw prompt/completion/API-key persistence, and tests proving no path emits loan approval or alters Tier 1/2 numbers via Tier 3 output.
  - Preserve Roadmap de-scope: `P6-01` exposes a runnable CLI/Python reconstruction and assessment path independently of `P6-02` UI polish.
- **Option B — Depend on live provider keys, DVC dataset pulls, or unescaped UI rendering in CI.**
  - Non-viable: violates CI hermeticity, security boundaries, and Phase 3–5 established gates.

#### Recommendation
**Option A.**

#### Approval
> No approval required — only one viable option exists under the applicable constraints.

#### Decision Status
**✅ Acknowledged** — Batch 3 (record-only; no approval required).

#### Consequences
`P6-01` and `P6-02` specs must include adversarial boundary tests (malformed payloads, NaN/Inf, XSS payloads in string fields, tampered SQLite trace SHA-256 detection, incomplete → no report, zero secrets logged) alongside reconstruction tests.

---

## 7. What Happens After Approval

Once the owner approves Batches 1–2 (and acknowledges Batch 3):

1. **Record approvals & dates** in §5 and §6 (`Approved <date>`), keeping rejected options and trade-off text intact. If `D6-05a` Option 3 is approved, execute the bounded 2-case live check (`≤ $0.05`) and record its result in `D6-05a`.
2. **Assess ADR threshold:** Evaluate whether any approved choice (`D6-02` `AuditRecord` / `D6-03` SQLite / `D6-04` Dashboard framework) meets all three ADR gates (hard to reverse, surprising without context, real trade-off between viable alternatives) — assign no ADR number and create no decorative ADR before approval.
3. **Draft concise SDD packages** under `reports/docs/phases/phase_6/`:
   - `001-e2e-audit-persistence/` (`spec.md` → owner approval → `plan.md` → `tasks.md`)
   - `002-risk-dashboard-api/` (`spec.md` → owner approval → `plan.md` → `tasks.md`)
   Each spec keeps only the detail strictly necessary for contracts, edge cases, failure/security behavior, and acceptance criteria.
4. **Create `execution_plan.md`** for Phase 6 with sequential stages, explicit gates, and selective falsification (e.g., corrupting stored `AuditRecord` SHA-256 or omitting `bundle` to verify fail-closed reconstruction; injecting `v2` drop in Tier 2 or XSS string in `rationale`), obtaining separate stage authorization before writing production code.
5. **Material deviation rule:** Any change to invariants, Tier 1/2 deterministic semantics, `EvidenceBundle` v2 schema compatibility, provider/model pins, or approved scope stops execution and returns through the formal decision/change-management review process.

*Approval of decisions in this document authorizes SDD drafting and (if selected in `D6-05a`) the bounded 2-case live check only — not production implementation or unrelated refactoring.*

---

## 8. Post-Implementation Review & Remediation

Complete with observed evidence after Phase 6 implementation and independent verification. Do not mark a row `Verified` based solely on planned designs or passing unit mocks where integration/reconstruction evidence is required.

| Item | Expectation | Actual | Finding | Severity | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| End-to-end Tier 1→2→3 wiring (`D6-01`, `D6-01a`) | Dual-block profile runs Tier 1 → Tier 2 `v2` → Tier 3 without dropping `v2` fields or breaking `v1` tests; no fake `94↔11` mapping. | Stage 8 focused rerun (84 passed) plus full suite (656 passed). `test_v2_pipeline_preserves_all_fields`, `test_v2_pipeline_preserves_none_tier3_fields`, `test_v1_pipeline_still_drops_v2_fields`, `test_in_process_and_http_scorers_match`, and `test_success_persists_and_reconstructs_byte_identical` pass; `v1` Tier 2 tests unchanged. | No defect found; A-01 mapping rejection enforced by the `AssessmentRequest` validator. | None | — | Verified |
| Trace persistence & report reconstruction (`D6-02`, `D6-03`) | Immutable `AuditRecord` stored in SQLite; completed `Tier3Report` + byte-identical `markdown` reconstruct solely from stored trace record without re-running tiers; tamper/missing-field fails closed. | `test_success_persists_and_reconstructs_byte_identical`, `test_version_manifest_pins_metrics_prompts_and_providers`, `test_divergent_verdicts_escalate_with_report`, `test_gateway_failure_is_incomplete_without_report`; store tests for `UPDATE`/`DELETE` trigger aborts, tampered JSON/digest, non-canonical JSON, malformed JSON, and indexed-column mismatch. | No defect found; reconstruction proves structure, not a stored prose copy. | None | — | Verified |
| API, Dashboard & Escalation surfacing (`D6-03a`, `D6-04`) | Structured profile input via API and UI; ratios, bands, verdicts, `limitations`, `escalate`/`incomplete` queue & reasons rendered; `TestClient` suite green. | Dashboard suites 54 passed at Stage 7 (96.49% on `src/dashboard`); Stage 8 focused set 84 passed including API/security/replay. Escalation queue and status filters covered by `test_dashboard_views.py`/`test_dashboard_api.py`. | No defect found. `covenant_flags` is not rendered; templates auto-escape and contain no `|safe` (AC-8). | None | — | Verified |
| Execution modes & Governance disclosures (`D6-05`, `D6-05a`) | `live_gateway` and `offline_replay` clearly isolated and badged; A-04 CV Brier (`0.022884`), Gate 4 `not passed`, and INV-10 notices visible; `D6-05a` pacing evidence recorded. | `tests/unit/test_dashboard_replay.py` (19 tests) covers preset-only replay, mode isolation, `live` without keys → `201 incomplete` with `config_or_auth_error`, and pacing bounds; views/API assert the replay badge and all three disclosures. `D6-05a` recorded in §6 as Option 1 (`call_delay_s=0.0`). | Live pacing/latency under free-tier load remains unmeasured because no provider keys were available. | Low (accepted) | Owner accepted 2026-12-14; re-run only if keys are provided. No default change without that evidence. | Verified with accepted residual |
| Security, Invariants & Container Boundary (`D6-06`) | INV-1/2/6/9/10 preserved; HTML escaping, parameterized SQL, zero secrets/raw prompts persisted; lean Tier 1 `Dockerfile` and `test_container.py` untouched. | `test_container.py`: 3 passed with the local daemon running (previously skipped); `docker run … python -c "import jinja2"` and `"import dashboard"` both raise `ModuleNotFoundError` in `acras-tier1:stage7`; `git diff -- Dockerfile tests/integration/test_container.py` empty. `test_company_id_and_rationale_are_escaped`, `test_templates_never_mark_untrusted_text_safe`, `test_html_and_api_do_not_emit_secret_markers`, `test_record_has_no_raw_prompt_or_completion_fields` pass; store queries are parameterized. | No defect found; lean image boundary confirmed by direct import probes, not only by the existing MLflow check. | None | — | Verified |
| Quality Gates & Docs Reconciliation | `ruff check .`, `pyright`, `check_module_size.py`, full `pytest` (`≥70%` coverage) pass in CI; `system_design.md` §2/§4 and Phase 6 records updated. | `uv run pytest --cov=src`: **656 passed, 2 skipped, 90.24%** (153.50 s); `uv run ruff check .`: all checks passed; `uv run pyright`: 0 errors; `check_module_size.py`: PASS. `system_design.md` §2 Phase 6 row updated, ADR-035/ADR-036 added, §4 notes reconciled; this PIR and `stages_evidence.md` §Stage 8 updated. | No defect found. Skips are the opt-in live smoke and one pre-existing doc-label test. | None | — | Verified |

---

## 9. Phase Closure

Phase 6 cannot close until all of the following are verified:

- [x] All approval-required decisions (`D6-01`…`D6-05a`) have a recorded final status.
- [x] All Phase 6 implementation stages have passed their gates (`execution_plan.md` & `stages_evidence.md`).
- [x] Phase 6 exit criterion proved with observable evidence: completed reports reconstruct identically from stored trace records alone without re-running Tier 1, Tier 2, or Tier 3.
- [x] Full suite, Ruff, Pyright, module-size check, and Tier 1 lean container tests pass with honest reporting of any skips or residuals (656 passed, 2 skipped, 90.24% coverage; container 3 passed; residual `D6-05a` limitation accepted).
- [x] Any material deviations or PIR findings are remediated or explicitly accepted by the owner.
- [x] Any ADR meeting the three-gate threshold is consolidated into `reports/docs/architecture/system_design.md` §3, §2 status updated, and resolved §4 notes cleared (ADR-035, ADR-036; `D6-04` assessed and did not qualify).
- [x] Phase 7 entry conditions are documented (done — `execution_plan.md` Stage 8) and owner sign-off is recorded (owner signed off Phase 6 on 2026-12-14).

**Phase Lifecycle State:** `Decided` → `Implemented` → `Verified` → `Signed Off`. Current state: **`Signed Off` (2026-12-14) — all stages, PIR, ADRs, validation, and owner sign-off complete.**

---

## References

- [Standing Invariants](../../../../invariants.md)
- [Product Requirements Document (PRD)](../../grounding/prd.md)
- [Scoping Document](../../grounding/scoping_doc.md)
- [User Story & Problem Framing](../../grounding/user_story.md)
- [Implementation Roadmap](../../implementation_roadmap.md)
- [Architecture & Engineering Blueprint](../../architecture/blueprint.md)
- [System Design & ADR Ledger](../../architecture/system_design.md)
- [Tier 3 Persona Architecture](../../architecture/tier3_persona_architecture.md)
- [Capability Profile Gates](../../evaluations/capability_profile_gates.md)
- [Tier 1 Calibration Disclosure](../../evaluations/tier1_calibration_disclosure.md)
- [Challenges & Solutions Guide](../../runbooks/challenges_and_solutions_guide.md)
- [Wave A Return Package (A-01…A-07)](../pre-phase_4_remediation/wave_a_return.md)
- [Phase 4 Stage Evidence](../phase_4/stages_evidence.md)
- [Phase 5 Stage Evidence](../phase_5/stages_evidence.md)
