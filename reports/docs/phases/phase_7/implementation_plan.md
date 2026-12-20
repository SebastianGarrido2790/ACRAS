# Phase 7 — Integration & Documentation Close-Out · Implementation Plan & Decisions

**Status:** Batch 1 fully approved — **D7-01 (Option A), D7-01a (N/A), D7-02 (Option 1), and D7-03 (Option A) approved**. Batch 2 acknowledged — **D7-04 acknowledged**. All decisions resolved; Phase 7 implementation is authorized to begin.
**Planning baseline:** 2026-12-14 (Phase 6 signed off with owner approval).

---

## Purpose

This living document answers: **"Before touching anything, what must we decide about Phase 7, and why?"**

It bridges the Roadmap's close-out objective, the Scoping Document's Definition of Done, the Blueprint's acceptance criteria, and the verified current state of the system at Phase 6 close into the minimum decisions required to deliver Phase 7 cleanly.

Every decision is rooted in a verified gap, an open architectural question carried forward from an earlier phase, or a documentation/deployment boundary that has not yet been resolved. It is not a close-out checklist or a re-narration of what prior phases built.

---

## 1. Phase Context

| Item | Phase 7 Record |
| --- | --- |
| **Phase ID & Name** | Phase 7 — Integration & Documentation Close-Out |
| **Phase Objective** | Demonstrate that every Blueprint acceptance criterion and Scoping Document Definition of Done condition is met by the integrated system, then close out the documentation set so the repository is portfolio-ready and self-navigable by a new reader. |
| **Applicable Requirements** | Scoping Document §4 Definition of Done: all three tiers running end-to-end; golden/adversarial evaluation passing its thresholds; GX data-contract gate provably blocking bad data; circuit-breaker and fallback demonstrated; documentation and code published. Blueprint §11 Acceptance Criteria: boundary integrity; single channel; contract enforcement; promotion gates; resilience; bounded execution; deterministic reconciliation; human boundary; auditability; quality gates. PRD FR1–FR13 (all tiers). |
| **Relevant Invariants** | INV-1 through INV-10 — none change in Phase 7. Phase 7 verifies they hold under integration; it does not add, remove, or modify any invariant. |
| **Applicable Existing ADRs** | All accepted ADRs (ADR-001 through ADR-036). Phase 7 may consolidate any new ADR-worthy decision discovered during acceptance testing; it does not rewrite existing ones. |
| **Relevant Constraints** | Solo-builder bandwidth; no real borrower PII; no production multi-tenant auth; lean Tier 1 container boundary preserved (ADR-010 / ADR-022); Gate 4 remains not passed; `D6-05a` live-pacing qualification unmeasured; no provider keys committed; `main` unprotected; DVC clean-clone unverified. |
| **Phase Entry Conditions** | Phase 6 signed off 2026-12-14. All prior-phase residuals carried forward are recorded in §2. Owner has approved the decisions in §5 before any work begins. |
| **Phase Exit Criteria** | (1) All Blueprint §11 acceptance criteria demonstrated with observable evidence, not asserted. (2) All Scoping Document Definition of Done items satisfied. (3) Documentation set is complete, internally consistent, and matches the actual implemented system. (4) Full test suite green; Ruff, Pyright, module-size checks pass; coverage floor met. (5) Post-Implementation Review complete and signed off by owner. |
| **Upstream Dependencies** | Phases 0–6 (all complete). Specific carried-forward residuals: dashboard containerization (Phase 6 deferred); `D6-05a` live-pacing unmeasured; Gate 4 not passed; `main` unprotected. |
| **Downstream Dependents** | None — Phase 7 is the final phase. |

---

## 2. Current State Audit

Findings are based on direct read-only inspection of the repository at Phase 6 close (commit `3f8da5a`, HEAD after Stage 7 of Phase 6; Stage 8 updated docs only). No tests, provider calls, or CI runs were executed during this audit.

### 2.1 System Completeness

| Tier / Component | Implemented State | Phase 7 Implication |
| --- | --- | --- |
| **Tier 1 ML serving** (`src/tier1_ml/`) | `POST /predict`, `GET /health`; frozen XGBoost/isotonic bundle (`artifacts/promoted_model_bundle.joblib`); feature validation against 94 `CANONICAL_FEATURES`; lean Docker image with `python:3.12-slim`, non-root user. | Fully functional. Container integration tests pass (`3 passed` at Stage 8 when Docker daemon was available). No Phase 7 code change expected. |
| **Tier 2 Monte Carlo** (`src/tier2_simulation/`) | `run_simulation_pipeline` (v1) and `run_v2_simulation_pipeline` (v2 assembly path preserving `accounting_profile` and Tier 3 fields); Vasicek engine, ratio extractor, `SimulationConfig`. | Fully functional. The v2 path was verified in Phase 6. No Phase 7 code change expected. |
| **Tier 3 orchestration** (`src/agents/`) | `run_tier3` with bounded LangGraph fan-out, deterministic convergence, `Tier3Outcome`, `Tier3Report`, `Tier3Trace`; deterministic divergence (`0.50` provisional threshold); escalation; `build_report`. | Fully functional. Gate 4 not passed (no promotion-ready Tier 3 candidate from Phase 5). Phase 7 must demonstrate the happy path and engineered-divergence scenario with available means — offline replay or a live check subject to owner authorization. |
| **LLM gateway** (`src/gateway/`) | Gemini `gemini-2.5-flash` primary (15 s), Groq `openai/gpt-oss-20b` fallback (20 s); per-provider `pybreaker` (3 failures / 30 s / 1 probe); bounded primary → fallback; redacted provider events; zero same-provider retries. | Fully functional. Resilience (Blueprint AC-5) can be demonstrated with the existing deterministic mock-transport tests (110 tests). No Phase 7 code change expected unless the acceptance scenario requires a live run. |
| **Assessment orchestrator + audit layer** (`src/assessment/`) | `run_assessment`, `AuditRecord`, `VersionManifest`, `AuditStore` (SQLite WAL, SHA-256 triggers), `reconstruct_report`, CLI (`assess`/`list`/`reconstruct`), two sample presets. | Fully functional. 656 tests pass at 90.24% coverage. Byte-identical reconstruction verified. |
| **Dashboard** (`src/dashboard/`) | FastAPI + Jinja2 views; JSON API; escalation queue; `OfflineReplayGateway`; `live_gateway`/`offline_replay` mode dispatch; governance disclosures (A-04, Gate 4, INV-10); security headers + XSS-escaped output. | Fully functional. No standalone Docker image exists for the dashboard (deferred from Phase 6). `app = create_app()` module-level instance is the ASGI entrypoint (`src.dashboard.app:app`). |
| **Data pipeline / training** (`src/pipelines/`, `dvc.yaml`) | 3-stage DVC graph (`validate → train → evaluate_gate`); GX 1.21 data contract; MLflow tracking; promotion gate function. Local DVC remote (`../acras_dvc_remote`) is absent in clean checkouts; no `dvc.lock`. | GX gate non-mutation test passes in CI. Full `dvc repro` in CI is unverified (no remote, no `dvc.lock`). |
| **CI** (`.github/workflows/ci.yml`) | Three jobs: `quality` (Ruff, Pyright, module-size), `test` (pytest + offline gate controls), `docker` (image build + container integration tests). `main` is unprotected. | Jobs run but do not block merges. Phase 7 must decide whether to add branch protection — this is an external GitHub repository setting, not a code change. |

### 2.2 Documentation State

| Artifact | Current State | Phase 7 Gap |
| --- | --- | --- |
| `README.md` | Phases 5 and 6 still show `*Pending*`. Pydantic AI badge present (`pydantic-ai` absent from `pyproject.toml`). Architecture diagram includes `Data Scientist Agent` / `Financial Analyst Agent` boxes removed in Phase 4. | Stale — needs reconciliation with current system. |
| `reports/docs/architecture/system_design.md` | Updated through Phase 6 close (ADR-001 to ADR-036). | No gap; accurate. |
| `reports/docs/architecture/blueprint.md` | Pre-implementation contract. No divergence from actual system found during prior phases. | Needs a brief confirmation that it still matches the implemented system; update only if a discrepancy is found. |
| `reports/docs/runbooks/challenges_and_solutions_guide.md` | 10 entries, all `Status: Anticipated`. No entry updated to `Encountered & Resolved` despite several failure modes being observed and resolved during Phases 3–6 (e.g., HF fallback failure → Groq pivot, GX mutation, R-15, A-04). | Stale — several entries should be updated to `Encountered & Resolved` with evidence. |
| `reports/docs/grounding/tier1_calibration_disclosure.md` | Present. CV Brier `0.022884` / test Brier `0.020766`. | Accurate; no change needed unless a retraining decision is made (out of Phase 7 scope). |
| `reports/docs/implementation_roadmap.md` | Phases 0–6 show correct status; Phase 7 shows "Not started." Phase 6 date has a typo: `closed 2026-14-09` (should be `2026-12-14`). | Minor date correction; Phase 7 status update at close. |
| `reports/docs/runbooks/dvc_remote_exception.md`, `gemini_lifecycle_verification.md` | Present. | Existing — not examined in depth; confirm they are still accurate at close-out. |
| `docker-compose.yaml` | Empty file. | Either populate with the dashboard service definition or confirm it remains a placeholder. This is a deployment decision (D7-03). |
| `main.py` | Contains only a module docstring with no executable logic. | Either wire a runnable entry point or document its intended scope. This is a deployment decision (D7-03). |
| Operational runbook for running the system | Does not exist as a distinct document. | Required by the Definition of Done ("documentation published") and Blueprint §9 (observability, reliability, operational targets). |

### 2.3 Carried-Forward Residuals

| Residual | Source | Required Handling |
| --- | --- | --- |
| Gate 4 not passed | Phase 5 close | Must be disclosed prominently in close-out docs. No Phase 7 Tier 3 promotion without a separately authorized re-qualification. |
| `D6-05a` live-pacing unmeasured | Phase 6 close | Accepted Low-severity limitation; `call_delay_s=0.0` retained. Document in runbook. |
| DVC clean-clone unverified | Phase 5 close | The GX gate non-mutation test runs in CI. Full `dvc repro` from a clean clone remains unverified. Acceptable for a demo/portfolio deployment; must be stated honestly. |
| `main` unprotected | Phase 5 close | A GitHub repository setting, not a code artifact. Decision required (D7-02). |
| Dashboard not containerized | Phase 6 close | Decision required (D7-03). |

### 2.4 Blueprint Acceptance Criteria — Pre-Phase 7 Status

| Criterion | Evidence Available | Gap |
| --- | --- | --- |
| AC-1: Boundary integrity | Code structure + 656 passing tests (INV-1/INV-2 assertions). | No gap; evidence exists. |
| AC-2: Single channel | `EvidenceBundle` v2 is the sole inter-tier contract; `extra="forbid"`, `frozen=True`. | No gap. |
| AC-3: Contract enforcement | Schema validation, XSS falsification, tamper detection. | No gap. |
| AC-4: Promotion gates (both directions) | Tier 1: `test_promotion_gate.py`, `test_model_promotion.py`. Tier 3: `test_tier3_evaluation.py`, `tier3-golden-v3` scorecard (Gate 4 not passed — no promotion-ready candidate). | Tier 1 gate: demonstrated. Tier 3 gate mechanism: demonstrated. Tier 3 candidate: Gate 4 not passed — this must be disclosed, not hidden. |
| AC-5: Resilience | 110 deterministic mock-transport tests demonstrating breaker + fallback. | Evidence exists in test suite. No live demonstration is required unless owner decides otherwise. |
| AC-6: Bounded execution | `Tier3Config` bounds, `PacedGatewayCompleter` (0.0–5.0 s), per-case caps in `params.yaml`. | Bounds enforced in code; a live run demonstrating them has not been run (`D6-05a`). |
| AC-7: Deterministic reconciliation | Unit tests for divergence, escalation, `reconstruct_report` byte-identity. | No gap. |
| AC-8: Human boundary | No auto-approval path; INV-10 disclosures in UI and API; `incomplete`/`escalate` never resolve silently. | No gap. |
| AC-9: Auditability | `AuditRecord` + `VersionManifest` + `AuditStore` SHA-256 + byte-identical reconstruction. | No gap. |
| AC-10: Quality gates | 656 passed / 2 skipped / 90.24% coverage; Ruff/Pyright/module-size clean. | No gap. |

---

## 3. Phase Scope and Requirement Assessment

### 3.1 In-Scope

1. **End-to-end acceptance validation.** Run the two PRD acceptance scenarios (happy path; engineered-divergence HITL) through the integrated system using available means (offline replay presets or owner-authorized live check), producing observable evidence for each Blueprint acceptance criterion. AC-5 and AC-4 (Tier 3 gate mechanism) are already evidenced by existing tests; no additional live run is required for those unless the owner decides otherwise.

2. **Documentation close-out.** Reconcile `README.md`, update `implementation_roadmap.md`, update `challenges_and_solutions_guide.md` entries to `Encountered & Resolved` where warranted, confirm or update `blueprint.md`, and produce a minimal operational runbook covering how to run the system, how to replay offline, and what the known limitations are.

3. **Dashboard containerization decision.** Resolve whether a dashboard Docker image / `docker-compose.yaml` service definition is in scope for Phase 7 or explicitly deferred. This is a bounded, one-way structural decision (D7-03).

4. **Repository hygiene.** Decide on `main` branch protection (D7-02); reconcile `main.py` and `docker-compose.yaml` placeholders; correct the roadmap date typo.

5. **PIR and sign-off.** Post-Implementation Review comparing approved decisions, requirements, and exit criteria against observed evidence; phase sign-off.

### 3.2 Out of Scope

- Tier 1 model retraining, threshold changes, or a new promotion.
- Tier 3 prompt tuning, Gate 4 re-qualification, or any attempt to pass Gate 4 without separately authorized evidence.
- Production multi-tenant authentication, RBAC, live core-banking integration, distributed observability platforms, or portfolio-level stress testing.
- DVC remote provisioning or wiring full `dvc repro` into CI (the GX gate test covers INV-7; full pipeline CI is a separate effort).
- New feature development of any kind.

### 3.3 Requirement Qualifications and Open Questions

1. **Definition of Done — "golden/adversarial evaluation passing its thresholds."** The Tier 1 promotion gate passes (Brier = 0.020766 / AUC = 0.9595, both above thresholds). The Tier 3 divergence gate mechanism passes on `tier3-golden-v3` (7/7 detection, 0/13 false escalation at 0.50). Gate 4 (live Tier 3 candidate) is not passed. The Definition of Done item can be satisfied honestly with the offline scorecard evidence and a disclosed Gate 4 residual, without claiming a promotion-ready live candidate.

2. **Definition of Done — "circuit breaker and fallback demonstrated."** The 110 deterministic mock-transport tests in the existing suite already demonstrate this; no live outage simulation is required.

3. **Definition of Done — "documentation and code published."** This requires a readable, accurate README and an operational runbook — neither currently satisfies the bar. Specifically, the README's stale phase statuses, removed agent boxes in the diagram, and a Pydantic AI badge that doesn't match the installed stack all conflict with "code published" for a portfolio artifact.

4. **Acceptance scenario execution.** The two PRD scenarios can be demonstrated using the offline replay presets (`sme-manufacturing-stable` → happy path; `sme-retail-stressed` → divergence/HITL). This avoids provider cost while still running real Tier 1, Tier 2 v2, divergence, escalation, and report logic. If the owner wants a live run to verify provider behavior end-to-end, that requires a separate authorization (D7-01, nested under the acceptance scenario decision).

---

## 4. Candidate Feature Register

Phase 7 delivers two non-overlapping work packages. Neither involves new feature code — both are integration verification and documentation work. The SDD lifecycle does not apply; these are not feature specifications.

| Work Package | Scope | Requirement | Current Gap | Disposition |
| --- | --- | --- | --- | --- |
| **P7-01 — End-to-End Acceptance Validation** | Run the PRD acceptance scenarios (happy path; engineered-divergence HITL) using available means; produce observable evidence for each Blueprint AC-1 through AC-10; record results in stages evidence. | Scoping Doc §4 Definition of Done; Blueprint §11; Roadmap Phase 7 exit criteria. | AC-1 through AC-10 have prior-phase evidence but no single integrated acceptance run exists. Gate 4 not passed must be disclosed. | **Accepted.** No new SDD; executed as a validation stage within the execution plan. |
| **P7-02 — Documentation Close-Out & Repository Hygiene** | Reconcile `README.md`, update `implementation_roadmap.md`, update `challenges_and_solutions_guide.md`, produce operational runbook, confirm `blueprint.md`, resolve `docker-compose.yaml` and `main.py` placeholders, decide on branch protection, correct roadmap date typo. | Scoping Doc §4 Definition of Done ("documentation and code published"); Blueprint §9. | Multiple stale artifacts; no operational runbook; several placeholders. | **Accepted.** No new SDD. |

---

## 5. Decision Log Summary

| ID | Title | Approval Required | Status |
| --- | --- | --- | --- |
| **D7-01** | Acceptance Scenario Execution Mode | Yes | ✅ **Approved — Option A (offline replay only)** |
| ↳ **D7-01a** | Live Acceptance Run Authorization | Yes (nested under D7-01; only if Option B selected) | ✅ **N/A — Option B not selected** |
| **D7-02** | `main` Branch Protection Policy | Yes | ✅ **Approved — Option 1 (required status checks)** |
| **D7-03** | Dashboard Containerization Scope | Yes | ✅ **Approved — Option A (dashboard Dockerfile + docker-compose.yaml)** |
| **D7-04** | Operational Runbook Scope and Location | No — only one viable option given the existing documentation structure | ✅ **Acknowledged** |

### Recommended Approval Batches

| Batch | Decisions | Why This Order |
| --- | --- | --- |
| **Batch 1 — Acceptance and Deployment** | **D7-01, D7-01a, D7-02, D7-03** | These determine what gets built and what gets run before close-out work begins. |
| **Batch 2 — Record-Only** | **D7-04** | Governs documentation scope; no approval required, acknowledgment sufficient. |

---

## 6. Decisions

### D7-01 — Acceptance Scenario Execution Mode

**Question.** Should the two PRD acceptance scenarios (happy path; engineered-divergence HITL) be demonstrated using the checked-in offline replay presets, or should a live provider run be authorized?

**Context.** The offline replay presets (`sme-manufacturing-stable`, `sme-retail-stressed`) already exist as checked-in Phase 6 artifacts. Running them through `run_assessment` with `execution_mode=offline_replay` exercises real Tier 1 scoring, Tier 2 v2 assembly, real divergence/escalation/report logic, real `AuditRecord` persistence, and byte-identical reconstruction — only the LLM persona completions are scripted. This is enough to demonstrate AC-1 through AC-10 in a reproducible, cost-free, CI-compatible way. A live run would additionally exercise the gateway, circuit breaker, and actual Tier 3 persona generation against `tier3-prompts-v2`, but Gate 4 is not passed and free-tier rate limits caused failures in Phase 5 (`5/7` detection after 20 cases, fallback on 14/20).

**Governing requirements.** Scoping Doc §4 Definition of Done; Blueprint §11 AC-5 (resilience); PRD scenarios 1 and 2.

**Options.**

- **Option A — Offline replay only.** Run both presets through `run_assessment(..., execution_mode="offline_replay")` via the CLI and/or API, record the output evidence (run IDs, reconstruction verification, escalation status), and reference the existing 110 mock-transport resilience tests for AC-5.
- **Option B — Include a bounded live check.** In addition to Option A, run one or both presets with `execution_mode="live_gateway"` subject to an operator-supplied key, a spend cap (≤ $0.05, ≤ 6 gateway calls per case), and explicit awareness that Gate 4 is not passed and results are `incomplete`-likely without a promotion-ready candidate. The check is a demonstration of the live path, not a Gate 4 attempt.

**Trade-offs.**

| | Option A | Option B |
| --- | --- | --- |
| Provider keys required | No | Yes (operator-supplied at run time) |
| Rate-limit / cost risk | None | Present (documented in D6-05a) |
| Covers AC-5 (resilience) | Via existing test evidence | Via test evidence + partial live observation |
| Gate 4 risk | None | Discloses live path is not promotion-ready; `incomplete` likely |
| CI portability | Full | Partial — live step cannot run in CI without secrets |

**Recommendation.** **Option A for the baseline acceptance record.** The existing test suite already demonstrates each acceptance criterion with evidence. A live run adds real provider behavior observation but is likely to yield `incomplete` results (no promotion-ready candidate), which could be misleading in a close-out record if not carefully framed. If the owner wants live-path evidence recorded, Option B can be authorized as a supplemental check with the Gate 4 and `incomplete` caveats documented.

**Approval.** Yes — the choice between offline-only and including a live check is a consequential decision affecting cost, risk, and the evidence record.

**Decision status.** ✅ **Approved 2026-12-14 — Option A (offline replay only).**

---

#### D7-01a — Live Acceptance Run Authorization (Nested)

*Only applicable if D7-01 selects Option B.*

- **Parent decision:** D7-01 (inherits Gate 4 not-passed disclosure, `D6-05a` pacing default of `0.0`, per-case budget `≤ $0.05`, `≤ 6` gateway calls, `Tier3Config` timeout/token bounds from `params.yaml`).
- **Question.** Which preset(s), which provider(s), and what stop conditions apply to the live acceptance check?
- **Constraint inherited.** `call_delay_s=0.0` is the current default; pacing qualification is unresolved. Any live run is a demonstration of gateway behavior, not a Gate 4 qualification attempt.
- **Requires separate owner authorization at the time of execution**, including confirmation that `GEMINI_API_KEY` and/or `GROQ_API_KEY` are available. No keys may be committed to any tracked file.
- **Decision status.** ✅ **N/A — D7-01 Option A selected; this nested decision does not apply.**

---

### D7-02 — `main` Branch Protection Policy

**Question.** Should `main` be branch-protected with CI status checks required before merge?

**Context.** `main` is currently unprotected. CI jobs run on push/PR but do not block merges. This was identified in Phase 5 and carried forward. For a portfolio project with a solo builder, branch protection adds no collaboration benefit (no other committers) but would demonstrate that the CI gate is a real gate, not advisory. The only cost is that it makes it harder to push documentation-only commits without the CI passing.

**Governing requirements.** This is a GitHub repository-settings decision, not a code artifact or invariant change. It does not affect the system's runtime behavior.

**Options.**

- **Option 1 — Add required status checks for all three jobs (`quality`, `test`, `docker`) before merging to `main`.** Demonstrates the gate is real. Any commit that breaks the test suite or the Docker build is blocked.
- **Option 2 — Leave `main` unprotected.** Preserves ease of documentation-only commits; the CI jobs remain observable but advisory.

**Trade-offs.** Option 1 strengthens the portfolio signal (the CI gate is enforced, not decorative) at the cost of slightly higher friction for doc-only changes. Option 2 is simpler for a solo builder.

**Recommendation.** **Option 1.** A portfolio artifact asserting "CI blocks bad changes" is stronger when the branch protection policy makes that claim literally true.

**Approval.** Yes — the owner must configure this in GitHub settings. This document records the decision; execution is an external action.

**Decision status.** ✅ **Approved 2026-12-14 — Option 1 (required status checks for `quality`, `test`, and `docker` jobs before merging to `main`).**

---

### D7-03 — Dashboard Containerization Scope

**Question.** Should Phase 7 produce a Docker image and `docker-compose.yaml` service definition for the dashboard (`src/dashboard/app:app`), or is the dashboard served locally only via `uv run`?

**Context.** The dashboard was deferred from Phase 6 containerization. The lean Tier 1 container (`Dockerfile`, `acras-tier1`) serves `src.tier1_ml.app:app` and explicitly excludes `jinja2` and `src/dashboard/`. A second container for the dashboard would need a new Dockerfile (or multi-service build) that includes `--no-default-groups` overridden with `--group dashboard` and `--group tier3`, and would point to `src.dashboard.app:app`. `docker-compose.yaml` is currently an empty file.

A containerized dashboard provides a complete, single-command portfolio demonstration. Without it, running the full system requires at minimum two separate processes (Tier 1 container or in-process, dashboard `uv run`), which is functional but not demo-friendly.

**Governing requirements.** ADR-010 / ADR-022 (lean Tier 1 container must stay lean — a dashboard container does not violate this, it is a separate image). INV-6 (gateway routing), INV-10 (no auto-approval).

**Options.**

- **Option A — Produce a dashboard `Dockerfile` variant and `docker-compose.yaml`.** `Dockerfile.dashboard` (or a second multi-stage target in the existing `Dockerfile`) installs `tier3` + `dashboard` groups. `docker-compose.yaml` defines `tier1` and `dashboard` services, with the dashboard depending on the Tier 1 service (or using in-process scoring). Container integration tests for the dashboard added to `test_container.py`.
- **Option B — Document `uv run` as the official local invocation.** No new Dockerfile. `docker-compose.yaml` remains a placeholder or is explicitly documented as out of scope. The operational runbook explains how to start the system locally.

**Trade-offs.**

| | Option A | Option B |
| --- | --- | --- |
| Portfolio demo experience | Single `docker compose up` | Two-step `uv run` procedure |
| New build artifact | Yes — new image layer, new CI job or step | None |
| Container test surface | Grows (dashboard image boundary) | Unchanged |
| Solo-builder effort | Meaningful (Dockerfile, compose, CI step, tests) | Minimal |
| Aligns with Roadmap de-scope lever | Phase 6 de-scope lever permits "degrade to CLI/notebook" | A `uv run` local invocation is consistent with the de-scope spirit |

**Recommendation.** Present both options without a default recommendation; this is a scope/effort trade-off that the owner should decide given remaining bandwidth.

**Approval.** Yes — a new container image changes the deployment surface area.

**Decision status.** ✅ **Approved 2026-12-14 — Option A (`Dockerfile.dashboard` or second multi-stage target, `docker-compose.yaml` with `tier1` and `dashboard` services, container integration tests added to `test_container.py`).**

---

### D7-04 — Operational Runbook Scope and Location

**Question.** What must the operational runbook cover, and where does it live?

**Context.** No operational runbook for running the system end-to-end currently exists. The existing `challenges_and_solutions_guide.md` is a failure-mode catalog, not a startup and operation guide. The Blueprint §9 defines operational targets (latency, cost, circuit breaker). The Scoping Doc Definition of Done requires "documentation and code published." A portfolio reader cloning the repository needs to know, minimally: how to start Tier 1; how to run a sample assessment via the CLI or dashboard; what the governance disclosures mean; what the known limitations are (Gate 4, D6-05a, DVC remote); and how to verify an audit record.

The runbook does not need to cover production deployment, multi-tenancy, or cloud provisioning — those are explicitly out of scope.

**Decision.** No approval required — only one viable location exists (a new file in `reports/docs/runbooks/`) and only one viable minimum scope exists (startup, sample assessment, governance context, known limitations). The runbook should be proportionate: a solo-portfolio system does not need a 20-page operations manual.

**Consequences.** A new `reports/docs/runbooks/operations.md` is created covering: environment setup (`uv sync`); starting Tier 1; running a sample assessment (CLI `assess` / offline replay / live if keys present); accessing the dashboard; verifying reconstruction; governance disclosures; known limitations (Gate 4 not passed, `D6-05a` unmeasured, DVC clean-clone unverified). No separate deployment runbook section is required unless D7-03 selects Option A.

**Approval.** No approval required — only one viable option exists under the scope and structure constraints.

**Decision status.** ✅ **Acknowledged.**

---

## 7. What Happens After Approval

Once all approval-required decisions are approved:

1. **D7-01** determines the evidence profile for the acceptance validation stage. If Option B is selected, D7-01a is separately authorized at run time.
2. **D7-02** is actioned by the owner as a GitHub repository settings change (not a code change).
3. **D7-03** determines whether a new `Dockerfile.dashboard` / `docker-compose.yaml` and associated container tests are produced. If Option A, this becomes an implementation task in Stage 3 of the execution plan.
4. **D7-04** acknowledgment opens the operational runbook task.
5. The Phase Execution Plan is activated. Stages follow:
   - **Stage 0:** Pre-implementation verification — baseline suite, static checks, confirmed Phase 6 sign-off.
   - **Stage 1:** End-to-end acceptance validation (P7-01) — offline replay scenarios, evidence per Blueprint AC-1 through AC-10.
   - **Stage 2:** Documentation close-out — README, roadmap, runbook, `challenges_and_solutions_guide.md`, `blueprint.md` confirmation.
   - **Stage 3 (conditional on D7-03 Option A):** Dashboard containerization.
   - **Stage 4:** Repository hygiene — branch protection (D7-02), placeholder resolution, roadmap date correction.
   - **Stage 5:** PIR, `system_design.md` Phase 7 row update, sign-off.
6. Any material deviation from an approved decision returns through the decision-making workflow.

---

## 8. Post-Implementation Review & Remediation

Completed 2026-12-19 (Phase 7 Stage 5). No High-severity findings. Medium/Low findings are explicitly accepted residuals owned post-phase; none blocks close-out because each was either owner-accepted during execution or is a pre-existing disclosed limitation outside Phase 7 scope.

| Item | Expectation | Actual | Finding | Severity | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| P7-01 acceptance validation (Stage 1) | Both presets run end-to-end with AC-1–AC-10 evidence | Both presets persisted/reconstructed byte-identically (stable `success` 0.016528; stressed `escalate` 0.666667 HITL); tamper falsification fail-closed | Standalone CLI `assess --mode offline_replay` is not wired to the replay gateway (routes via live gateway, records `incomplete` without keys). Owner approved dashboard API replay path for Stage 1 evidence. | Medium | Wire CLI `offline_replay` to `OfflineReplayGateway` in a future remediation task; defect disclosed in `operations.md` and README. Dashboard/API replay path is fully functional. | Accepted — remediation deferred post-phase |
| P7-02 documentation reconciliation (Stage 2) | README/roadmap/runbooks current; blueprint confirmed; runbook created | All applied; 4 challenge entries `Encountered & Resolved`; blueprint §§1–12 confirmed unchanged | None | — | — | Complete |
| Repository hygiene + branch protection (Stage 3, D7-02) | `main.py` documented; Compose Tier 1 wired; `main` protected with 3 checks | Applied and verified live (`protected:true`, `enforce_admins:true`) | Direct pushes to `main` now require checks or the temporary-bypass procedure used for Stage 3/4 pushes | Low | Documented in operations runbook; PR flow is the normal path going forward | Complete |
| Dashboard containerization (Stage 4, D7-03) | Dashboard image + Compose both services; Tier 1 lean boundary holds; suite green | Separate `Dockerfile.dashboard`; Tier 1 `Dockerfile` byte-unchanged; Compose both services healthy; boundary falsification passes; 659 passed | Literal plan wording `import src.dashboard` fails in Tier 1 is unachievable as written (docstring-only package init; all `src/` copied) — test asserts the stricter dependency boundary (`import jinja2`, `import src.dashboard.app`) instead | Low (documentation precision) | Recorded in Stage 4 evidence; no code change needed | Complete |
| Operational runbook (D7-04) | Covers setup, Tier 1, dashboard, replay, audit verify, disclosures, limitations | Created in Stage 2; updated in Stages 3–4 (branch protection active, Compose path) | Runbook honestly documents CLI replay defect instead of claiming unimplemented behavior | Low | CLI fix tracked above | Complete |
| Tier 2 latency perf gate (final validation) | Full suite green | Final Stage 5 run: 659 passed first attempt. Stage 4 saw 2 flakes under local load (unrelated containers + Docker Desktop); standalone P95 2.68 ms vs 5.0 ms budget | Pre-existing wall-clock gate is load-sensitive; no Tier 2 code changed in Phase 7 | Low | Consider CI-only enforcement or load-aware margin in a future hygiene task; not a Phase 7 regression | Accepted — environmental flake, disclosed |
| Gate 4 (Tier 3 promotion) | Disclosed, not attempted | Still **not passed** (`provisional-phase5`); offline mechanism evidence only | Pre-existing Phase 5 residual; Phase 7 scope explicitly excludes re-opening it | Medium (pre-existing) | Requires separate owner-authorized live qualification program | Accepted residual |
| DVC clean-clone reproducibility | Disclosed as unverified | Still unverified (no local remote / locked artifact in clean checkout) | Pre-existing residual | Low | Documented in runbook with exception path | Accepted residual |
| D6-05a live pacing | Disclosed unmeasured | Still unmeasured (`call_delay_s=0.0` retained) | Pre-existing residual (no provider keys) | Low | Measure when live credentials are available | Accepted residual |

### ADR three-gate assessment (Stage 5)

Each Stage 1–4 decision assessed against all three gates — (1) hard to reverse, (2) surprising without context, (3) result of a real trade-off. **A new ADR requires all three.** None qualify; no new ADRs created. ADR ledger remains ADR-001 through ADR-036.

| Decision | Hard to reverse? | Surprising? | Real trade-off? | ADR? |
| --- | --- | --- | --- | --- |
| D7-01 offline replay only (Stage 1) | No — validation-mode choice, re-runnable live anytime | No | Weak (cost vs evidence value) | No |
| Stage 1 owner decision: dashboard API replay path; CLI defect deferred | No — CLI fix is a small future change | Mildly (documented in evidence/PIR) | Yes (evidence path vs scope) | No — process/remediation decision, cheap to reverse |
| D7-02 branch protection Option 1 (Stage 3) | No — one GitHub setting | No (standard practice) | Yes (merge friction vs gate honesty) | No |
| `main.py` documented placeholder (Stage 3) | No | Mildly | No (simpler option taken) | No |
| D7-03 separate `Dockerfile.dashboard`; in-process scorer; writable audit bind (Stage 4) | No — merging into one Dockerfile later is trivial | Mildly (separate file vs second target) | Yes (byte-unchanged lean image vs single-file convenience) | No — fails gate 1 |
| Tier 1 boundary asserted at `src.dashboard.app` import level (Stage 4) | No | Mildly | No | No — test interpretation, recorded in evidence |

---

## 9. Phase Closure

A phase cannot close until all conditions below are satisfied. States are not interchangeable.

| Condition | State |
| --- | --- |
| All approval-required decisions have a final status | ✅ Verified — D7-01, D7-02, D7-03 approved; D7-04 acknowledged |
| Implementation stages have passed their gates | ✅ Verified — Stages 0–5 passed (2026-12-17…2026-12-19) |
| Required tests and evaluations provide evidence | ✅ Verified — final run 659 passed, 2 skipped, 90.24% coverage; AC-1–AC-10 tabulated (Stage 1) |
| Material deviations resolved or explicitly accepted | ✅ Verified — CLI replay defect + accepted residuals recorded in §8 PIR; no High-severity findings |
| Required ADRs consolidated (if any new ones qualify) | ✅ Verified — three-gate assessment (§8): no new ADRs qualify; ledger ADR-001…ADR-036 unchanged |
| Post-Implementation Review complete | ✅ Verified — §8 completed 2026-12-19 |
| Phase exit criteria independently verified | ✅ Verified — Stages 0–4 evidence in `stages_evidence.md`; final suite/static checks clean |
| Owner sign-off | ✅ Verified — owner signed off Phase 7 close-out 2026-12-19 |
